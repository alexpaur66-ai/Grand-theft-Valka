"""Attach the sleeve, check every recording and package both stereo editions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_STORED

NOTES = Path(__file__).with_name('liner-notes.txt')
TITLES = ['Blue Hour on Kampa', 'Last Tram Home', 'Silver on the Vltava', 'Radlice Redline']


def hash_pcm(path):
    # Hash the actual samples, including all padding decisions by decoders.
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', path, '-map', '0:a:0',
                                    '-f', 's16le', '-'])
    return sha256(data).digest()


def write_track(number, title, source, target, cover):
    codec = target.suffix[1:]
    if codec == 'mp3':
        options = ['-id3v2_version', '3']
        if source.suffix == '.mp3':
            options.extend(['-c:a', 'copy'])
        else:
            options.extend(['-c:a', 'libmp3lame', '-b:a', '256k'])
    else:
        options = ['-c:a', 'flac', '-compression_level', '8']
    subprocess.run(['ffmpeg', '-v', 'error', '-i', source, '-i', cover,
                    '-map', '0:a:0', '-map', '1:v:0', '-map_metadata', '-1', *options,
                    '-c:v', 'copy', '-disposition:v:0', 'attached_pic', '-metadata:s:v', 'title=Cover',
                    '-metadata:s:v', 'comment=Cover (front)', '-metadata', 'title=' + title,
                    '-metadata', 'artist=Valka Radio', '-metadata', 'album_artist=Valka Radio',
                    '-metadata', 'album=Grand Theft Valka · Prague Drive',
                    '-metadata', f'track={number}/5', '-metadata', 'genre=Soundtrack',
                    '-metadata', 'date=2026', target], check=True)
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-of', 'json',
                       '-show_streams', '-show_format', target]))
    sound, art = info['streams']
    assert sound['codec_name'] == codec and sound['channels'] == 2 and sound['sample_rate'] == '48000'
    assert art['codec_name'] == 'mjpeg' and art['disposition']['attached_pic']
    assert info['format']['tags']['title'] == title
    if codec == 'flac' or source.suffix == '.mp3':
        if hash_pcm(target) != hash_pcm(source):
            raise ValueError(f'Audio changed unexpectedly in {target.name}')
    print(target.name, info['format']['duration'], flush=True)


def edition(source, suite, cover, dest, codec):
    name = f'Valka-Radio-{codec.upper()}'
    with TemporaryDirectory() as work:
        path = Path(work)
        tracks = []
        for i, title in enumerate(TITLES, 1):
            stem = f'{i:02d}-' + title.lower().replace(' ', '-')
            track = path / f'{stem}.{codec}'
            master = source / 'masters' / (stem + '.wav')
            original = master if codec == 'flac' else source / 'soundtrack' / (stem + '.mp3')
            write_track(i, title, original, track, cover)
            tracks.append(track)
        bonus = path / f'05-prague-drive-film-suite.{codec}'
        write_track(5, 'Prague Drive · Film suite', suite, bonus, cover)
        tracks.append(bonus)
        dest.mkdir(exist_ok=True, parents=True)
        with ZipFile(dest/(name+'.zip'), 'w', ZIP_STORED) as archive:
            for asset in [cover, NOTES, *tracks]:
                archive.write(asset, f'Valka Radio/{asset.name}')
        with ZipFile(dest/(name+'.zip')) as archive:
            assert len(archive.namelist()) == 7 and archive.testzip() is None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Output of ../master-soundtrack.py')
    parser.add_argument('suite', type=Path, help='Instrumental print from ../reel/mix.py --music')
    parser.add_argument('cover', type=Path, help='JPEG from artwork.py')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    for extension in ('mp3', 'flac'):
        edition(args.source, args.suite, args.cover, args.output, extension)
