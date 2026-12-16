"""Checks on the kit as a whole. Run: python3 test_kit.py"""
import pathlib
import re
import subprocess
import tempfile
import unittest

ASSETS = pathlib.Path(__file__).resolve().parent / "skills" / "spec-workflow" / "assets"
PAGES = ["strip-board.html", "architect-board.html"]
RULES = re.compile(r"  // Protocol check \(STRIP-BOARD-PROTOCOL\.md\).*?\n  function warnable\(s\)\{[^\n]*\n", re.S)
SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)


class Kit(unittest.TestCase):
    def test_both_pages_carry_the_same_strip_rules(self):
        blocks = [RULES.findall((ASSETS / p).read_text()) for p in PAGES]
        for page, b in zip(PAGES, blocks):
            self.assertEqual(len(b), 1, f"{page}: expected one rule block")
        self.assertEqual(blocks[0], blocks[1], "the strip rules differ between the two board pages")

    def test_page_scripts_parse(self):
        for p in PAGES:
            js = "\n".join(SCRIPT.findall((ASSETS / p).read_text()))
            self.assertTrue(js.strip(), f"{p}: no script found")
            with tempfile.TemporaryDirectory() as d:
                f = pathlib.Path(d) / "page.js"
                f.write_text(js)
                r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{p}: {r.stderr}")


if __name__ == "__main__":
    unittest.main()
