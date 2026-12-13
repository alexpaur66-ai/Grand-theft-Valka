"""Make a standalone listening copy of the gallery with chapter marks."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from soundwalk import RATE, TITLES, inspect, mix


def suite(folder, out, artwork):
    # Work on the original stereo samples, before MP3 encoding. Start each
    # new scene during the last 750 ms of the previous scene's one-second tail.
    seam=3*RATE//4
    length=(14*8+18)*RATE-8*seam
    stereo=np.zeros((length,2),dtype='<f4')
    starts=[]
    at=0
    for n in range(1,10):
        source=mix(folder/'raw'/f'{n:02d}.f32',n)
        stereo[at:at+len(source)]+=source
        starts.append(at*1000//RATE)
        at+=len(source)-seam
    assert at+seam==length and np.isfinite(stereo).all()
    timeline=[';FFMETADATA1','title=Sounds of Prague Drive','artist=Grand Theft Valka',
              'album=Prague Drive','genre=Soundtrack',
              'comment=Nine stereo scenes from the game, performed with the radio off.']
    ends=starts[1:]+[length*1000//RATE]
    for name,start,end in zip(TITLES,starts,ends):
        timeline+=['[CHAPTER]','TIMEBASE=1/1000',f'START={start}',f'END={end}',f'title={name}']
    out.parent.mkdir(exist_ok=True,parents=True)
    partial=out.with_suffix('.part.mp3')
    with TemporaryDirectory() as scratch:
        metadata=Path(scratch)/'tour.txt'
        metadata.write_text('\n'.join(timeline)+'\n',encoding='utf8')
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','f32le','-ar',str(RATE),
                 '-ac','2','-i','pipe:0','-i',artwork,'-f','ffmetadata','-i',metadata,
                 '-map','0:a','-map','1:v','-map_metadata','2','-map_chapters','2',
                 '-c:a','libmp3lame','-b:a','256k','-c:v','copy','-id3v2_version','3',
                 '-metadata:s:v','title=After hours','-metadata:s:v','comment=Cover (front)',
                 '-disposition:v:0','attached_pic',partial],input=stereo.tobytes(),check=True)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json',
          '-show_chapters','-show_streams','-show_format',partial]))
    audio,cover=probe['streams']
    assert audio['sample_rate']==str(RATE) and audio['channels']==2 and audio['codec_name']=='mp3'
    assert cover['disposition']['attached_pic'] and cover['codec_name']=='mjpeg'
    assert probe['format']['tags']['title']=='Sounds of Prague Drive'
    assert len(probe['chapters'])==len(TITLES)
    for c,title,start,end in zip(probe['chapters'],TITLES,starts,ends):
        assert c['tags']['title']==title
        assert abs(float(c['start_time'])*1000-start)<1 and abs(float(c['end_time'])*1000-end)<1
    pcm=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',partial,'-vn','-f','f32le','-'])
    audio=np.frombuffer(pcm,dtype='<f4').reshape(-1,2)
    assert audio.shape==stereo.shape and np.isfinite(audio).all()
    level,peak=inspect(['-i',partial])
    mono=audio.mean(axis=1)
    print(f'{length/RATE:g} seconds, {level:.2f} LUFS, {peak:.2f} dBTP, 9 chapters',flush=True)
    assert -25<level<-16 and peak<-1
    # Mono sum must keep at least half the stereo power in every chapter.
    for i,(start,end) in enumerate(zip(starts,ends)):
        sample=slice(start*RATE//1000,end*RATE//1000)
        change=10*np.log10(np.mean(mono[sample]**2)/np.mean(audio[sample]**2))
        print(f'{i+1:02d} {TITLES[i]:24} mono {change:+.2f} dB',flush=True)
        assert -3.01<change<.01
    os.replace(partial,out)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('scenes',type=Path,help='Output from soundwalk.py, including raw takes')
    parser.add_argument('artwork',type=Path,help='After hours JPEG from stills.py')
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    suite(args.scenes,args.output,args.artwork)
