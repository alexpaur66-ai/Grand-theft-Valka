"""Render and level nine stereo listening scenes with the game's own instruments."""
from argparse import ArgumentParser
from importlib import import_module
import json
import os
from pathlib import Path
from shutil import which
import subprocess
import sys

import numpy as np
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
audio=import_module('audio-check')
RATE=48000
TITLES=['Curbside','Along the Vltava','Rain on Karmelitská','Line 22','A roll of film',
        'At the workshop','The starting line','Behind the glass','Slide projector']
LEVELS=[-19.5,-22,-21,-19.5,-20.5,-22,-18.5,-19,-21]


def capture(path, index, chromium):
    """The browser and the renderer exchange bytes through intercepted requests."""
    output=[]
    errors=[]
    def intercept(route):
        request=route.request
        if request.url==audio.ORIGIN+'samples' and request.method=='POST':
            output.append(request.post_data_buffer)
            route.fulfill(status=204)
        else:
            audio.serve(route)
    page=chromium.new_page()
    page.route('**/*',intercept)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
    page.goto(audio.ORIGIN)
    page.evaluate("""async index=>{
        const studio=await import('/scripts/edition/soundwalk.js')
        const body=await studio.record(index)
        const res=await fetch('/samples',{method:'POST',body})
        if(!res.ok)throw Error('Missing audio')
    }""",index)
    page.close()
    if errors:
        raise RuntimeError(errors)
    pcm,=output
    assert len(pcm)==(18 if index==9 else 14)*RATE*8
    path.write_bytes(pcm)


def inspect(args,samples=None):
    info=subprocess.run(['ffmpeg','-nostdin','-hide_banner',*args,'-vn','-af',
        'loudnorm=I=-20:TP=-2:LRA=11:print_format=json','-f','null','-'],
        input=samples,capture_output=True,check=True).stderr.decode()
    level,_=json.JSONDecoder().raw_decode(info[info.rfind('{'):])
    return float(level['input_i']),float(level['input_tp'])


def mix(raw,index):
    source=np.fromfile(raw,dtype='<f4').reshape(-1,2)
    peak=np.max(np.abs(source))
    if not (.001<peak<1) or not np.all(np.isfinite(source)):
        raise ValueError(f'Silent, clipped or invalid source {raw.name} with peak {peak}')
    # Use the same gain for left and right. Quiet scenes stay below the GT.
    intro,tail=int(.43*RATE),int(1.04*RATE)
    source[:intro]*=np.sin(np.linspace(0,np.pi/2,intro))[:,None]**2
    source[-tail:]*=np.cos(np.linspace(0,np.pi/2,tail))[:,None]**2
    wave=['-f','f32le','-ar',str(RATE),'-ac','2','-i','pipe:0']
    loudness,true_peak=inspect(wave,source.tobytes())
    adjustment=min(LEVELS[index-1]-loudness,-2.1-true_peak)
    source*=10**(adjustment/20)
    return source


def master(raw,out,index):
    source=mix(raw,index)
    wave=['-f','f32le','-ar',str(RATE),'-ac','2','-i','pipe:0']
    with_ext=out.with_suffix('.part.mp3')
    subprocess.run(['ffmpeg','-nostdin','-y','-v','error',*wave,'-c:a','libmp3lame',
                    '-b:a','192k','-metadata','artist=Grand Theft Valka',
                    '-metadata','album=Prague Drive · Listening scenes',
                    '-metadata','title='+TITLES[index-1],'-metadata',f'track={index}/9',with_ext],
                   input=source.tobytes(),check=True)
    encoded=['-i',with_ext]
    level,top=inspect(encoded)
    pcm=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-xerror',*encoded,'-f','f32le','-'])
    decoded=np.frombuffer(pcm,dtype='<f4').reshape(-1,2)
    assert decoded.shape==source.shape and np.isfinite(decoded).all()
    corr=float(np.corrcoef(decoded.T)[0,1])
    print(f'{index:02d} {TITLES[index-1]:25} {level:6.2f} LUFS   {top:6.2f} dBTP  L/R {corr:.3f}',flush=True)
    if not (-28<level<-16 and top<-1 and -.35<corr<.999):
        raise RuntimeError('Check level, true peak and stereo in '+with_ext.name)
    os.replace(with_ext,out)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--only',type=int,choices=range(1,10))
    parser.add_argument('--chromium',default=which('chromium'))
    parser.add_argument('--replace',action='store_true',help='Record again even if raw audio exists')
    parser.add_argument('--remix',action='store_true',help='Re-encode cached raw audio')
    args=parser.parse_args()
    stems=args.output/'raw'
    stems.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium)
        for i in range(1,10):
            if args.only and args.only!=i:
                continue
            raw=stems/f'{i:02d}.f32'
            dest=args.output/f'{i:02d}.mp3'
            if args.replace or not raw.is_file():
                capture(raw,i,browser)
            elif dest.is_file() and not args.remix:
                continue
            master(raw,dest,i)
        browser.close()
