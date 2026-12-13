"""Mix the uncut gameplay run and preserve its simulation timing in an MP4."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

RATE = 48000
FPS = 24
AUDIO = Path(__file__).resolve().parents[1]/'audio-check.py'


def make_sound(trace, audio):
    subprocess.run([sys.executable, AUDIO, '--trace', trace, '--fps', str(FPS), '--output', audio],check=True)


def encode(path, destination):
    rows = json.loads((path/'drive.json').read_text())
    count = len(rows)
    if sorted(p.name for p in path.glob('*.jpg'))!=[f'{n:04d}.jpg' for n in range(count)]:
        raise ValueError('Missing frames in driving take')
    seconds = count / FPS
    with TemporaryDirectory() as tmp:
        audio = Path(tmp)/'drive.wav'
        make_sound(path/'drive.json',audio)
        with wave.open(str(audio),'rb') as wav:
            assert wav.getnframes()==round(RATE*seconds) and wav.getnchannels()==2
        # One fixed gain preserves the contrast between idle, shifts and street sounds.
        analysis = subprocess.run(['ffmpeg','-hide_banner','-i',audio,'-af',
            'loudnorm=I=-17:TP=-2:LRA=11:print_format=json','-f','null','-'],
            capture_output=True,text=True,check=True).stderr
        stats, _ = json.JSONDecoder().raw_decode(analysis[analysis.rfind('{'):])
        gain = min(-2.2-float(stats['input_tp']), -17-float(stats['input_i']))
        print('Level',stats['input_i'],'LUFS, peak',stats['input_tp'],'dBTP. Applied gain',gain,'dB')
        subprocess.run([
            'ffmpeg','-nostdin','-loglevel','error','-xerror','-threads','2',
            '-framerate',str(FPS),'-i',path/'%04d.jpg','-i',audio,
            '-map','0:v','-map','1:a','-threads','3','-c:v','libx264','-crf','16','-preset','medium',
            '-vf','scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,'
                  'format=yuv420p,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709',
            '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-g','72',
            '-c:a','aac','-b:a','224k','-ar','48000','-ac','2',
            '-af',f'volume={gain:.3f}dB,afade=t=in:d=0.05,afade=t=out:st={seconds-.42:.5f}:d=0.42',
            '-movflags','+faststart','-metadata','title=Prague Drive · First drive',
            '-metadata','comment=In-engine chase view at 24 simulated frames per second. Original motor and city sounds. Radio off.',
            destination
        ],check=True)
    probe = json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_streams',destination]))
    video, sound = probe['streams']
    assert video['codec_name']=='h264' and video['r_frame_rate']==f'{FPS}/1'
    assert video['color_range']=='tv'
    assert all(video.get(tag)=='bt709' for tag in ('color_space','color_transfer','color_primaries'))
    assert int(video['nb_frames'])==count and sound['channels']==2
    assert all(abs(float(stream['duration'])-seconds)<.002 for stream in [video,sound])
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',destination,'-f','null','-'],check=True)
    print(f'Checked {count} frames, {seconds:.2f} seconds and stereo audio.',flush=True)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('frames', type=Path)
    parser.add_argument('movie', type=Path)
    args=parser.parse_args()
    encode(args.frames,args.movie)
