"""Tests for check_strips.py. Run: python3 test_check_strips.py, in this directory"""
import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import check_strips as cs  # noqa: E402

NOW = datetime.datetime(2026, 12, 12, 21, 30, tzinfo=datetime.timezone.utc)
SHA = "0f3a74af1136c4652ab735d7c9ac143caa1d829c"


def merge_strip(**over):
    s = {
        "id": "Y-57", "kind": "yours", "state": "open", "p": 1,
        "created": "2026-12-12T21:22:32Z", "updated": "2026-12-12T21:22:32Z",
        "title": "Merge widgets#400: gate reads the release record",
        "links": [{"label": "widgets#400", "url": "https://github.com/example-org/widgets/pull/400"}],
        "needs": {"action": "Approve and merge widgets#400.", "why": "Merging to main is yours.",
                  "since": "2026-12-12T20:53:00Z",
                  "cmd": f"gh pr merge 400 --repo example-org/widgets --merge --match-head-commit {SHA}"},
    }
    s.update(over)
    return s


class MergeStrips(unittest.TestCase):
    def test_conforming_merge_strip_passes(self):
        self.assertEqual(cs.problems(merge_strip(), NOW), [])

    def test_the_y55_mistake_is_caught(self):
        # 2026-12-12: three PRs in one strip, no cmd, PR URLs only in the action text, state "waiting".
        s = merge_strip(title="Merge widgets#381, #393 (OpenShift docs) and #400 (CF-30): approved, CI green",
                        state="waiting", links=None,
                        needs={"action": "Merge https://github.com/example-org/widgets/pull/381 and ...",
                               "why": "the release needs them.", "since": "2026-12-12T20:53:00Z"})
        found = " | ".join(cs.problems(s, NOW))
        self.assertIn("'open' or 'done'", found)
        self.assertIn("covers one PR", found)

    def test_squash_is_caught(self):
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd=f"gh pr merge 400 --repo example-org/widgets --squash --match-head-commit {SHA}"))
        self.assertTrue(any("'--squash'" in p for p in cs.problems(s, NOW)))

    def test_admin_override_is_caught(self):
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd=f"gh pr merge 400 --repo example-org/widgets --merge --admin --match-head-commit {SHA}"))
        self.assertTrue(any("'--admin'" in p for p in cs.problems(s, NOW)))

    def test_short_flag_and_delete_branch_pass(self):
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd=f"gh pr merge 400 -R example-org/widgets --merge --delete-branch --match-head-commit {SHA}"))
        self.assertEqual(cs.problems(s, NOW), [])

    def test_auto_merge_with_the_sha_pin_passes(self):
        # A repository with auto-merge on: the owner enables it once at the reviewed head; GitHub merges when green.
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd=f"gh pr merge 400 --repo example-org/widgets --auto --merge --match-head-commit {SHA}"))
        self.assertEqual(cs.problems(s, NOW), [])

    def test_auto_merge_still_needs_the_sha_pin(self):
        s = merge_strip(needs=dict(merge_strip()["needs"], cmd="gh pr merge 400 --repo example-org/widgets --auto --merge"))
        self.assertTrue(any("must pin --match-head-commit" in p for p in cs.problems(s, NOW)))

    def test_missing_sha_pin_is_caught(self):
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd="gh pr merge 400 --repo example-org/widgets --merge --delete-branch"))
        self.assertTrue(any("must pin --match-head-commit" in p for p in cs.problems(s, NOW)))

    def test_owner_is_not_hardcoded(self):
        s = merge_strip(links=[{"label": "widgets#400", "url": "https://github.com/another-owner/widgets/pull/400"}],
                        needs=dict(merge_strip()["needs"],
                                   cmd=f"gh pr merge 400 --repo another-owner/widgets --merge --match-head-commit {SHA}"))
        self.assertEqual(cs.problems(s, NOW), [])

    def test_cmd_owner_must_match_link_owner(self):
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd=f"gh pr merge 400 --repo another-owner/widgets --merge --match-head-commit {SHA}"))
        self.assertTrue(any("but the link is example-org/widgets" in p for p in cs.problems(s, NOW)))

    def test_short_sha_is_caught(self):
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd="gh pr merge 400 --repo example-org/widgets --merge --match-head-commit 0f3a74a"))
        self.assertTrue(any("must pin --match-head-commit" in p for p in cs.problems(s, NOW)))

    def test_cmd_for_another_pr_is_caught(self):
        s = merge_strip(needs=dict(merge_strip()["needs"],
                                   cmd=f"gh pr merge 399 --repo example-org/widgets --merge --match-head-commit {SHA}"))
        self.assertTrue(any("but the strip is widgets#400" in p for p in cs.problems(s, NOW)))

    def test_string_links_are_caught(self):
        s = merge_strip(links=["https://github.com/example-org/widgets/pull/400"])
        self.assertTrue(any("{label, url}" in p for p in cs.problems(s, NOW)))

    def test_two_links_are_caught(self):
        s = merge_strip(links=merge_strip()["links"] * 2)
        self.assertTrue(any("exactly one link" in p for p in cs.problems(s, NOW)))

    def test_done_merge_strip_needs_no_cmd(self):
        s = merge_strip(state="done", needs={"action": "Approve and merge widgets#400.", "done_at": "2026-12-12T21:24:32Z"})
        self.assertEqual(cs.problems(s, NOW), [])


class CommonRules(unittest.TestCase):
    def test_future_time_is_caught(self):
        s = merge_strip(updated="2026-12-12T23:00:00Z")
        self.assertTrue(any("in the future" in p for p in cs.problems(s, NOW)))

    def test_time_without_zone_is_reported_not_a_crash(self):
        s = merge_strip(updated="2026-12-12T21:22:32",
                        needs=dict(merge_strip()["needs"], since="2026-12-12"))
        found = " | ".join(cs.problems(s, NOW))
        self.assertIn("updated is not an ISO time with a zone", found)
        self.assertIn("needs.since is not an ISO time with a zone", found)

    def test_needs_on_a_message_is_caught(self):
        s = {"id": "M-45", "kind": "message", "state": "open", "title": "x",
             "needs": {"action": "do it", "why": "y", "since": "2026-12-12T21:00:00Z"}}
        self.assertTrue(any("owner only" in p for p in cs.problems(s, NOW)))

    def test_closed_strip_with_open_needs_is_caught(self):
        s = {"id": "W-9", "kind": "work", "state": "done", "title": "x",
             "needs": {"action": "do it", "why": "y", "since": "2026-12-12T21:00:00Z"}}
        self.assertTrue(any("still has an open needs" in p for p in cs.problems(s, NOW)))

    def test_wrong_kind_for_prefix_is_caught(self):
        s = {"id": "Y-9", "kind": "owner", "state": "open", "title": "x"}
        self.assertTrue(any("needs kind 'yours'" in p for p in cs.problems(s, NOW)))

    def test_ask_with_string_options_is_caught(self):
        s = {"id": "A-9", "kind": "ask", "state": "open", "title": "x", "options": ["a", "b"], "recommend": "a"}
        self.assertTrue(any("plain strings" in p for p in cs.problems(s, NOW)))

    def test_conforming_ask_passes(self):
        s = {"id": "A-9", "kind": "ask", "state": "open", "title": "x", "recommend": "a",
             "options": [{"key": "a", "label": "A"}, {"key": "b", "label": "B", "note": "n"}],
             "needs": {"action": "Decide", "why": "yours", "since": "2026-12-12T21:00:00Z"}}
        self.assertEqual(cs.problems(s, NOW), [])

    def test_db_tool_lines_are_unwrapped(self):
        text = '{"id":"Y-57","data":{"kind":"yours","state":"open","title":"t"},"version":1}\n'
        self.assertEqual(cs._strips(text)[0]["id"], "Y-57")



class LogEntries(unittest.TestCase):
    ENTRY = {"at": "2026-12-12T21:00:00Z", "strip": "W-1", "kind": "shipped", "by": "manager", "text": "Widgets 1.2 is released."}

    def test_a_good_entry_passes(self):
        self.assertTrue(cs.is_log(self.ENTRY))
        self.assertEqual(cs.log_problems(self.ENTRY, NOW), [])

    def test_a_strip_is_not_a_log_entry(self):
        self.assertFalse(cs.is_log(merge_strip()))

    def test_what_the_page_would_not_show(self):
        for change, want in [({"text": ""}, "needs text"), ({"lines": ["a"]}, "does not show lines"), ({"kind": "handback"}, "kind is one of"),
                             ({"text": "x" * 400}, "400 characters"), ({"at": "2026-12-12T21:00:00"}, "ISO time"), ({"by": None}, "by is missing")]:
            found = cs.log_problems(dict(self.ENTRY, **change), NOW)
            self.assertTrue(any(want in p for p in found), (change, found))


if __name__ == "__main__":
    unittest.main()
