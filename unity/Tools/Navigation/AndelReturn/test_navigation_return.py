import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import pinned  # noqa: E402

SRC = (install.HERE.parents[3] / install.TARGET).read_text(encoding='utf-8')
ROAD = (HERE / 'road.cs.txt').read_text(encoding='utf-8')
G = json.loads((HERE / 'graph.json').read_text(encoding='utf-8'))


class Installer(unittest.TestCase):
    def test_applies_once_before_last_branch(self):
        out = install.patched(SRC, ROAD)
        self.assertEqual(out.count(install.MARKER), 1)
        self.assertLess(out.index(install.MARKER), out.index(install.ANCHOR))
        self.assertEqual(out.count('new Road('), SRC.count('new Road(') + 1)

    def test_refuses_second_run_crlf_and_missing_anchor(self):
        with self.assertRaises(SystemExit):
            install.patched(install.patched(SRC, ROAD), ROAD)
        with self.assertRaises(SystemExit):
            install.patched(SRC.replace('\n', '\r\n'), ROAD)
        with self.assertRaises(SystemExit):
            install.patched(SRC.replace(install.ANCHOR, ''), ROAD)

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / install.TARGET
            p.parent.mkdir(parents=True)
            p.write_text(SRC, encoding='utf-8')
            install.main(['--root', d])
            self.assertEqual(p.read_text(encoding='utf-8'), SRC)
            install.main(['--root', d, '--apply'])
            self.assertIn(install.MARKER, p.read_text(encoding='utf-8'))


class Graph(unittest.TestCase):
    def test_order_and_no_busway(self):
        self.assertEqual(G['street_order'][:4], ['Ostrovského', 'Nádražní', 'Na Bělidle', 'Staropramenná'])
        ways = {p['way'] for p in G['line']}
        self.assertNotIn(992638337, ways)  # Lidická busway
        self.assertNotIn(992638336, ways)  # Lidická service way, one-way eastbound
        self.assertEqual(G['pinned']['commit'], '9ee85cd')

    def test_line_is_continuous_and_matches_literal(self):
        line = G['line']
        for p, q in zip(line, line[1:]):
            self.assertGreater(q['s'], p['s'])
        self.assertEqual(ROAD.count('new('), len(line) - 2)
        self.assertTrue(ROAD.rstrip().endswith('At(map, Avenue)),'))

    def test_records_atlas_edge(self):
        self.assertGreater(G['max_x'], 336)
        self.assertTrue(G['atlas_recovery_inset_ranges_s'])

    @unittest.skipUnless(pinned.available(), 'pinned #324 commit not fetched')
    def test_outputs_current(self):
        import graph
        g = graph.build()
        self.assertEqual(json.dumps(g, ensure_ascii=False, indent=1) + '\n',
                         (HERE / 'graph.json').read_text(encoding='utf-8'))
        self.assertEqual(graph.cs_literal(g), ROAD)


if __name__ == '__main__':
    unittest.main()
