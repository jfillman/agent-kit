"""Tests for check_spec.py. Run: python3 test_check_spec.py"""
import json
import unittest

import check_spec as c

CARD = """### {id} · Something
<!-- pkg status={status} {more} -->

- **Repos.** widgets.
- **Depends on.** Nothing.
- **Build.** It.
- **Done when.** It works.
{tail}
"""


def card(id, status="proposal", more="", tail=""):
    return CARD.format(id=id, status=status, more=more, tail=tail)


def spec(*cards, waves=""):
    return ("---\ntitle: T\n---\n\nStatus: draft.\n\n## X-series {#x}\n\n" + "\n".join(cards)
            + "\n## Sequencing {#seq}\n\n| Wave | Packages | Gate |\n|---|---|---|\n" + waves)


def messages(text):
    errors, warnings = c.check(text)
    return [m for _, m in errors], [m for _, m in warnings]


class Check(unittest.TestCase):
    def has(self, found, want):
        self.assertTrue(any(want in m for m in found), (want, found))

    def test_a_clean_spec(self):
        done = card("X-1", "done", tail="- **Evidence.** https://github.com/o/widgets/pull/1, run and observed.")
        self.assertEqual(messages(spec(done, card("X-2", more="wave=W1 depends=X-1"), waves="| W1 | X-1, X-2 | ok |\n")), ([], []))

    def test_errors(self):
        self.has(messages(spec(card("X-1"), card("X-1")))[0], "X-1 is used twice")
        self.has(messages(spec(card("X-1", "finished")))[0], "has status 'finished'")
        self.has(messages(spec(card("X-1", more="depends=X-9")))[0], "depends on X-9")
        self.has(messages(spec(card("X-1", more="depends=X-2"), card("X-2", more="depends=X-1")))[0], "X-1 -> X-2 -> X-1")
        self.has(messages(spec("### X-1 · No line\n\ntext\n"))[0], "no package line")
        self.has(messages("## A {#a}\n")[0], "no title")

    def test_warnings(self):
        self.has(messages(spec(card("X-1", "done")))[1], "no Evidence")
        self.assertEqual(messages(spec(card("X-1", "done", more="pr=https://github.com/o/widgets/pull/1")))[1], [])
        self.has(messages(spec(card("X-1", more="depends=Y-1")))[1], "depends on Y-1")
        self.has(messages(spec(card("X-1", more="wave=W2"), waves="| W1 | X-1 | ok |\n"))[1], "is in wave W1 here and in W2")
        self.has(messages(spec(card("X-1"), waves="| W1 | X-1..X-3 | ok |\n"))[1], "names X-3")
        self.has(messages(spec(card("X-1"), card("X-2", "live", more="depends=X-1")))[1], "X-1, which it depends on, is proposal")

    def test_code_blocks_are_not_cards(self):
        self.assertEqual(messages(spec(card("X-1"), "```\n### X-1 · Example\n```\n"))[0], [])

    def test_plan_and_against(self):
        text = spec(card("X-1", "built", more="wave=W1 strip=W-4"), card("X-2", "live"), card("X-3"))
        docs = c.plan(text)
        self.assertEqual(docs[0]["packages"][0], {"id": "X-1", "title": "Something", "state": "built", "wave": "W1", "strip": "W-4"})
        self.assertEqual(c.against(json.dumps(docs[0]), text), [])
        # The words of an older board: "merged" is the same bar as built, "running" is not live. X-3 is missing.
        board = {"id": "x", "version": 3, "data": {"packages": [{"id": "X-1", "state": "merged"}, {"id": "X-2", "state": "running"}]}}
        self.assertEqual(c.against("<tag>\n" + json.dumps(board), text),
                         ["X-2: live in the spec, running on the board", "X-3: in the spec, not on the board"])


if __name__ == "__main__":
    unittest.main()
