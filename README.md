# agent-kit

How the architect and manager sessions work, in one place: the Strip Board protocol, the strip checker, the board pages
and the spec page builder. It belongs to neither Clearance nor Hangar, and neither product needs it to build or run.

| Path | Holds |
| --- | --- |
| `skills/spec-workflow/SKILL.md` | The skill a session loads |
| `skills/spec-workflow/assets/STRIP-BOARD-PROTOCOL.md` | The board protocol |
| `skills/spec-workflow/assets/check_strips.py` | Checks a strip before it is written |
| `skills/spec-workflow/assets/strip-board.html` | The page of a manager's board |
| `skills/spec-workflow/assets/architect-board.html` | The page of an architect's board |
| `skills/spec-workflow/assets/SPEC-FORMAT.md`, `build_spec.py`, `spec-template.html` | The spec format reference and page builder |

## Install on a machine

    git clone git@github.com:jfillman/agent-kit.git ~/projects/agent-kit
    ln -s ~/projects/agent-kit/skills/spec-workflow ~/.claude/skills/spec-workflow

Keep that checkout on `main`: whatever it has checked out is what every session loads. Work on changes in a separate
worktree.

## Change something

Open a pull request. Both architects are affected by a change to the protocol, so the one who did not write it reviews
it. After the merge, run `git -C ~/projects/agent-kit pull --ff-only`.

    cd skills/spec-workflow/assets && python3 test_check_strips.py
    python3 test_kit.py        # needs node
