# agent-kit

Three [Claude Code](https://claude.com/claude-code) skills for running a long software project with AI sessions: one
person decides, and several sessions do the work over weeks without losing the thread.

- **`spec-sheet`** is a format for build specs. Work is cut into cards small enough for one pull request, each written
  so that a session with no other context can build it and a reviewer can check it.
- **`spec-workflow`** is a live board, the Strip Board, for the work itself. Every question, step and decision that needs
  the person is one strip on one page, and every session reads and writes the same board. It also builds the web page
  of a spec.
- **`agent-role`** sets up and reviews a role that lasts for weeks: its charter, memory, handoff, hooks, scheduled jobs and
  the review that keeps its memory good.

Most of the rules exist because something went wrong without them: questions lost in chat, two sessions overwriting
each other, a board read that cost 87,000 tokens.

## What you need

- Claude Code, with a claude.ai account that can publish artifacts. The boards are artifacts with a database, so they
  do not run anywhere else. The spec format and the page builder work without one.
- Python 3. The page builder also needs `markdown-it-py`.
- `gh`, if sessions hand you pull requests to merge.

## Install

    git clone https://github.com/jfillman/agent-kit.git ~/projects/agent-kit
    ln -s ~/projects/agent-kit/skills/spec-workflow ~/.claude/skills/spec-workflow
    ln -s ~/projects/agent-kit/skills/spec-sheet ~/.claude/skills/spec-sheet
    ln -s ~/projects/agent-kit/skills/agent-role ~/.claude/skills/agent-role

Keep that checkout on `main`: whatever it has checked out is what every session loads. Work on changes in a separate
worktree. To use the skills, ask a session to "load the spec-workflow and spec-sheet skills", and put that line in the
prompt you start each session with.

## What is here

| Path | Holds |
| --- | --- |
| `skills/spec-sheet/SKILL.md` | The spec format, and how to read and change a spec cheaply |
| `skills/spec-workflow/SKILL.md` | How a session runs a board and publishes a spec |
| `skills/spec-workflow/assets/STRIP-BOARD-PROTOCOL.md` | The board protocol |
| `skills/spec-workflow/assets/check_strips.py` | Checks a strip or a log entry before it is written |
| `skills/spec-workflow/assets/check_spec.py` | Checks a spec, prints the board's plan from it, and lists where the two differ |
| `skills/spec-workflow/assets/strip-board.html` | The page of a build manager's board |
| `skills/spec-workflow/assets/architect-board.html` | The page of an architect's board, across several specs |
| `skills/spec-workflow/assets/SPEC-FORMAT.md`, `build_spec.py`, `spec-template.html` | What the page builder reads, the builder and its page |
| `skills/agent-role/SKILL.md`, `assets/charter-template.md` | How to set up and review a long-lived role, and a charter to start from |

## Change something

Open a pull request. After the merge, run `git pull --ff-only` in the checkout the links point to. Sessions already
running keep the text they read at their start, and a published board page changes only when it is published again.

    cd skills/spec-workflow/assets && python3 test_check_strips.py && python3 test_check_spec.py
    python3 test_kit.py        # from the top folder; needs node and markdown-it-py

For the maintainers: a change to the protocol affects both architects, so the one who did not write it reviews it.

## Support

This is what we use ourselves, shared as it is. There is no support and no promise of compatibility between versions.

## License

Apache License 2.0. See [LICENSE](LICENSE).
