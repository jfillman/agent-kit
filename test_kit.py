"""Checks on the kit as a whole. Run: python3 test_kit.py"""
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

SKILLS = pathlib.Path(__file__).resolve().parent / "skills"
ASSETS = SKILLS / "spec-workflow" / "assets"
PAGES = ["strip-board.html", "architect-board.html"]
RULES = re.compile(r"  // Protocol check \(STRIP-BOARD-PROTOCOL\.md\).*?\n  function warnable\(s\)\{[^\n]*\n", re.S)
FEED_JS = re.compile(r"  // Feed \(the running log.*?\n  // Feed end\n", re.S)
FEED_CSS = re.compile(r"/\* feed: .*?/\* feed end \*/", re.S)
FEED_HTML = re.compile(r'  <section class="feed".*?</section>', re.S)
AGENDA_JS = re.compile(r"  // Agenda \(meta/board\.agenda.*?\n  // Agenda end\n", re.S)
AGENDA_CSS = re.compile(r"/\* agenda: .*?/\* agenda end \*/", re.S)
AGENDA_HTML = re.compile(r'  <section class="agenda".*?</section>', re.S)
SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)


class Kit(unittest.TestCase):
    def test_both_pages_carry_the_same_strip_rules(self):
        blocks = [RULES.findall((ASSETS / p).read_text()) for p in PAGES]
        for page, b in zip(PAGES, blocks):
            self.assertEqual(len(b), 1, f"{page}: expected one rule block")
        self.assertEqual(blocks[0], blocks[1], "the strip rules differ between the two board pages")

    def test_both_pages_carry_the_same_feed(self):
        for part in (FEED_JS, FEED_CSS, FEED_HTML):
            blocks = [part.findall((ASSETS / p).read_text()) for p in PAGES]
            self.assertEqual([len(b) for b in blocks], [1, 1], f"expected one block of {part.pattern[:30]}")
            self.assertEqual(blocks[0], blocks[1], "the feed differs between the two board pages")

    def test_both_pages_carry_the_same_agenda(self):
        for part in (AGENDA_JS, AGENDA_CSS, AGENDA_HTML):
            blocks = [part.findall((ASSETS / p).read_text()) for p in PAGES]
            self.assertEqual([len(b) for b in blocks], [1, 1], f"expected one block of {part.pattern[:30]}")
            self.assertEqual(blocks[0], blocks[1], "the agenda differs between the two board pages")

    def test_page_scripts_parse(self):
        for p in PAGES:
            js = "\n".join(SCRIPT.findall((ASSETS / p).read_text()))
            self.assertTrue(js.strip(), f"{p}: no script found")
            with tempfile.TemporaryDirectory() as d:
                f = pathlib.Path(d) / "page.js"
                f.write_text(js)
                r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{p}: {r.stderr}")

    def test_the_example_spec_builds(self):
        example = re.search(r"```markdown\n(.*?)\n```", (ASSETS / "SPEC-FORMAT.md").read_text(), re.S).group(1)
        with tempfile.TemporaryDirectory() as d:
            src, out = pathlib.Path(d) / "spec.md", pathlib.Path(d) / "spec.html"
            src.write_text(example)
            r = subprocess.run([sys.executable, str(ASSETS / "build_spec.py"), str(src), str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            page = out.read_text()
        self.assertIn('id="c-7"', page)
        self.assertIn("Refund dry run", page)

    def test_the_page_groups_states_as_check_spec_does(self):
        sys.path.insert(0, str(ASSETS))
        import check_spec
        for p in PAGES:
            table = re.search(r"var PK = \{(.*?)\};", (ASSETS / p).read_text(), re.S).group(1)
            page = {w: k for k, ws in re.findall(r"(\w+):\[(.*?)\]", table) for w in re.findall(r'"([\w-]+)"', ws)}
            self.assertEqual(page, check_spec.GROUP, p)

    def test_the_skills_name_no_project(self):
        """The skills serve any project: what belongs to one goes in that project's own instructions."""
        names = re.compile(r"clearance|hangar|jfillman|james", re.I)
        found = [f"{p.relative_to(SKILLS)}:{n}: {line.strip()[:100]}"
                 for p in sorted(SKILLS.rglob("*")) if p.suffix in {".md", ".py", ".html"}
                 for n, line in enumerate(p.read_text().splitlines(), 1) if names.search(line)]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
