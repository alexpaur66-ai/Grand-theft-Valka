"""Finish the 24 fps Prague Drive preview with a transparent title over the last shot."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import wave

FRAMES = 1464
FPS = 24
SIZE = (1280, 720)


def verify_inputs(frames, music):
    files = sorted(frames.glob('*.jpg'))
    if len(files) != FRAMES:
        raise ValueError(f'Need {FRAMES} frames, found {len(files)}')
    for index, image in enumerate(files):
        if image.name != f'{index:04}.jpg' or image.stat().st_size < 10000:
            raise ValueError(f'Invalid frame at {index}')
    with wave.open(str(music), 'rb') as sound:
        if (sound.getframerate(), sound.getnchannels(), sound.getnframes()) != (48000, 2, 2928000):
            raise ValueError('Expected the full 61-second 48 kHz stereo mix')


def encode(frames, music, title, movie):
    # Chromium stills are full-range JPEGs. Convert to limited-range Rec.709
    # once, in 4:4:4, before compositing the title and encoding for players.
    pipeline = (
        '[0:v]scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,'
        'format=yuv444p,setsar=1[street];'
        '[1:v]format=rgba,fade=in:1364:10:alpha=1,'
        'scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuva444p[logo];'
        '[street][logo]overlay=shortest=1:format=yuv444,'
        'fade=in:0:12,fade=out:1445:18,format=yuv420p,'
        'setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709[picture]'
    )
    subprocess.run([
        'ffmpeg', '-hide_banner', '-nostdin', '-xerror', '-loglevel', 'error',
        '-threads', '2', '-framerate', '24', '-start_number', '0', '-i', frames / '%04d.jpg',
        '-threads', '1', '-loop', '1', '-framerate', '24', '-i', title, '-i', music,
        '-filter_complex_threads', '2', '-filter_complex', pipeline,
        '-map', '[picture]', '-map', '2:a:0', '-t', '61', '-threads', '3', '-c:v', 'libx264',
        '-profile:v', 'high', '-level:v', '4.0', '-preset', 'medium', '-crf', '16',
        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-g', '96',
        '-c:a', 'aac', '-b:a', '224k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart',
        '-metadata', 'title=Grand Theft Valka · Prague Drive',
        '-metadata', 'comment=In-engine footage with edited cameras and fixed timing. Original music by Valka Radio.',
        movie
    ], check=True)


def verify_movie(movie):
    probe = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-of', 'json', '-show_streams', '-show_format', movie
    ]))
    video, audio = probe['streams']
    assert (video['width'], video['height']) == SIZE
    assert video['codec_name'] == 'h264' and video['pix_fmt'] == 'yuv420p'
    assert video['color_range'] == 'tv'
    assert all(video.get(tag) == 'bt709' for tag in ('color_space', 'color_transfer', 'color_primaries'))
    assert video['r_frame_rate'] == '24/1' and int(video['nb_frames']) == FRAMES
    assert audio['codec_name'] == 'aac' and audio['channels'] == 2 and audio['sample_rate'] == '48000'
    assert all(abs(float(track['duration']) - 61) < .001 for track in (video, audio, probe['format']))
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', movie, '-f', 'null', '-'],
                   check=True)
    print(f'Checked {FRAMES} frames at {FPS} fps with 48 kHz stereo. {movie.stat().st_size:,} bytes.')


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('frames', type=Path)
    cli.add_argument('mix', type=Path)
    cli.add_argument('title', type=Path)
    cli.add_argument('movie', type=Path)
    args = cli.parse_args()
    verify_inputs(args.frames, args.mix)
    encode(args.frames, args.mix, args.title, args.movie)
    verify_movie(args.movie)
