import csv
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".tif", ".tiff", ".svg")


class ViewReferences(unittest.TestCase):
    def rows(self):
        with open(os.path.join(HERE, "view-references.csv"), encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def test_five_rows(self):
        self.assertEqual(len(self.rows()), 5)

    def test_file_page_urls(self):
        prefix = "https://commons.wikimedia.org/wiki/File:"
        for r in self.rows():
            self.assertTrue(r["file_page_url"].startswith(prefix), r["title"])
        self.assertEqual(len({r["file_page_url"] for r in self.rows()}), 5)

    def test_licence_author_and_uncertainty(self):
        for r in self.rows():
            self.assertTrue(r["license_url"].startswith("https://creativecommons.org/"), r["title"])
            for k in ("license", "author", "approx_date", "observation_from_description", "viewpoint_uncertainty"):
                self.assertTrue(r[k].strip(), (r["title"], k))

    def test_no_excluded_files(self):
        for r in self.rows():
            self.assertNotIn("Assemblageprague", r["title"])

    def test_no_image_files_in_folder(self):
        for name in os.listdir(HERE):
            self.assertFalse(name.lower().endswith(IMAGE_EXT), name)


if __name__ == "__main__":
    unittest.main()
