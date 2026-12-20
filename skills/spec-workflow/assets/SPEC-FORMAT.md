# Spec Sheet: the spec format

A spec is one Markdown file. `build_spec.py` turns it into one page: a contents rail on the left, a link on every
heading, a table of every work package with status filters, and each package as a strip that opens in place.

    python3 build_spec.py <spec.md> <out.html>

Publish `out.html` as an Artifact. Edit the Markdown, rebuild, publish again to the same link.

## The file

```markdown
---
title: Orders Build Specification
program: Shop · Orders
board: https://claude.ai/artifact/<strip board id>
source: https://claude.ai/artifact/<the document this was converted from, if any>
updated: 2026-01-31
---

Two or three sentences: what this spec builds and for whom. This is the lead.

## How to use this spec {#how-to-use}

Plain sections hold prose, lists, tables and code.

### Roles

A `###` that does not start with a package id is a plain sub-heading.

## Work packages, C-series: the order service {#work-packages-c}

### C-7 · Refund dry run
<!-- pkg status=live wave=W5 strip=C-4 depends=C-2,R-3 -->

- **Repos.** One repository, one pull request.
- **Depends on.** C-2, R-3.
- **Build.** What to build, for a session with no other context.
- **Done when.** The checks that prove it, each one a reviewer can run or observe.
- **Rollout.** Where it goes and in what order.
- **User steps.** What only the owner can do.
- **Evidence.** Links to pull requests and runs, added as work lands.
```

## Rules

1. **Front matter**: `title` is required. `board` links the program's Strip Board. `source` links the original document.
2. **Sections** are `## Heading`. Add `{#slug}` to pin the link; without it the link is made from the heading text.
   Once a spec is published, pin every section so links never change.
3. **Work packages** are `### ID · Title` where the id looks like `R-1`, `A-9`, `G-ARGO-10`, `INF-2`. The package's
   link is its id in lower case (`#c-7`). Ids never change and are never reused.
4. **The package line** right under the heading is optional: `<!-- pkg status=… wave=… strip=… depends=… pr=… -->`.
   - `status`: `done`, `live`, `built`, `verified`, `in-progress`, `review`, `draft`, `proposal`, `not-started`,
     `later`, `unverified`, `blocked`, `owner`, `dropped`, `superseded`.
   - `wave`: the delivery wave (`W3`). `strip`: the Strip Board strip that tracks it. `depends`: ids, comma separated.
     `pr`: the full URL of the pull request that built it; the page links to it.
   - `checks`: the "Done when" a machine can confirm, as `;`-separated entries, each a CI job name
     (`admission-policy`) or `<job>:<Go test name>` (`go:TestParseHeader`). No spaces. `verify_done.py SPEC.md
     --checkout <clone> --json v.json` reads the latest completed runs on `main` of the repository named by `pr=`
     (or `--repo`) and reports pass, fail or not-found per entry; a renamed or deleted test is not-found.
     `build_spec.py SPEC.md OUT.html v.json` then marks a card "verified by CI <date>" when every entry passes,
     "checks not yet verified" otherwise, and "claimed" on a `built` card with no `checks`. New specs use `checks`
     from approval; older specs get it when touched. A live or manual line ("observed on the cluster") stays in
     Evidence: `checks` covers only what CI shows.
5. **Package body**: the fields above, in that order. A package that is not started may have only Repos, Depends on,
   Build and Done when. The builder accepts any Markdown here, so specs with other fields still build.
6. **Status lives in the package line**, not in prose, so the table and the filters stay true. The Strip Board holds
   what is happening now; the spec holds what was agreed and whether it is done.
7. **Public pages**: no account ids, bucket names or other real identifiers.

## Files

- `build_spec.py`: the generator (needs `markdown-it-py`).
- `check_spec.py`: checks ids, statuses, fields, dependencies and waves; run it before the generator.
- `spec-template.html`: the page (light and dark).
- `specs/<name>/spec.md`: one folder per spec; `spec.html` is built, never edited by hand.
