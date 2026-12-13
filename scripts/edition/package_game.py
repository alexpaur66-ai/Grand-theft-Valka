"""Assemble the portable edition from a standalone build and the checked-in guide."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT = ROOT / 'dist/edition'
BUILD = ROOT / 'dist/offline/Last-Exposure.html'


def game_files(build=BUILD):
    files = {'Prague-Drive.html': build.read_bytes(),
             'Drivers-Guide.pdf': (ROOT / 'docs/Drivers-Guide.pdf').read_bytes(),
             'START-HERE.txt': (HERE / 'START-HERE.txt').read_bytes(),
             'THIRD-PARTY-NOTICES.txt': (ROOT / 'public/THIRD_PARTY_NOTICES.txt').read_bytes()}
    source = files['Prague-Drive.html']
    if b'<canvas id="world"' not in source or b'<script type="module">' not in source:
        raise ValueError('The game file must be the standalone edition')
    if any(x in source for x in [b'src="/assets/', b'window.reel=', b'window.plate=']):
        raise ValueError('Use the portable production build, without developer cameras')
    if not files['Drivers-Guide.pdf'].startswith(b'%PDF-'):
        raise ValueError('Driver’s guide is missing')
    return files


def pack(path, files):
    """Reproducible ZIP with the same loose files on any host."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.partial')
    with ZipFile(temporary, 'w') as archive:
        for filename, data in files.items():
            if not data:
                raise ValueError(f'Empty file {filename}')
            info = ZipInfo(path.stem+'/'+filename, date_time=(2026, 12, 13, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = ZIP_DEFLATED if filename.endswith(('.html', '.txt', '.css', '.js')) else ZIP_STORED
            archive.writestr(info, data, compresslevel=9)
    with ZipFile(temporary) as archive:
        if len(archive.namelist()) != len(files):
            raise ValueError('Archive inventory does not match')
        for name, original in files.items():
            if archive.read(path.stem+'/'+name) != original:
                raise ValueError(f'ZIP verification failed for {name}')
    temporary.replace(path)
    print(path.name, path.stat().st_size, sha256(path.read_bytes()).hexdigest())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT)
    parser.add_argument('--build', type=Path, default=BUILD)
    args = parser.parse_args()
    files = game_files(args.build)
    pack(args.output/'Prague-Drive.zip', files)
    for name, data in files.items():
        (args.output/name).write_bytes(data)
    print('Prague-Drive.html', sha256(files['Prague-Drive.html']).hexdigest())


if __name__ == '__main__':
    main()
