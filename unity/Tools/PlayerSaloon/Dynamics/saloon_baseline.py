"""Frozen two-car simulation for the trace comparison and historical installer.

Only the three partial-class inputs to DriveModel are needed. Keep the files
as ordinary, reviewable text so source archives and shallow clones work too.
The .txt suffix keeps them out of C# source discovery. Hash LF-normalized
bytes for checkouts whose line endings were converted.
"""
import hashlib
from pathlib import Path

BASE = 'a845ffaa80047a474b6d45ca954e97a197758e0b'
FIXTURES = Path(__file__).resolve().parent / 'Baseline'
DIGESTS = {
    'DriveContacts.cs': 'e1b31ed80a312114aebb0db38dc9bd21b4b7e9d0b10306e89c80b92b3b9c89bb',
    'DriveModel.cs': '44ce5dc9bfed20352cdd6a68ed834dd9a419042fbf7e123887ab7b7ef7a28e20',
    'DriveRide.cs': '2a0f1a09e1526919a208b714f879c8e5d5494b2f8fcd767368ee820982ff5b9d',
}


def restore(destination):
    destination.mkdir(parents=True)
    for name, digest in DIGESTS.items():
        data = (FIXTURES / (name + '.txt')).read_bytes().replace(b'\r\n', b'\n')
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'Changed {name} baseline. Compare against {BASE}.')
        (destination / name).write_bytes(data)
