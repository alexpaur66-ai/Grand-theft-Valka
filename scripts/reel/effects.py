"""Reconstruct the engine, passing traffic and Foley from the saved shot log."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

# Picture cuts remove the keypresses, so place the matching in-game cues
# by hand, including the second slide and the last two seconds of countdown.
CUES = {563: 'film', 658: 'pickup', 744: 'red', 768: 'red', 792: 'green',
        1248: 'slide', 1301: 'slide'}


def effects(trace, output):
    stamps = [json.loads(line) for line in trace.read_text().splitlines()]
    if [s['frame'] for s in stamps] != list(range(1464)):
        raise ValueError('Provide an unbroken 61-second sound.jsonl from record.py')
    for frame, cue in CUES.items():
        stamps[frame]['cue'] = cue
    with TemporaryDirectory() as temp:
        timeline = Path(temp) / 'sound.json'
        timeline.write_text(json.dumps(stamps))
        subprocess.run([sys.executable, Path(__file__).resolve().parents[1] / 'audio-check.py',
                        '--fps', '24', '--trace', timeline, '--output', output], check=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    effects(args.trace, args.output)
