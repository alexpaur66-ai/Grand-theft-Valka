import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location(
    "lock_board", pathlib.Path(__file__).with_name("lock-board.py"))
lb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lb)


class LockBoardTests(unittest.TestCase):
    data = {1: ["a.py", "R/Houses.bytes"], 2: ["a.py", "b.py"], 3: ["R/Houses.bytes", "R/Ground.bytes"], 4: ["c.py"]}

    def test_shared(self):
        shared, _ = lb.find_overlaps(self.data)
        self.assertEqual(shared, {"R/Houses.bytes": [1, 3], "a.py": [1, 2]})

    def test_packs(self):
        _, packs = lb.find_overlaps(self.data)
        self.assertEqual(packs, {"R/Ground.bytes": [3], "R/Houses.bytes": [1, 3]})

    def test_pairs(self):
        self.assertEqual(lb.pair_counts(self.data), {(1, 2): 1, (1, 3): 1})

    def test_render(self):
        out = lb.render({1: "x"}, self.data)
        self.assertIn("R/Houses.bytes: #1, #3  CLASH", out)
        self.assertIn("Open PRs: 4", out)

    def test_none(self):
        self.assertEqual(lb.find_overlaps({1: ["a"], 2: ["b"]}), ({}, {}))


if __name__ == "__main__":
    unittest.main()
