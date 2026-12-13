"""Check a finished film or first drive for signal problems and playback metadata.

Use --drive for First-drive.mp4. Frames are decoded at full size and measured
on a smaller luminance grid. Long holds and strong cuts are reported for
visual review. This tool makes no changes to either recording.
"""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import subprocess

import numpy as np


def decode(path, *args):
    return subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-threads', '2', '-i', path,
        '-filter_threads', '1', '-filter_complex_threads', '1', *args, 'pipe:1'])


def longest(flags):
    return max((sum(1 for _ in group) for active,group in groupby(flags) if active), default=0)


def streams(path, count, size):
    meta = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-of', 'json', '-show_streams', '-show_format', path]))
    video, sound = meta['streams']
    assert video['codec_name']=='h264' and (video['width'],video['height'])==size
    assert video['pix_fmt']=='yuv420p' and video.get('color_range')=='tv'
    assert all(video.get(prop)=='bt709' for prop in ['color_space','color_transfer','color_primaries'])
    assert int(video['nb_frames'])==count and video['r_frame_rate']=='24/1'
    assert sound['codec_name']=='aac' and sound['sample_rate']=='48000' and sound['channels']==2
    assert all(abs(float(t['duration'])-count/24)<.002 for t in [sound,video,meta['format']])
    # A fast-start MP4 puts the movie index before the media payload.
    with path.open('rb') as file:
        head = file.read(1024*1024)
        assert 0<head.find(b'moov')<head.find(b'mdat')


def picture(path, count, drive):
    raw = decode(path, '-an', '-vf', 'scale=160:90:flags=bilinear,format=gray', '-f', 'rawvideo')
    gray = np.frombuffer(raw, np.uint8).reshape(-1, 160*90)
    assert len(gray)==count
    # The film fades from and to black. The uninterrupted drive has no fades.
    centre = gray if drive else gray[12:-20]
    means = np.mean(centre, axis=1)
    contrast = np.std(centre, axis=1)
    if means.min()<=4 or means.max()>=240 or contrast.min()<=1:
        raise ValueError('Check for a blank or overexposed picture')
    delta = np.mean(np.abs(np.diff(gray.astype(np.int16), axis=0)), axis=1)
    return dict(lowestMean=round(float(means.min()),2),highestMean=round(float(means.max()),2),
                lowestDeviation=round(float(contrast.min()),2),nearStaticFrames=longest(delta<.04),
                largestChanges=(np.argsort(delta)[-8:][::-1]+1).tolist())


def audio(path, count):
    raw = decode(path, '-vn', '-ac', '2', '-ar', '48000', '-f', 'f32le')
    pcm = np.frombuffer(raw, dtype='<f4').reshape(-1,2)
    expected = count*2000
    # A decoder can leave padding up to the last AAC block.
    assert expected-8<=len(pcm)<expected+2048
    pcm = pcm[:expected]
    assert np.isfinite(pcm).all() and np.max(np.abs(pcm))<1
    mono = pcm.mean(axis=1)
    change = float(10*np.log10(np.mean(mono**2)/np.mean(pcm**2)))
    assert change>-3.05
    blocks = pcm[:len(pcm)//4800*4800].reshape(-1,4800,2)
    silence = longest(np.max(np.abs(blocks), axis=(1,2))<.001)
    if silence>4:
        raise ValueError(f'Check for a silent stretch of {silence/10} seconds')
    log = subprocess.run([
        'ffmpeg', '-hide_banner', '-nostdin', '-i', path, '-vn',
        '-af', 'loudnorm=I=-16:TP=-1:LRA=9:print_format=json', '-f', 'null', '-'],
        capture_output=True,text=True,check=True).stderr
    stats,_ = json.JSONDecoder().raw_decode(log[log.rfind('{'):])
    loudness = float(stats['input_i'])
    peak = float(stats['input_tp'])
    assert -21<loudness<-12 and peak<-.65, (loudness,peak)
    return dict(lufs=loudness,peakDBTP=peak,monoDifferenceDB=round(change,2),
                quietestRunSeconds=silence/10)


def review(path, drive):
    count,size = (698,(960,540)) if drive else (1464,(1280,720))
    streams(path,count,size)
    return dict(file=path.name,frames=count,seconds=round(count/24,4),frameRate=24,
                width=size[0],height=size[1],picture=picture(path,count,drive),
                audio=audio(path,count),sha256=sha256(path.read_bytes()).hexdigest())


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('movie', type=Path)
    parser.add_argument('--drive', action='store_true')
    args = parser.parse_args()
    print(json.dumps(review(args.movie,args.drive),indent=2))
