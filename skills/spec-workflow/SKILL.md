---
name: spec-workflow
description: Run a spec-driven build from the Strip Board - the live board of asks, owner steps, issues, work, changes and unverified claims, with its Log, Progress-by-series and Waves views - and publish the Spec Sheet page. Works alongside the spec-sheet skill, which owns the build-spec format. Use when starting or resuming a spec-driven or multi-agent build session, when asked for a status board, progress view or decision tracker for a program, or when the user mentions "strip board", "the board" or "needs you".
---

**Works with `spec-sheet`.** The spec-sheet skill owns the build-spec format: series, package cards, waves, gates and
the cost rules for reading a spec. This skill owns the board that tracks a spec while it is built, and publishing
the spec page. When writing or revising a spec, load spec-sheet; when a board is involved, load this one too. If the
two ever disagree on spec format, spec-sheet wins.

# Spec workflow: Strip Board + Spec Sheet

Two documents per program. Both are Artifacts, so they outlive the session that made them.

| Document | Holds | Source |
|---|---|---|
| **Strip Board** | What is happening now: asks, owner-only steps, issues, work, changes, unverified claims | `assets/strip-board.html` + the artifact's database |
| **Spec Sheet** | What was agreed and whether it is done: sections and work packages | one `spec.md` per spec, built by `assets/build_spec.py` |

The spec links to the board (`board:` in front matter); board strips name the work package they track (`spec` field);
a package can name its strip (`strip=` in the package line).

## Strip Board

Read `assets/STRIP-BOARD-PROTOCOL.md` in full before using a board. It defines strip kinds, states, fields and the
rules (read the board every turn, never ask a question only in chat, chat stays short and names strip ids).
Protocol v4 (2026-12-07) in brief: chat is at most six lines at the end of a turn, with no diffs, outputs, hand-backs or
strip contents (they go to `log`); tools are `db_get`/`db_query`/`db_write` (`ops`, `ifVersion`); events are queried
from the last `at` seen, never listed; a message to another session is an `M` strip plus its `meta/index` entry plus an
`events` document on that session's board, in one write; clean an index over 40 open entries before other work; `needs` is for the owner only, never on a message
to another agent, and is cleared in the same write that closes a strip.

- **Existing program:** find its board URL in memory or by `Artifact` `action: "list"`, then `get` docs `meta/board`
  and `meta/index` with `db_get`, and query `events` since the last one seen with `db_query`. Never list `strips` (protocol v4).
- **New program:** publish `assets/strip-board.html` as a new Artifact with `capabilities {"db": {}}`, write
  `meta/board` {program, focus, updated, session, protocol: 4} and `meta/index`, seed strips, and save the URL to memory.
- **Who works a board:** only the session the owner started for that program. Creating or converting a spec and
  seeding its board is NOT taking on the work: leave `meta/board.session` as "none (unwatched)", set the focus to
  "PAUSED: no session is working this program", create no board-check cron for it, and start nothing from answers on
  it. An answered ask on a board no session owns is kept for the session that later takes the program on. When a
  session does own a board, `meta/board.session` names it and the focus says the board is being watched, so the
  owner can see on the page whether answering a strip will start work.
- **Every session lasts at most 24 hours** (owner, 2026-12-13): at start write `session_started` and `session_ends`
  (+24 h) into `meta/board` and create a one-shot session-only cron at +22 h to wrap up; by +24 h the work is finished or
  parked, the board is current, the handoff file is written and named in `meta/board.session`, and the owner is told.
  Running longer needs the owner's yes on an `A` strip raised before +22 h (the case, what stopping would lose, the new
  end time); no answer means wrap up. A yes moves `session_ends` and replaces the cron (new end - 2 h). Steps: protocol, "Session lifetime: 24 hours".
- **Every session (protocol v4, token-lean):** no session lists `strips`, not even at its start (one full listing
  of a busy board cost about 87,000 tokens). At start, `get` `meta/board` and `meta/index` (one short line per open
  strip) and query `events` since the last `at` seen; `get` a strip only when about to act on it, and update `meta/index` in the same batch as
  any write that opens, closes or retitles a strip. Then a session-only cron every 30 min (off-minute) lists only
  the `events` collection, `get`s just the strips with new events, and stays silent when nothing changed. Keep
  strips short: `now`, `needs.action` and `next` one line each, detail in `log`. Progress goes to the `log` collection, not chat; owner waits go in a strip's
  `needs` field; a PR the owner must merge gets its own `yours` strip whose `needs.cmd` is the exact
  `gh pr merge <n> --repo jfillman/<repo> --merge --match-head-commit <sha>` (protocol, "Merge strips"); closed strips move to `archive` weekly. A v1 board (no events/log/archive) is migrated by
  republishing `assets/strip-board.html` to its `url` and archiving its closed strips.
- **Check every strip before writing it:** `python3 ~/.claude/skills/spec-workflow/assets/check_strips.py <file>` (or `-`
  for stdin), and fix what it prints.
- To change the board's page for an existing board, publish the edited file with that board's `url`. The data is
  separate from the page and is kept.

- **Progress view:** seed the `plan` collection (one doc per series) and `meta/waves` from the spec's series and
  waves table (see the protocol), and update a package's entry when its state changes.
- **In a chat session without cron or background agents:** there is no recurring check. Read `events` at the start of
  each turn instead, and keep `meta/board.running` empty, so the status line doesn't claim work is running.

## Spec Sheet (the published page)

The spec format itself is the spec-sheet skill's. `assets/SPEC-FORMAT.md` is a copy kept for sessions without it.

    python3 assets/build_spec.py <spec.md> <spec.html>     # needs markdown-it-py; template must sit beside the script

- Keep each spec's `spec.md` somewhere durable (a project folder or repo), build `spec.html` next to it, publish it.
- To update a published spec from a new session, pass the artifact's `url` when publishing so the link is kept.
- Converting an existing document: restructure only, keep every word, read statuses from the document itself, never
  guess a status, leave the original untouched.
- Public pages: no account ids, bucket names or other real identifiers.

## Changing the standard

This skill lives in the private repository `jfillman/agent-kit` (`skills/spec-workflow/`), and `~/.claude/skills/spec-workflow`
is a link to a checkout of it. Change it by pull request there, never by editing a file through the link. After a merge,
run `git -C ~/projects/agent-kit pull --ff-only`: every session that loads the skill from then on has the change.

- A board page that is already published keeps its old version until someone republishes it. Publish the edited
  `strip-board.html` (a manager's board) or `architect-board.html` (an architect's board) to that board's url.
- The strip rules are written in `check_strips.py` and in both board pages. Change all three together; CI fails when
  the two pages differ.

Specs and plans do not live here. Clearance's go in `jfillman/clearance-architect` (private, `specs/`). Hangar's go in
`jfillman/hangar` (`specs/`), which is public: no account ids, bucket names, evidence or other real identifiers.
