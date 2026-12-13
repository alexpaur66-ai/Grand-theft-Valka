"""Build the offline start page, playable edition, score and photo collection together."""
from argparse import ArgumentParser
from array import array
import json
from math import sqrt
from pathlib import Path
import subprocess
from zipfile import ZipFile

from artwork import ART, FAN, data, fonts
from package_game import BUILD, HERE, DEFAULT, game_files, pack
from player.serve import FILES

PLAYER = HERE/'player'
NAMES = ['Blue Hour on Kampa', 'Last Tram Home', 'Silver on the Vltava',
         'Radlice Redline', 'Prague Drive · Film suite']
TITLES = [
    ('Saffron', 'The saffron GT parked by the confectioner’s on Karmelitská after rain'),
    ('Across the Vltava', 'The stone bridge and twin spires in hazy sunlight'),
    ('After hours', 'The rear lights of the GT reflected in wet tram tracks at night'),
    ('Line 22', 'A tram approaches the GT on Karmelitská'),
    ('Fotografie', 'Brass letters and warm windows above the green door'),
    ('Bohemian night', 'The winner’s number one on the GT in the workshop'),
    ('River Duel', 'Irena Černá and the GT race side by side out of the turn'),
    ('Night drive', 'Gloved hands on the wheel as rain falls across the river'),
    ('The Kampa screening', 'A slide of the bridge projected at the bandstand'),
]


def waveform(mp3):
    """Create a lightweight SVG overview of the recording, without Web Audio or CORS."""
    rate = 8000
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-map', '0:a:0',
                          '-f', 's16le', '-ac', '1', '-ar', str(rate), 'pipe:1'],
                         input=mp3, capture_output=True, check=True).stdout
    wave = array('h')
    wave.frombytes(pcm)
    if len(wave) < 60*rate:
        raise ValueError('Incomplete track')
    levels = []
    for i in range(160):
        block = wave[i*len(wave)//160:(i+1)*len(wave)//160]
        levels.append(sqrt(sum(x*x for x in block)/len(block)))
    peak = max(levels)
    line = ''
    for i, power in enumerate(levels):
        half = max(2, round((power/peak)**.82 * 28))
        line += f'M{2+i*4} {30-half}v{2*half}'
    return len(wave)/rate, line


def album(source, files):
    records = []
    with ZipFile(source) as music:
        for name in sorted(music.namelist()):
            base = Path(name).name
            if not base or name != 'Valka Radio/'+base:
                raise ValueError('Use the original MP3 edition')
            path = 'Music/'+base
            content = music.read(name)
            if name.endswith('.mp3'):
                index = len(records)
                if not base.startswith(f'{index+1:02d}-'):
                    raise ValueError('Unexpected running order')
                duration, line = waveform(content)
                records.append(dict(title=NAMES[index], duration=duration, source=path, wave=line))
            elif base not in ('Valka-Radio.jpg','liner-notes.txt'):
                raise ValueError('Unexpected album contents')
            files[path] = content
    if len(records)!=5 or 'Music/Valka-Radio.jpg' not in files or 'Music/liner-notes.txt' not in files:
        raise ValueError('Album is incomplete')
    return records


def gallery(source, files, scenes=None):
    records = []
    for i, (title, description) in enumerate(TITLES):
        photo, = source.glob(f'{i+1:02d}-*.jpg')
        if any(c not in '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-.' for c in photo.name):
            raise ValueError('Invalid photo filename')
        path = 'Stills/'+photo.name
        files[path] = photo.read_bytes()
        entry = dict(title=title, alt=description, source=path)
        if scenes:
            clip = f'{i+1:02d}.mp3'
            entry['audio'] = 'Scenes/'+clip
            files[entry['audio']] = (scenes/clip).read_bytes()
        records.append(entry)
    return records


def cues(source):
    """Make seekable prompts from the key presses in the actual take."""
    if source is None:
        return []
    rows = json.loads(source.read_text(encoding='utf8'))
    frames, keys = zip(*rows)
    if keys != ('Accelerate', 'D', 'D', 'Brake', 'Film box'):
        raise ValueError('Expected a complete drive to the quay')
    if not all(type(f) is int and f>=0 for f in frames) or sorted(set(frames))!=list(frames):
        raise ValueError('Invalid input sequence')
    # Display the key shortly before use so people can anticipate the action.
    # Keep each turn cue visible for one second after the single press.
    _, first, second, brake, end = frames
    return [
        (0, 'W', 'Hold to drive'),
        (first-22, 'D', 'Tap for right turn'),
        (first+24, 'W', 'Keep holding'),
        (second-22, 'D', 'Tap for right turn'),
        (second+24, 'W', 'Keep holding'),
        (brake-24, 'S', 'Brake in the ring'),
        (end, 'Q / E', 'Choose route'),
    ]


def assemble(args):
    files = game_files(args.build)
    songs = album(args.music,files)
    shots = gallery(args.photos,files,args.scenes)
    files['Prague-Drive.mp4'] = args.movie.read_bytes()
    if args.drive:
        files['First-drive.mp4'] = args.drive.read_bytes()
    captions = {}
    for name in [name for name in files if name.endswith('.mp4')]:
        track = Path(name).stem+'.en.vtt'
        files[track] = (PLAYER/track).read_bytes()
        captions[name] = files[track].decode('utf8')
    source = (PLAYER/'start.html').read_text(encoding='utf8')
    for code, content in [
        ('FAN', data(ART/'fan.svg')), ('MARK', data(ART/'drive-mark.svg')),
        ('FONTS', fonts()+FAN), ('STYLE', (PLAYER/'start.css').read_text(encoding='utf8')),
        ('COVER', shots[2]['source']), ('TRIP', '' if args.drive else 'hidden'),
        ('CUES', json.dumps(cues(args.directions))),
        ('CAPTIONS', json.dumps(captions).replace('</','<\\/')),
        ('RECORDS', json.dumps(songs)), ('GALLERY', json.dumps(shots)),
        ('SCRIPT', (PLAYER/'start.js').read_text(encoding='utf8')),
    ]:
        source = source.replace('@'+code+'@',content)
    files['Start.html'] = source.encode('utf8')
    instructions = files['START-HERE.txt'].decode('utf8')
    instructions = instructions.replace('2   Open Prague-Drive.html', '''2   Open Start.html for the game, film, Valka Radio and stills. To jump
    straight into the game, open Prague-Drive.html''').replace(
        'Prague-Drive.html in a current desktop browser with WebGL 2 and\n    hardware',
        'Prague-Drive.html in a current desktop\n    browser with WebGL 2 and hardware').replace(
        'Visit http://127.0.0.1:8000/Prague-Drive.html','Visit http://127.0.0.1:8000/Start.html')
    if args.drive:
        instructions = instructions.replace('FIRST DRIVE', '''FIRST DRIVE

To see the route, open Start.html, choose Watch film, then First drive.
Both videos use an in-game camera with a fixed capture clock. The short
film has edited shots and music. First drive keeps the HUD and street
sound on for one continuous run. Actual playing speed depends on your
computer. Choose English in the video caption menu for sound cues.
The .vtt files contain the same captions for other video players.''')
    if args.scenes:
        instructions = instructions.replace('KEEP YOUR PROGRESS', """HEAR THE DISTRICT

On the start page, choose Stills and Play sound tour. Each photograph
has its own stereo scene made with the game's sound engine. Use the
left and right arrows to move between them. The tour pauses the record
and resumes it when you close the gallery or stop the tour.

KEEP YOUR PROGRESS""")
    instructions = instructions.replace('-m http.server 8000 --bind 127.0.0.1', 'serve.py')
    files['START-HERE.txt'] = instructions.encode('utf8')
    if set(files)-FILES:
        raise ValueError(f'Add the new files to the optional player server first: {set(files)-FILES}')
    files['serve.py'] = (PLAYER/'serve.py').read_bytes()
    if args.loose:
        for name, content in files.items():
            path = args.output/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    else:
        pack(args.output/'Prague-Drive-Complete.zip',files)
    print(len(files), 'files with', len(shots), 'photographs and', len(songs), 'recordings')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('photos', type=Path)
    parser.add_argument('music', type=Path, help='Valka-Radio-MP3.zip from album.py')
    parser.add_argument('movie', type=Path)
    parser.add_argument('--drive', type=Path, help='Optional first-drive MP4 from drive_export.py')
    parser.add_argument('--scenes', type=Path, help='Optional nine stereo scenes from soundwalk.py')
    parser.add_argument('--directions', type=Path, help='directions.json from the same first_drive.py take')
    parser.add_argument('--build', type=Path, default=BUILD)
    parser.add_argument('--output', type=Path, default=DEFAULT)
    parser.add_argument('--loose', action='store_true', help='Write an unpacked local preview for QA')
    options = parser.parse_args()
    if options.directions and not options.drive:
        parser.error('--directions requires --drive')
    assemble(options)
