---
name: "spec-sheet"
description: "Write, revise or read a build spec in the Spec Sheet format (series, work-package cards, waves and gates). Use for any build spec, and before handing a package to a subagent."
---

# Spec Sheet: the build spec format

A build spec is one Markdown file that a managing session works from by handing work packages to subagents. This skill is the format and the rules for reading and writing it cheaply. Reading specs and boards is where long projects spend most of their tokens, so the cost rules below matter as much as the layout.

"The owner" below is the person who approves the spec and takes the steps no session can.

The tools come with the `spec-workflow` skill, in `~/.claude/skills/spec-workflow/assets/`: `SPEC-FORMAT.md` is the reference for what the page builder reads, `build_spec.py` builds the page, and `STRIP-BOARD-PROTOCOL.md` covers the board that tracks a spec while it is built. If they are missing, say so; do not rebuild them from memory.

## Cost rules

A large spec costs about 100,000 tokens to read whole. One package card costs about 350. So:

1. **Never read a spec whole.** List its headings with a search (`^## ` and `^### `), then read only the lines you need: the card you are on, plus the sections it names.
2. **To answer "where does X stand", search the package lines** (`<!-- pkg status=`). Do not open the cards.
3. **A subagent gets its card and the cross-cutting rules, pasted into its brief.** It is not told to read the spec. A card is written so that this is enough.
4. **Keep the spec to what was agreed.** Build reports, session narration and investigation notes go in `specs/plans/` or the board's log, never in the spec. Evidence on a card is a line or two with links.
5. **Split before it grows.** Start a new spec file when one passes about 400 lines or gains a series with a different audience. Move a finished series to `<name>/archive.md` with a one-line pointer left behind.
6. **Edit in place.** Change the lines that changed. Do not rewrite a section or re-emit the file to alter a status.
7. **Rebuild and republish the page once per working session**, after the edits are done, not after each one.
8. **Use the cheapest model that can do the job** and write it on the brief line: a small model for read-only research, a mid model for coding, the largest only for design.

## The file

```markdown
---
title: <Name> Build Specification
program: <Program · area>
board: <link to the Strip Board that tracks it>
updated: YYYY-MM-DD
---

Status: draft.   (or: Approved by <owner>, YYYY-MM-DD)

Two or three sentences: what this spec builds and for whom.

## How to use this spec {#how-to-use}
## Context and product boundaries {#context-and-product-boundaries}
## Current state {#current-state}
## Target architecture {#target-architecture}
## Gap analysis {#gap-analysis}
## Work packages, X-series: <what the series is> {#work-packages-x}
## Sequencing {#sequencing}
## Cross-cutting rules {#cross-cutting-rules}
## Open questions and risks {#open-questions-and-risks}
## Outstanding suggestions and decisions {#outstanding-suggestions-and-decisions}
```

Keep the sections in this order. A small spec may leave out target architecture and gap analysis; it never leaves out the work packages, sequencing or how to use.

- **How to use** names the roles (managing agent, subagent, owner) and what each reads and owns, the card format, the rules every subagent follows, and what each id prefix in this spec means.
- **Context and product boundaries** says where the work sits and what it must not touch. When the project has rules about which part may depend on which, it includes a boundary check: whether the spec adds a dependency between parts, and in which direction.
- **Current state** uses the status words Built, Draft, Proposal and Unverified, checked against the code.
- **Gap analysis** is a table: what is missing and which package closes it.

## Series and package cards

Packages are grouped into series, one `##` section per series. A series has a short id prefix that says what kind of work it is (`INF` infrastructure, `CS` cloud services, `C` core). Each package is a card:

```markdown
### CS-3 · Hosted ledger
<!-- pkg status=proposal wave=K1 strip=W-12 depends=CS-1,CS-2 -->

- **Repos.** One repository, one pull request, unless stated.
- **Depends on.** Package ids, or what the owner must do first.
- **Build.** What to build, in enough detail that a session with no other context can do it.
- **Done when.** The checks that prove it. Each is something a reviewer can run or observe.
- **Rollout.** Where it goes and in what order.
- **User steps.** What only the owner can do.
- **Evidence.** Added as work lands: pull requests, runs, what was verified and how.
```

Rules for cards:

- The heading is `### ID · Title`. Ids never change and are never reused. The card's link is its id in lower case.
- The fields stay in this order. A card that is not started may have only Repos, Depends on, Build and Done when.
- Size a card to one reviewable pull request. If Build needs sub-headings, it is two cards.
- **Status lives only in the package line.** Values: `proposal`, `draft`, `not-started`, `in-progress`, `review`, `built`, `live`, `verified`, `done`, `blocked`, `owner`, `later`, `unverified`, `dropped`, `superseded`. The page's table and the board's progress bars are drawn from it, so prose that restates status goes stale.
- Done means demonstrated: built, tested, and where it applies deployed and observed. Something claimed but not proven is `unverified`.
- Pin every section with `{#slug}` once the spec is published, so links never change.

## Sequencing: waves and gates

The sequencing section says why the order is what it is, then gives:

- **The waves table**: `| Wave | Packages | Starts when | Gate at the end |`. A wave is a set of packages that ship together. Its gate is the live evidence that closes it, stated so that a stranger could check it.
- **Parallel tracks**: which series can run side by side, and the one package that blocks everything.
- **The critical path**, in one line.

## Changing a spec

- A spec is built only after the owner approves it. Until then the status line says draft.
- A proposed change to an approved spec goes in Outstanding suggestions and decisions as a row (id, section, change, reason, state). It is applied to the body only when the owner accepts it.
- Decisions are recorded with their date where they apply. The spec holds what was agreed and whether it is done; the board holds what is happening now.
- Public repositories: no account ids, bucket names or other real identifiers in a spec.

## After writing or changing a spec

1. Check it: `python3 ~/.claude/skills/spec-workflow/assets/check_spec.py specs/<name>/spec.md`. Fix every error. A warning is a question: answer it or fix it.
2. Build the page: `python3 ~/.claude/skills/spec-workflow/assets/build_spec.py specs/<name>/spec.md <out.html>`, and publish it to the spec's existing link.
3. Update the board that tracks it: one `plan` document per series with its packages, each with the spec's own status word, and `meta/waves` from the waves table. Change only the entries that changed. `check_spec.py --plan` prints the documents and `--against` lists what differs.
4. Tell the owner in a few lines what changed and what needs them, by id. Do not paste the spec into chat.