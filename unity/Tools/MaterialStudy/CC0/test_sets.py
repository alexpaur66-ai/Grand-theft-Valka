import csv, os, unittest
H = os.path.dirname(os.path.abspath(__file__))
class T(unittest.TestCase):
    def test_every_set_has_licence_page(self):
        r = list(csv.DictReader(open(os.path.join(H, "sets.csv"))))
        self.assertEqual(len(r), 16)
        for x in r:
            self.assertIn(x["licence_page"], ("https://docs.ambientcg.com/license/", "https://polyhaven.com/license"))
            self.assertTrue(x["asset_page"].endswith(x["id"]))
        self.assertEqual({x["role"] for x in r}, {"plaster", "asphalt", "setts", "roof"})
if __name__ == "__main__": unittest.main()
