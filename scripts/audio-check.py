"""Check the procedural stereo soundtrack, or record the music or a frame trace.

Requires the same Python Playwright and Chromium as scripts/playtest.py.
Run without arguments for the checks. Export examples:

    python scripts/audio-check.py --song last-tram --output /tmp/tram.wav
    python scripts/audio-check.py --song title --output /tmp/opening.wav
    python scripts/audio-check.py --song radlice --output /tmp/redline.wav
    python scripts/audio-check.py --trace frames.json --fps 24 --output /tmp/mix.wav
    python scripts/audio-check.py --trace frames.json --music silver --output /tmp/film.wav

A trace is a JSON array with one plain Vehicle state per frame. Use x and z
for the player's position, including on foot. For an external replay keep
the GT at its real x,z and add camera={x,y,z,heading} in metres and radians,
clockwise from north. Each vehicle then pans, falls off and shifts pitch
relative to the moving camera. Leave camera out for the normal drive.
Optional fields are heading (camera yaw), weather (0–2), inside, radio,
nextRadioTrack (true for one frame), paused, horn, workshop, time, metres
walked, tram ({x,z,speed,dwell}), traffic (array of the same),
raceDay (true for circuit fans, inferred for a duel or replay),
rival (a second Vehicle state with active=true during a River Duel), cue
(e.g. "shutter", "pickup", "red", "green", "race-win" or an array of notes), and theme
("title", "epilogue" or null to leave the menu with a fade). For an edited
film use --music to replace the dashboard and menu with a continuous score.
"""
import argparse
import base64
import json
from pathlib import Path
import shutil
import wave

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'http://localhost/'
SONGS = ('blue-hour', 'last-tram', 'silver', 'radlice', 'title', 'epilogue')


def serve(route):
    # Intercept every request. No server, network or graphics context is needed.
    url = route.request.url
    if url == ORIGIN:
        route.fulfill(content_type='text/html', body='<title>Valka Radio</title>')
        return
    if url.startswith(ORIGIN):
        path = (ROOT / url[len(ORIGIN):]).resolve()
        media_type = {'.js': 'text/javascript', '.mp3': 'audio/mpeg'}.get(path.suffix)
        if media_type and path.is_file() and ROOT in path.parents:
            route.fulfill(path=path, content_type=media_type)
            return
    route.abort()


def run():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    task = parser.add_mutually_exclusive_group()
    task.add_argument('--song', choices=SONGS)
    task.add_argument('--trace', type=Path)
    parser.add_argument('--fps', type=float, default=24)
    parser.add_argument('--music', choices=SONGS)
    parser.add_argument('--output', type=Path, help='Write a 48 kHz stereo WAV recording')
    args = parser.parse_args()
    if args.music and not args.trace:
        parser.error('--music requires --trace')
    if not 0 < args.fps <= 240:
        parser.error('--fps must be above zero and at most 240')
    frames = json.loads(args.trace.read_text(encoding='utf-8')) if args.trace else None
    if args.trace and (not isinstance(frames, list) or not frames):
        parser.error('Expected a non-empty JSON array of frame states')

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page()
        page.route('**/*', serve)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda e: errors.append(e.text) if e.type in ('warning', 'error') else None)
        page.goto(ORIGIN)
        report = page.evaluate("""async options => {
            const studio = await import('/scripts/sound-stage.js')
            const { pcm, report } = await studio.render(options)
            window.samples = new Uint8Array(pcm.buffer)
            return report
        }""", {'frames': frames, 'fps': args.fps, 'song': args.song, 'music': args.music})
        for result in report['checks']:
            print(result)
        print(f"{report['samples'] / 48000:.3f} s stereo, {report['peak']:.2f} dBFS peak, "
              f"{report['rms']:.2f} dBFS RMS, correlation {report['correlation']:.3f}")
        if args.output:
            args.output.parent.mkdir(exist_ok=True, parents=True)
            with wave.open(str(args.output), 'wb') as out:
                out.setparams((2, 2, 48000, 0, 'NONE', 'uncompressed'))
                for offset in range(0, report['samples'] * 4, 524288):
                    data = page.evaluate("""i => {
                        const part = samples.subarray(i, i + 524288)
                        let s = ''
                        for (let j = 0; j < part.length; j += 8192) {
                            s += String.fromCharCode(...part.subarray(j, j + 8192))
                        }
                        return btoa(s)
                    }""", offset)
                    out.writeframesraw(base64.b64decode(data))
            print(args.output)
        browser.close()
        if errors:
            raise RuntimeError(errors)


if __name__ == '__main__':
    run()
