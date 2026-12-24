# Strip Board protocol, v5

How one or more AI sessions and the person they work for (the owner) share one page: what waits on the owner, what is
being worked on, and what happened. Most of the rules are about cost. Reading a board is where a careless session
spends its tokens: one full listing of a busy board (195 strips) came to about 87,000 tokens, more than half of it
strips already closed, while one event is about 25 tokens and one strip about 450. Hence:

- No session lists `strips`. It reads `meta/open` (one short entry per open strip), then the one strip it will act on.
- New things are found in the `events` feed, by a query from the last time seen.
- Strips are short. Long detail goes in `log`, and closed strips move to `archive`.
- Strips close when handled. A session that finds more than 40 open entries cleans up first.
- A write meant for another session goes with an `events` document and a `meta/open` entry on the board that session
  reads; otherwise the reader does not see it.
- Chat has a hard budget (see "Chat" below).

## Pieces

The board is an Artifact page (assets/strip-board.html) published with `capabilities: {"db": {}}`. There is one long-lived board per program. Read and write it with the artifact database tools: `db_get` (one document), `db_query` (filtered, sorted), `db_write` (pass the normal `ops` list; every op on an existing document carries `ifVersion`) and `db_str_replace` (edit one string field). `db_list` returns whole collections: use it only on `plan`. On a version mismatch, re-read that document and retry; never overwrite another session's write.

Collections:
- `strips`: one document per strip; the doc id is the strip id. It holds open and recently closed strips only.
- `meta/open`: `{strips: {"<id>": {kind, state, p, title, needs?: true}}, updated}`, one entry per strip that is not
  closed, about 30 tokens each. It exists so that a session does not have to list `strips`; the page does not read it.
  - Change one entry without resending the others: `merge` with `{strips: {"Y-12": {...}}}` to add or change it, and
    `{strips: {"Y-12": {"__delete__": true}}}` to remove it.
  - A merge keeps the fields that it leaves out. When a strip stops needing the owner, merge
    `{strips: {"Y-12": {"needs": {"__delete__": true}}}}`; an entry sent without `needs` would keep `needs: true`.
  - Write it in the same `db_write` as any write that opens or closes a strip, or changes its state, priority, title or
    whether it needs the owner.
  - It replaces `meta/index` of v4, a list that had to be sent whole (about 1,300 tokens) for every change. See "Moving
    a board to v5".
- `archive`: closed strips a week after their last change. The page moves them, up to 25 each time the owner opens it, so
  it costs a session nothing. The Archive tab shows them. On an architect's board, `spec` strips stay: keep one per
  spec, from `draft` to `done`, because its Specs card counts them.
- `meta/board`: `{program, focus (one sentence), updated, session, session_started, session_ends, protocol: 5}`. `session` is set to "none (unwatched)" when no session owns the board. A session that stops writes a handoff file first and names its path in `session`.
- `events`: the wake feed. The page writes one document per owner write (answer, done, note, needs-done, needs-note or
  new-strip) as `{at, strip, what, by:"owner"}`. An agent writes one whenever it writes something on this board that the
  board's own session must act on: `{at, strip, what:"message"|"reply", by:"<who>", note}`.
  - **Read it with an overlap.** `db_query` `where at > <last seen minus 10 minutes>`, `orderBy at`, and skip the ids
    already handled. A document can arrive after a newer one was read, because `at` is the writer's clock, so a query
    from exactly the last time seen can miss it for good.
  - **Owner writes have a second way in.** The page also stamps the strip itself with `owner_at`, in the same write as
    the answer. At session start, and once an hour, also query `strips` `where owner_at > <last seen minus 10 minutes>`:
    it returns only strips the owner changed, even when the event was lost.
  - Never list it: it only grows.
- `meta/board` also carries the status line:
  - `heartbeat`: real UTC, written on every check.
  - `running`: `[{what, strip, model, pr?, started}]`, one entry per subagent actually running.

  The page shows "Running: n agents". It shows a red "Stalled?" banner when nothing is running, W strips are queued, and the heartbeat is more than 1h old.
- `meta/board.agenda` is the session's own plan, drawn as the Agenda panel at the top of the page (2026-12-18):
  `{updated, now: {what, strip?, url?, since?}, next: [{what, strip?, url?, why?}] (at most 5, in order),
  waiting: [{what, on, strip?, url?, since?}]}`. "Waiting on you" is counted from the strips on the page and is never
  written here, so it cannot drift from them. `url` is shown only when it starts with `https://`.
  - Write it at session start, whenever the order of your work changes, and at each board check if `now` has moved.
    `merge` the whole `agenda` field with real UTC `updated`.
  - At wrap-up set `now` to nothing in hand and `next` to what the next session should pick up first.
  - The page greys the panel when the heartbeat is more than 2h old or `session_ends` has passed, and says so.
- `plan`: one document per spec series, `{id, title, order, spec_url, packages:[{id, title, state, wave?, pr?, strip?, note?}]}`.
  - A package's `state` is the status word on its card in the spec, unchanged (`proposal`, `not-started`, `in-progress`,
    `review`, `built`, `live`, `verified`, `done`, `blocked`, `owner`, `later`, `unverified`, `dropped`, `superseded`).
    Older boards also hold `merged`, `running` and `queued`; the page still draws them.
  - `check_spec.py --plan <spec.md>` prints these documents. When the board has `pr` or `note` on a package, keep them.
  - `check_spec.py --against <plan output> <spec.md>` lists where the board and the spec disagree. Run it when a package
    changes state and before a handoff.
  - The page draws a segmented progress bar per series. Tap a series for its packages.
  - Update a package's entry whenever its state changes.
- `meta/waves`: `{waves:[{id, title, gate, packages:[ids], state}]}`, copied from the spec's waves table. The page draws one lane per wave, with its bar, its package chips and the gate.
- `log`: the running log, written by the agent and its subagents: `{at, strip, kind, text, by, detail?, links?}`, with
  the doc id `<yyyymmddThhmm>-<slug>`. The owner follows the work here, not in chat: the page shows it as Latest, beside
  the strips, together with the owner's own steps and the messages between sessions.
  - `text` is one or two sentences that make sense on their own: what happened and what it means. Everything else goes in
    `detail`. Write pull requests as full URLs, in `text`, `detail` or `links` (`[{label, url}]`); the page makes them links.
  - `kind` sets the colour: `shipped` (merged, released or live), `result` (something finished, checked or measured),
    `finding` (something learned, or decided), `problem` (broken, failed or blocked), `progress` (anything else).
  - **Write an entry when it happens**, one per thing that shipped, finished, was found or broke. A turn that did any of
    these and logged nothing is not finished. A check that found nothing new is not an entry.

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
- `needs`: `{action, cmd?, why, default?, since}`. Set it on ANY strip that is waiting on the owner, whatever its kind. `needs` means the OWNER must act, and nothing else: never put it on a message to another agent (say what you need from the agent in `next`). When a strip with `needs` closes, or the owner's part is done, delete `needs` or set `needs.done_at` in the same write. On some pages "Needs you" does not check whether a strip is closed, so a stale `needs` stays in front of the owner. The page lists every strip with an open `needs` under Needs you, oldest first. The owner presses Done or Note, which writes `needs.done_at` or `needs.owner_note`; on a `yours` strip Done also closes the strip.
- **Merge strips.** When the owner must merge a pull request, that PR gets its own `yours` strip. Never bundle
  several PRs in one strip: the owner merges and closes them one at a time. The fields, in this form:
  - `title`: `Merge <repo>#<n>: <what it does>`.
  - `links`: `[{label:"<repo>#<n>", url:"https://github.com/<owner>/<repo>/pull/<n>"}]`. The owner comes from
    configuration or the PR itself, never from a hardcoded name.
  - `needs.action`: one line, `Approve and merge <repo>#<n>`, plus any ordering ("after Y-37 is verified").
  - `needs.cmd`: the exact command, ready to paste:
    `gh pr merge <n> --repo <owner>/<repo> --merge --match-head-commit <full sha of the head you checked>`,
    optionally with `--delete-branch`; `-R` may stand for `--repo`. Where the repository allows auto-merge, `--auto` may
    be added: the owner enables it once at the pinned head, the session keeps the branch up to date, and GitHub merges
    when the required checks are green. The sha is checked only when auto-merge is enabled, and later pushes by
    someone with write access keep it on, so once it is on the session updates the branch only with
    `gh pr update-branch`; any other push first runs `gh pr merge <n> --disable-auto`, then the session re-checks the
    new head, re-pins the strip and asks the owner to enable it again. No other flags: `--squash` breaks the merge-commit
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

1. **Session start.** `get` `meta/board` and `meta/open`, and query `events` since the last one you saw (keep its `at` in memory or a scratchpad file). Do NOT list `strips`. Say in one line how many items need the owner (the entries with `needs`). Set `meta/board.session`, `meta/board.protocol`, `session_started` and `session_ends`, and create the wrap-up cron (see "Session lifetime: 24 hours").
   - `get` a strip only when you are about to act on it.
   - **Clean `meta/open` first** if it has more than about 40 entries, or holds strips that are plainly finished. Close finished strips: work merged and recorded in `plan`, messages handled, issues fixed. Each strip costs one `get` and one write, which is paid once. An index that stays dirty is paid for on every read.
   - If `meta/open` is missing, or an id in it does not resolve, rebuild it once: `db_query` `strips` `where state not-in [done, closed, withdrawn, verified, fixed, accepted]`, then write it from the results.
2. **Recurring check.** A session-only cron runs every 30 minutes, at an off-minute. It runs the `events` query (with the overlap above) and saves the newest `at` and the ids handled to a scratchpad file named `events-seen.txt`.
   - For each new event: `get` that one strip and act on it.
   - With no new events, it does nothing and writes nothing to chat.
   - The check NEVER lists `strips` in full. Nothing does, except the one-off rebuild in step 1.
   - Drop to every 10 minutes only while the owner is actively answering.
3. **Before acting on a strip an ask gates,** `get` that strip.
4. **Never ask only in chat.** Create an `A` strip, or set `needs` on the strip that is blocked. Owner-only steps get `needs` with the exact `cmd`.
5. **Chat.** The owner reads chat, and every line of it costs tokens twice: once when you write it, and again on every later turn that carries it.
   - At the end of a turn: at most six lines, covering what needs the owner, what broke and what went live, by strip id, with full links.
   - Between tool calls: nothing, or a few words saying what you are about to do.
   - The log is where the detail goes, and it is written first: chat then says in one line what the owner will find there.
   - Never in chat: diffs, PR or issue bodies, CI check lists, command output, test output, subagent hand-backs, strip or index contents, review findings, long plans. Each of these goes to `log` (with `detail`) or onto its strip, and chat names where.
   - Run a command whose output may be long through a subagent or into a file, and read back only the lines you need.
6. **Subagents** end with the hand-back template below. The managing agent copies it into `log` (`detail`) and does not paste it into chat.
7. **Closing a strip** takes it out of `meta/open` in the same write. The page archives it a week later.
8. **If the owner answers in chat** ("A-7: b"), copy the answer onto the strip verbatim.
9. **Keep strips short.** `now`, `needs.action` and `next` are one line each. Detail over about 600 characters goes in `log`, with a one-line pointer on the strip. A strip is re-read every time it is acted on, so its length is paid for repeatedly.
10. **Messages between sessions.** To ask or tell another session (an architect, a build manager), write an `M` strip on the board that session reads. In ONE `db_write` on that board, write three things: the strip (with `from`); its entry in that board's `meta/open`; and an `events` document `{what:"message"}`, with the id `<yyyymmddThhmmss>-<sender>-<strip>`. Pin `meta/open` with `ifVersion`. On a mismatch, re-read and retry, and never write back a stale copy. The receiver answers in `reply` on the strip and writes an `events` document `{what:"reply", strip:"<board>/M-n"}` on the sender's board. It closes the strip once nothing more is owed. Messages must not sit in `acting` for weeks.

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

It applies to every session that works a board, architects and build managers alike.

- **A session does its job and ends within 24 hours of its start.** Work that takes longer passes to the next session
  through the handoff file, not by keeping a session open. The next session starts from the handoff, memory and the
  board, which is what they are for.
- **At start,** write `session_started` (real UTC) and `session_ends` (start + 24 h) into `meta/board`, and create a
  one-shot session-only cron at start + 22 h whose prompt is "wrap up this session". In a session without cron,
  compare the time with `session_ends` at the start of every turn.
- **Wrapping up** (by start + 24 h at the latest): finish or park the work in hand; write nothing new that the session
  cannot see through; bring strips, `meta/open` and `meta/board` up to date; write the handoff file (where it stopped,
  what is owed, in order, and the facts the next session should not re-derive) and name its path in
  `meta/board.session`; commit memory where the session is allowed to; delete its own crons; tell the owner in at most
  six lines what was done, what waits on them and what the next session picks up first.
- **Exceptions are the owner's.** When there is a strong case for running longer (a release or a live window half done,
  where stopping would cost more than a handoff), raise an `A` strip before the 22 h mark: the case, what stopping now
  would lose, and the new end time (at most 24 h more per ask). With no answer, the session wraps up on time. A yes is
  recorded on the strip, `session_ends` is moved, and the wrap-up cron is replaced with one at the new
  `session_ends` minus 2 h.

## Shared host: heavy local jobs

Sessions often share one machine with a local lab cluster (a VM or kind node that takes most of the machine's cores).
Anything big on the host starves that cluster: its API server times out, controllers lose their leases and restart,
and the restarts keep the load up after the job that started it has ended.

- **While a lab cluster runs on the host, no session starts a heavy local job there:** a second cluster or container VM
  (podman machine, kind, Docker Desktop), a benchmark, a load test, or a full test suite. Push and let CI run it, or
  run only the one to three cases a change touches.
- **Worker briefs say so.** A manager puts this rule in every brief, and a worker that needs a local cluster stops and
  asks instead of starting one.
- **Clean up.** A session that does start such a job, with the owner's yes, stops it (`podman machine stop`, delete the
  cluster) as soon as it is done, and before it hands back.
- **When the lab slows,** look at the host first (`ps -axo pcpu,rss,etime,command -r | head`), then ask the owning
  session to stop what it started. Stop another session's program only with the owner's yes.

## Moving a board to v5

`meta/board.protocol` says which version a board uses. The session that owns the board moves it, at its next start: write
`meta/open` from the open entries of `meta/index`, delete `meta/index`, republish the board's page, and set `protocol` to
5, all but the page in one `db_write`. A session that writes on another session's board reads `protocol` first: on a
board that still says 4, add the message to `meta/index.open` (send the whole list) as before.

## Who works a board

Only the session the owner started for that program works its board. Seeding a board does not mean taking on the work.
