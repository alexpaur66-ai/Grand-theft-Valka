"""Exercise the Unity asset check on a temporary project with the real east bank data."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import metadata


class SkyImport(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = root = Path(folder.name)
        self.art = root / 'Assets/PragueDrive/Resources'
        self.atlas = self.art / 'Smichov/ValleyAtlas.png'
        for name in ('ProjectSettings/GraphicsSettings.asset', 'ProjectSettings/EditorBuildSettings.asset',
                     'Packages/manifest.json', 'Assets/Scenes/Prague.unity', 'Assets/Settings/PragueURP.asset',
                     'Assets/Settings/PragueRenderer.asset', 'Assets/PragueDrive/Resources/Shaders/PragueSurface.shader',
                     'Assets/PragueDrive/Resources/Shaders/PragueSky.shader', self.atlas.relative_to(root).as_posix()):
            dest = root/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(metadata.ROOT/name, dest)
            if name.startswith('Assets/'):
                shutil.copyfile(metadata.ROOT/(name+'.meta'), root/(name+'.meta'))
        # Generate only the missing directory metadata inside the fixture.
        self.check(write=True)

    def check(self, write=False):
        with patch.multiple(metadata, ROOT=self.root, ASSETS=self.root/'Assets', ART=self.art), redirect_stdout(StringIO()):
            metadata.verify(write)

    def test_project(self):
        self.check()

    def test_both_files_absent(self):
        # Both are outside the mock Assets tree so an orphan check cannot help.
        for p in (self.atlas, self.atlas.with_suffix('.png.meta')):
            p.rename(self.root/p.name)
        with self.assertRaisesRegex(SystemExit, 'ValleyAtlas'):
            self.check()

    def test_wrong_png_layout(self):
        original = self.atlas.read_bytes()
        for offset, value in ((0, 0), (18, 8), (22, 1), (24, 16), (25, 2)):
            with self.subTest(offset=offset):
                data = bytearray(original)
                data[offset] = value
                self.atlas.write_bytes(data)
                with self.assertRaisesRegex(SystemExit, 'ValleyAtlas'):
                    self.check()

    def test_import_changes(self):
        p = self.atlas.with_suffix('.png.meta')
        original = p.read_text(encoding='utf-8')
        for field in ('sRGBTexture: 0', 'enableMipMap: 0', 'textureCompression: 0',
                      'filterMode: 1', 'alphaIsTransparency: 0', 'wrapU: 1'):
            with self.subTest(field=field):
                self.assertIn(field, original)
                p.write_text(original.replace(field, field[:-1] + str(1-int(field[-1]))), encoding='utf-8')
                with self.assertRaisesRegex(SystemExit, 'ValleyAtlas'):
                    self.check()


if __name__ == '__main__':
    unittest.main()
