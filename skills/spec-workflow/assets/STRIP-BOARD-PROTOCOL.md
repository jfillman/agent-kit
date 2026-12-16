# Strip Board protocol, v4 (2026-12-07)

v4 changes from v3 come from a week of three agents (two build managers and the architect) sharing boards. What went wrong:
- managers narrated their work in chat although v3 said not to;
- messages written on another agent's board were not in its `meta/index` and raised no event, so the reader had to query `strips` to find them;
- one manager's `meta/index` grew to about 100 open entries, many long finished, plus about 140 closed entries never archived, so each read cost about 10,000 tokens;
- the protocol named tools that do not exist (`ArtifactData`, `if_version`, `out_dir`).

In v4:
- **Chat** has a hard budget and a list of things that never go in it (see "Chat" below).
- **Tools** are named as they are: `db_get`, `db_query`, `db_write` (`ops`, `ifVersion`) and `db_str_replace`.
- **Events** are read with a query from the last time seen, never listed in full.
- **A write meant for another session** goes with an `events` document on the board that session reads, and with its `meta/index` entry.
- **Hygiene:** strips close when handled. `built` work leaves the index for `plan`. Archiving actually happens. A session that finds the index over 40 open entries cleans it first.

v3 changes from v2: a session no longer lists `strips` in full, even at its start. Measured on the program board on 2026-11-29, one full list of 195 strips came to about 87,000 tokens, 56% of it closed strips. One event is about 25 tokens and one strip about 450. In v3:
- `meta/index` holds one short entry per open strip, and is the only whole-board view a session reads;
- a session `get`s only the strips it is about to act on;
- strips are kept short, with long detail in the log.

v2 changes from v1: it cuts tokens. The owner said on 2026-11-29 that board checks were driving their token-limit hits. In v2:
- the per-check full listing is replaced by an events feed;
- closed strips move to an archive;
- narration goes to a Log tab.

## Pieces

The board is an Artifact page (assets/strip-board.html) published with `capabilities: {"db": {}}`. There is one long-lived board per program. Read and write it with the artifact database tools: `db_get` (one document), `db_query` (filtered, sorted), `db_write` (pass the normal `ops` list; every op on an existing document carries `ifVersion`) and `db_str_replace` (edit one string field). `db_list` returns whole collections: use it only on `plan`. On a version mismatch, re-read that document and retry; never overwrite another session's write.

Collections:
- `strips`: one document per strip; the doc id is the strip id. It holds open and recently closed strips only.
- `meta/index`: `{open:[{id, kind, state, p, title, needs?:true}], closed:[{id, at}], updated}`. `open` has one entry per strip that is not closed, about 20 tokens each. `closed` lists strips that have closed but are not yet archived, with the time they closed. Update it in the same batch as any write that opens or closes a strip, or changes its state, priority, title or whether it needs the owner. The page does not read it; it exists so that a session does not have to list `strips`.
- `archive`: closed strips older than about 7 days. Move them with a batch that sets the strip in `archive` and deletes it from `strips`, adding `archived: <iso>`. The page lazy-loads them in its Archive tab.
- `meta/board`: `{program, focus (one sentence), updated, session, session_started, session_ends, protocol: 4}`. `session` is set to "none (unwatched)" when no session owns the board. A session that stops writes a handoff file first and names its path in `session`.
- `events`: the wake feed. The page writes one document per owner write (answer, done, note, needs-done, needs-note or new-strip) as `{at, strip, what, by:"owner"}`. An agent writes one too whenever it writes something on this board that the board's own session must act on: `{at, strip, what:"message"|"reply", by:"<who>"}`. Read it with `db_query` `where at > <last seen>`, `orderBy at`. Never list it: it only grows.
- `meta/board` also carries the status line:
  - `heartbeat`: real UTC, written on every check.
  - `running`: `[{what, strip, model, pr?, started}]`, one entry per subagent actually running.

  The page shows "Running: n agents". It shows a red "Stalled?" banner when nothing is running, W strips are queued, and the heartbeat is more than 1h old.
- `plan`: one document per spec series, `{id, title, order, spec_url, packages:[{id, title, state, wave?, pr?, strip?, note?}]}`.
  - Package state is one of live, merged, running, review, blocked, queued, later or dropped.
  - The page draws a segmented progress bar per series. Tap a series for its packages.
  - Update a package's entry whenever its state changes.
- `meta/waves`: `{waves:[{id, title, gate, packages:[ids], state}]}`, copied from the spec's waves table. The page draws one lane per wave, with its bar, its package chips and the gate.
- `log`: the running log, written by the agent and its subagents. The fields are `{at, strip, kind, text, detail?}`, and the doc id is `<yyyymmddThhmm>-<slug>`. Progress, findings and hand-back summaries go here, not into chat.

## Strip kinds

Ids never change and are never reused.

| Id | Kind | States |
|---|---|---|
| `A-n` | ask | open, answered or withdrawn |
| `Y-n` | yours (only the owner can do it) | open or done |
| `I-n` | issue | new, diagnosing, fix-open, known-limit, fixed or accepted |
| `W-n` | work | queued, running, review, blocked, built or done |
| `C-n` | change | merged, live or verified |
| `R-n` | unverified claim | open or closed |
| `M-n` | message from another session | open, acting, answered or closed (`closed`, `answered` and `withdrawn` count as closed on the page; `done` does not) |
| `O-n` | owner-added strip | open until it has a `reply` and has been converted |

Fields by kind:
- `A-n`: `options` is a list of `{key, label, note?}`, with the reasons in `note`; `recommend` is one option's `key`; also `blocks`, `ifSilent`, `undo` and `answer`. Plain-string options render as "undefined".
- `M-n`: `from` names the sender; the receiver answers in `reply` on the same strip.
- `W-n`: `built` means merged with CI green and a live check still owed. A built strip closes once its package is `merged` in `plan` and the owed check is listed on its wave's gate strip (one strip per wave gate, not one per package).
- `Y-n`: `kind` must be `yours`, and an open strip's `state` must be exactly `open`.
- `I-n`: always set `sev`.
- `C-n`: live, checked and unverified.

Common fields:
- Times are real UTC from `date -u`, read just before writing. Never estimate a time.
- Links to pull requests and issues are full URLs, never `repo#N`.
- title, body, `p` (1, 2 or 3), spec, links and updated.
- `now`: one line on what is happening.
- `next`: one line on what happens next.
- `needs`: `{action, cmd?, why, default?, since}`. Set it on ANY strip that is waiting on the owner, whatever its kind. `needs` means the OWNER must act, and nothing else: never put it on a message to another agent (say what you need from the agent in `next`). When a strip with `needs` closes, or the owner's part is done, delete `needs` or set `needs.done_at` in the same write. On some pages "Needs you" does not check whether a strip is closed, so a stale `needs` stays in front of the owner (2026-12-07: M-25 to M-27 sat there after they were handled). The page lists every strip with an open `needs` under Needs you, oldest first. The owner closes it with Done or Note, which writes `needs.done_at` or `owner_note`.
- **Merge strips.** When the owner must merge a pull request, that PR gets its own `yours` strip. Never bundle
  several PRs in one strip: the owner merges and closes them one at a time. The fields, in this form:
  - `title`: `Merge <repo>#<n>: <what it does>`.
  - `links`: `[{label:"<repo>#<n>", url:"https://github.com/<owner>/<repo>/pull/<n>"}]`. The owner comes from
    configuration or the PR itself, never from a hardcoded name.
  - `needs.action`: one line, `Approve and merge <repo>#<n>`, plus any ordering ("after Y-37 is verified").
  - `needs.cmd`: the exact command, ready to paste:
    `gh pr merge <n> --repo <owner>/<repo> --merge --match-head-commit <full sha of the head you checked>`,
    optionally with `--delete-branch`; `-R` may stand for `--repo`. No other flags: `--squash` breaks the merge-commit
    history these repositories keep, and `--admin` bypasses the checks. The sha makes the merge refuse if anything was
    pushed after the check; when a new head is pushed, update the strip's sha after re-checking it. Several commands
    in one `cmd` only when they must run together, such as a tag (fetch, tag, push).
  - `needs.why`: why it is the owner's step. `needs.default`: what happens if it waits, or how to revert it.
  - `now`: what the PR changes, its risk, and its check state (green, review clean).
  - `next`: what the session does once it is merged.
- **Check before writing.** Run every strip you write through `python3 ~/.claude/skills/spec-workflow/assets/check_strips.py <file>` (or `-`
  for stdin; it also reads the lines the `db_` tools print) and fix what it prints before the write. It checks the
  rules above that a program can check: kind for the id, `yours` states, `needs` fields, merge strips (one PR, its
  link, the command and its pinned sha), link shape, ask options and future times. The board page
  (`strip-board.html`) runs the same rules and marks a live strip that breaks them "Breaks protocol"; the header
  counts them. Change the two together; the tests are `test_check_strips.py`.

The page shows a four-line top (now / needs / next) and folds the body and replies.

## Agent loop (cost rules)

1. **Session start.** `get` `meta/board` and `meta/index`, and query `events` since the last one you saw (keep its `at` in memory or a scratchpad file). Do NOT list `strips`. Say in one line how many items need the owner (the index entries with `needs`). Set `meta/board.session`, `meta/board.protocol`, `session_started` and `session_ends`, and create the wrap-up cron (see "Session lifetime: 24 hours").
   - `get` a strip only when you are about to act on it.
   - **Clean the index first** if `open` has more than about 40 entries, or holds strips that are plainly finished. Close finished strips: work merged and recorded in `plan`, messages handled, issues fixed. Move closed strips older than 7 days to `archive`. Each strip costs one `get` and one write, which is paid once. An index that stays dirty is paid for on every read.
   - If `meta/index` is missing, or an id in it does not resolve, rebuild it once: `db_query` `strips` `where state not-in [done, closed, withdrawn, verified, fixed, accepted]`, then write `open` from the results.
2. **Recurring check.** A session-only cron runs every 30 minutes, at an off-minute. It runs the `events` query from the last `at` seen and saves the newest `at` to a scratchpad file named `events-seen.txt`.
   - For each new event: `get` that one strip and act on it.
   - With no new events, it does nothing and writes nothing to chat.
   - The check NEVER lists `strips` in full. Nothing does, except the one-off index rebuild in step 1.
   - Drop to every 10 minutes only while the owner is actively answering.
3. **Before acting on a strip an ask gates,** `get` that strip.
4. **Never ask only in chat.** Create an `A` strip, or set `needs` on the strip that is blocked. Owner-only steps get `needs` with the exact `cmd`.
5. **Chat.** The owner reads chat, and every line of it costs tokens twice: once when you write it, and again on every later turn that carries it.
   - At the end of a turn: at most six lines, covering what needs the owner, what broke and what went live, by strip id, with full links.
   - Between tool calls: nothing, or a few words saying what you are about to do.
   - Never in chat: diffs, PR or issue bodies, CI check lists, command output, test output, subagent hand-backs, strip or index contents, review findings, long plans. Each of these goes to `log` (with `detail`) or onto its strip, and chat names where.
   - Run a command whose output may be long through a subagent or into a file, and read back only the lines you need.
6. **Subagents** end with the hand-back template below. The managing agent copies it into `log` (`detail`) and does not paste it into chat.
7. **Archive weekly:** move closed strips whose `updated` is more than 7 days old. Take their ids from `meta/index.closed`, not from a listing, and remove each entry as its strip is archived. A closed strip leaves `meta/index.open` when it closes, so the week it stays on the page costs a session nothing.
8. **If the owner answers in chat** ("A-7: b"), copy the answer onto the strip verbatim.
9. **Keep strips short.** `now`, `needs.action` and `next` are one line each. Detail over about 600 characters goes in `log`, with a one-line pointer on the strip. A strip is re-read every time it is acted on, so its length is paid for repeatedly.
10. **Messages between sessions.** To ask or tell another session (the architect, a build manager, the Hangar architect), write an `M` strip on the board that session reads. In ONE `db_write` on that board, write three things: the strip (with `from`); its entry in that board's `meta/index.open`; and an `events` document `{what:"message"}`, with the id `<yyyymmddThhmmss>-<sender>-<strip>`. Pin the index with `ifVersion`. On a mismatch, re-read and retry, and never write back a stale copy. The receiver answers in `reply` on the strip and writes an `events` document `{what:"reply", strip:"<board>/M-n"}` on the sender's board. It closes the strip once nothing more is owed. Messages must not sit in `acting` for weeks.

## Subagent hand-back template (at most 20 lines)

```
RESULT: done | partial | blocked
PRS: <url> (state, head sha, checks green Y/N)
LIVE: <where> | none
VERIFIED: <how>
NOT VERIFIED: <what>
OPEN THREADS: <bot or reviewer threads still unresolved> | none
NEEDS OWNER: <action + exact cmd> | none
NEXT: <one line>
```

## Specs

Specs use the Spec Sheet format (assets/SPEC-FORMAT.md and build_spec.py). Keep one `spec.md` per work package: split a spec that grows past about 400 lines, so a session reads only the package it is on.

## Session lifetime: 24 hours

Added 2026-12-13 by the owner. It applies to every session that works a board: the Clearance architect, the Hangar
architect and every build manager.

- **A session does its job and ends within 24 hours of its start.** Work that takes longer passes to the next session
  through the handoff file, not by keeping a session open. The next session starts from the handoff, memory and the
  board, which is what they are for.
- **At start,** write `session_started` (real UTC) and `session_ends` (start + 24 h) into `meta/board`, and create a
  one-shot session-only cron at start + 22 h whose prompt is "wrap up this session". In a session without cron,
  compare the time with `session_ends` at the start of every turn.
- **Wrapping up** (by start + 24 h at the latest): finish or park the work in hand; write nothing new that the session
  cannot see through; bring strips, `meta/index` and `meta/board` up to date; write the handoff file (where it stopped,
  what is owed, in order, and the facts the next session should not re-derive) and name its path in
  `meta/board.session`; commit memory where the session is allowed to; delete its own crons; tell the owner in at most
  six lines what was done, what waits on him and what the next session picks up first.
- **Exceptions are the owner's.** When there is a strong case for running longer (a release or a live window half done,
  where stopping would cost more than a handoff), raise an `A` strip before the 22 h mark: the case, what stopping now
  would lose, and the new end time (at most 24 h more per ask). With no answer, the session wraps up on time. A yes is
  recorded on the strip, `session_ends` is moved, and the wrap-up cron is replaced with one at the new
  `session_ends` minus 2 h.

## Who works a board

Only the session the owner started for that program works its board. Seeding a board does not mean taking on the work.
