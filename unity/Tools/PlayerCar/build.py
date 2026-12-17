"""Bake the game-ready crossover, or compare its decompressed PD01 data."""
import argparse
import gzip
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adapter  # noqa: E402
import cockpit  # noqa: E402
import exterior  # noqa: E402
import playercar as pc  # noqa: E402
from WetCabin import wetcabin  # noqa: E402


OUTPUT = pc.ASSETS / 'Resources/Car/Crossover.bytes'


def generate_body():
    car, batches, _ = adapter.adapt()
    # The full interior supplies the far side of the car through each pane.
    # Retaining the street-car backing would black out an open door view.
    complete = cockpit.finish(car, exterior.finish(car, batches))
    return [batch for batch in complete if batch['part'] != 'innerShell']


def generate():
    body = generate_body()
    return body + wetcabin.production_batches(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    batches = generate()
    if not args.check:
        pc.bake.write_pack(OUTPUT, batches)
        return
    with tempfile.TemporaryDirectory() as folder:
        trial = Path(folder) / OUTPUT.name
        pc.bake.write_pack(trial, batches)
        if not OUTPUT.is_file() or gzip.decompress(OUTPUT.read_bytes()) != gzip.decompress(trial.read_bytes()):
            sys.exit('Crossover.bytes is stale. Run unity/Tools/PlayerCar/build.py')
    print('Crossover.bytes is current')


if __name__ == '__main__':
    main()
