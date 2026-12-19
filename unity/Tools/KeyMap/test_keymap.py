import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parent))
import json, tempfile, unittest
from pathlib import Path
import keymap


def tree(src):
    d = Path(tempfile.mkdtemp())
    (d / "unity" / "Assets").mkdir(parents=True)
    (d / "unity" / "Assets" / "A.cs").write_text(src)
    return d


class KeyMapTests(unittest.TestCase):
    def test_real_tree_is_clean(self):
        self.assertEqual(keymap.check(keymap.HERE.parents[2]), 0)

    def test_second_read_of_a_key_is_caught(self):
        src = "\n".join("Input.GetKeyDown(KeyCode.%s);" % k for k in sorted(keymap.scan(keymap.HERE.parents[2])))
        self.assertEqual(keymap.check(tree(src + "\nInput.GetKeyDown(KeyCode.F7);")), 1)

    def test_undeclared_key_is_caught(self):
        self.assertEqual(keymap.check(tree("Input.GetKeyDown(KeyCode.F12);")), 1)

    def test_overlap(self):
        self.assertTrue(keymap.expand(["play"]) & keymap.expand(["car"]))
        self.assertFalse(keymap.expand(["photo"]) & keymap.expand(["car"]))


if __name__ == "__main__":
    unittest.main()
