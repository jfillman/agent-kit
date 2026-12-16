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

**Read `assets/STRIP-BOARD-PROTOCOL.md` in full before using a board.** It is the rule book: strip kinds and fields, how to
read a board cheaply, what goes in the log and what in chat, merge strips, messages between sessions, and the 24 hour
limit on a session. This page does not repeat it. What follows is only how to begin.

- **Existing program:** find its board URL in memory or with `list_artifacts`, then follow "Agent loop", step 1.
- **New program:** publish `assets/strip-board.html` as a new artifact with `capabilities {"db": {}}`, write `meta/board`
  (`program`, `focus`, `updated`, `session`, `protocol: 5`) and `meta/open`, seed the strips, seed `plan` with
  `check_spec.py --plan` and `meta/waves` from the spec's waves table, and save the URL to memory.
- **Only the session the owner started for a program works its board.** Writing a spec and seeding its board is not taking
  on the work: leave `meta/board.session` as "none (unwatched)", set the focus to "PAUSED: no session is working this
  program", create no cron for it, and start nothing from answers on it. They are kept for the session that takes it on.
- **Check every strip before writing it:** `python3 ~/.claude/skills/spec-workflow/assets/check_strips.py <file>` (or `-`
  for stdin), and fix what it prints. It checks log entries too.
- **To change the page of an existing board,** publish the edited file to that board's `url`. The data is separate and is kept.
- **In a chat session without cron or background agents** there is no recurring check. Read `events` at the start of each
  turn instead, and keep `meta/board.running` empty, so the status line does not claim that work is running.

## Spec Sheet (the published page)

The spec format itself is the spec-sheet skill's. `assets/SPEC-FORMAT.md` is a copy kept for sessions without it.

    python3 assets/check_spec.py <spec.md>                 # ids, statuses, dependencies, waves; fix every error
    python3 assets/build_spec.py <spec.md> <spec.html>     # needs markdown-it-py; template must sit beside the script

- Keep each spec's `spec.md` somewhere durable (a project folder or repo), build `spec.html` next to it, publish it.
- To update a published spec from a new session, pass the artifact's `url` when publishing so the link is kept.
- Converting an existing document: restructure only, keep every word, read statuses from the document itself, never
  guess a status, leave the original untouched.
- Public pages: no account ids, bucket names or other real identifiers.

## Changing the standard

This skill lives in the `agent-kit` repository (`skills/spec-workflow/`), and `~/.claude/skills/spec-workflow` is a link
to a checkout of it. Change it by pull request there, never by editing a file through the link. After a merge, run
`git pull --ff-only` in that checkout: every session that loads the skill from then on has the change.

- A board page that is already published keeps its old version until someone republishes it. Publish the edited
  `strip-board.html` (a manager's board) or `architect-board.html` (an architect's board) to that board's url.
- The strip rules are written in `check_strips.py` and in both board pages. Change all three together; CI fails when
  the two pages differ.

Specs and plans do not live here. They go in the repository of the project they belong to.
