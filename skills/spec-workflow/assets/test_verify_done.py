#!/usr/bin/env python3
"""Tests for verify_done.py, with a fake CI and source in place of gh and git."""
import unittest

import verify_done as vd

SPEC = """# S

## Work packages

### X-1 · A test that exists and passed
<!-- pkg status=done wave=W1 pr=https://github.com/o/r/pull/1 checks=go:TestKept;admission -->

### X-2 · A test that was renamed
<!-- pkg status=built wave=W1 pr=https://github.com/o/r/pull/2 checks=go:TestOldName -->

### X-3 · No checks
<!-- pkg status=built wave=W1 -->

### X-4 · A job that failed, and one that never ran
<!-- pkg status=built wave=W1 pr=https://github.com/o/r/pull/4 checks=chart;nosuchjob -->

### X-5 · A test seen by name in a -v log
<!-- pkg status=built wave=W1 pr=https://github.com/o/r/pull/5 checks=go:TestVerbose -->

### X-6 · A test reported failing
<!-- pkg status=built wave=W1 pr=https://github.com/o/r/pull/6 checks=go:TestBroken -->
"""

GO = {"id": 11, "run": 1, "conclusion": "success", "sha": "abcdef1234", "date": "2026-12-20"}


class FakeGitHub:
    jobs = {"go": GO, "admission": dict(GO, id=12), "chart": dict(GO, id=13, conclusion="failure")}
    tests = {"TestKept": "example.com/r/internal/a", "TestVerbose": "example.com/r/internal/b",
             "TestBroken": "example.com/r/internal/c"}
    logs = {11: "ok  \texample.com/r/internal/a\t1.2s\n--- PASS: TestVerbose (0.01s)\n"
                "--- FAIL: TestBroken (0.01s)\nFAIL\texample.com/r/internal/c\t0.3s\n"}

    def latest_job(self, repo, job):
        assert repo == "o/r"
        return self.jobs.get(job)

    def test_package(self, sha, test):
        return self.tests.get(test)

    def log(self, repo, j):
        return self.logs.get(j["id"], "")


class VerifyDone(unittest.TestCase):
    def setUp(self):
        self.r = {c["id"]: c for c in vd.verify(SPEC, FakeGitHub())}

    def result(self, pid):
        return [e["result"] for e in self.r[pid]["checks"]]

    def test_a_passing_test_and_job_verify_the_card(self):
        self.assertEqual(self.result("X-1"), ["pass", "pass"])
        self.assertTrue(self.r["X-1"]["verified"])

    def test_a_renamed_or_deleted_test_is_not_found(self):
        self.assertEqual(self.result("X-2"), ["not-found"])
        self.assertIn("renamed or deleted", self.r["X-2"]["checks"][0]["detail"])
        self.assertFalse(self.r["X-2"]["verified"])

    def test_a_card_without_checks_is_not_reported(self):
        self.assertNotIn("X-3", self.r)

    def test_a_failed_job_fails_and_a_missing_job_is_not_found(self):
        self.assertEqual(self.result("X-4"), ["fail", "not-found"])

    def test_a_verbose_pass_line_counts(self):
        self.assertEqual(self.result("X-5"), ["pass"])

    def test_a_failing_test_fails_even_if_its_name_exists(self):
        self.assertEqual(self.result("X-6"), ["fail"])

    def test_no_repository_is_not_found(self):
        r = vd.verify("### Y-1 · t\n<!-- pkg status=built checks=go -->\n", FakeGitHub())
        self.assertEqual(r[0]["checks"][0]["result"], "not-found")

    def test_parse_checks(self):
        self.assertEqual(vd.parse_checks("go:TestA; admission-policy;"), [("go", "TestA"), ("admission-policy", None)])


class PageMarker(unittest.TestCase):
    def test_the_page_shows_verified_claimed_and_unverified(self):
        try:
            import build_spec
        except ImportError:
            self.skipTest("markdown-it-py not installed")
        import os
        template = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "spec-template.html"), encoding="utf-8").read()
        verified = {"checked": "2026-12-20", "cards": {c["id"]: c for c in vd.verify(SPEC, FakeGitHub())}}
        page, _ = build_spec.build("---\ntitle: S\n---\n" + SPEC, template, verified)
        self.assertIn("verified by CI 2026-12-20", page)  # X-1
        self.assertIn("checks not yet verified", page)    # X-2
        self.assertIn(">claimed<", page)                  # X-3: built, no checks
        self.assertEqual(page.count("verified by CI"), 2)  # X-1 and X-5


if __name__ == "__main__":
    unittest.main()
