#!/usr/bin/env python3
"""Check a Spec Sheet: package ids, statuses, fields, dependencies and waves.

    python3 check_spec.py <spec.md> [...]            problems, one a line; exit 1 if any is an error
    python3 check_spec.py --plan <spec.md>           the board's `plan` documents, one JSON line per series
    python3 check_spec.py --against <plan> <spec.md> where the board's `plan` and the spec disagree; <plan> is the output
                                                     of db_query or db_list on `plan`, saved to a file

Errors are mistakes in any spec. Warnings are things an older spec may have for a reason (a card with other fields).
A package's state on the board is the spec's status word, unchanged: there is no second vocabulary to translate to.
"""
import json
import pathlib
import re
import sys

ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+[a-z]?\d*"
STATUSES = {"done", "live", "built", "verified", "in-progress", "review", "draft", "proposal", "not-started", "later",
            "unverified", "blocked", "owner", "dropped", "superseded"}
PROVEN = {"done", "live", "verified"}
FIELDS = ["Repos", "Depends on", "Build", "Done when", "Rollout", "User steps", "Evidence"]
NEEDED = FIELDS[:4]
# How the board page groups states. Two states in one group draw the same bar, so only a different group is drift.
GROUP = {**dict.fromkeys(("done", "live", "verified", "closed", "complete"), "done"),
         **dict.fromkeys(("built", "merged", "released", "unverified"), "built"),
         **dict.fromkeys(("in-progress", "review", "running", "building", "verifying", "fix-open"), "active"),
         **dict.fromkeys(("blocked", "owner"), "blocked"),
         **dict.fromkeys(("later", "deferred", "trigger", "on-trigger", "dropped", "parked", "superseded", "withdrawn"), "later")}


def group(state):
    return GROUP.get(str(state or "").lower(), "todo")


def parse(text):
    """The front matter, and the sections with their packages. Code blocks are skipped."""
    meta, sections, card, fence, start = {}, [], None, False, 0
    lines = text.splitlines()
    if lines and lines[0] == "---":
        for n, line in enumerate(lines[1:], 1):
            if line == "---":
                start = n + 1
                break
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    for n, line in enumerate(lines[start:], start + 1):
        if line.lstrip().startswith("```"):
            fence = not fence
        if fence:
            continue
        if line.startswith("## "):
            title = line[3:].strip()
            slug = re.search(r"\{#([a-z0-9-]+)\}\s*$", title)
            card = None
            sections.append({"title": re.sub(r"\s*\{#.*\}\s*$", "", title), "slug": slug and slug.group(1), "line": n,
                             "packages": [], "lines": []})
        elif line.startswith("### ") and sections:
            m = re.match(rf"({ID})\s*(?:·|:|—|-)\s*(.+)$", re.sub(r"[`*_]", "", line[4:].strip()))
            card = m and {"id": m.group(1), "title": m.group(2), "line": n, "pkg": None, "fields": [], "evidence": ""}
            if card:
                sections[-1]["packages"].append(card)
        elif card:
            m = re.match(r"^<!--\s*pkg\s+(.*?)\s*-->\s*$", line.strip())
            if m and card["pkg"] is None:
                card["pkg"] = dict(kv.split("=", 1) for kv in m.group(1).split() if "=" in kv)
                continue
            f = re.match(r"^(?:[-*]\s+)?\*\*([A-Z][\w ]*?)[.:]?\*\*[.:]?(.*)$", line)
            if f:
                card["fields"].append(f.group(1))
            if card["fields"] and card["fields"][-1] == "Evidence":
                card["evidence"] += f.group(2) if f else line
        elif sections:
            sections[-1]["lines"].append((n, line))
    return meta, sections


def ids_in(cell):
    """The package ids a table cell names; `A-1..A-3` and `A-1 to A-3` are ranges."""
    out = []
    for a, b in re.findall(rf"({ID})\s*(?:\.\.+|…|–|to|through)\s*({ID})", cell):
        (pa, na), (pb, nb) = a.rsplit("-", 1), b.rsplit("-", 1)
        if pa == pb and na.isdigit() and nb.isdigit():
            out += [f"{pa}-{i}" for i in range(int(na), int(nb) + 1)]
    return out + [i for i in re.findall(rf"(?<![\w-])({ID})(?![\w-])", cell) if i not in out]


def waves_of(sections):
    """The rows of every table whose first two columns are Wave and Packages."""
    out = []
    for s in sections:
        table = False
        for n, line in s["lines"]:
            cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
            if len(cells) < 2:
                table = False
            elif cells[0].lower() == "wave" and cells[1].lower().startswith("package"):
                table = True
            elif table and not re.fullmatch(r":?-+:?", cells[0]):
                name = re.sub(r"[`*_]", "", cells[0])
                out.append({"id": name.split()[0].rstrip(":,.") if name else "?", "line": n, "packages": ids_in(cells[1])})
    return out


def check(text):
    """(errors, warnings), each a list of (line, message)."""
    meta, sections = parse(text)
    errors, warnings = [], []
    if not meta.get("title"):
        errors.append((1, "no title in the front matter"))
    head = text.split("\n## ", 1)[0]
    status = re.search(r"^\**Status:?\**:?\s*(.+)$", head, re.M | re.I)
    if not status:
        warnings.append((1, "no status line above the first section (Status: draft, or Approved by <owner>, YYYY-MM-DD)"))
    elif not re.search(r"draft|approved by .*\d{4}-\d\d-\d\d", status.group(1), re.I):
        warnings.append((1, "the status line is neither draft nor 'Approved by <owner>, YYYY-MM-DD'"))
    cards, slugs = {}, {}
    for s in sections:
        if not s["slug"]:
            warnings.append((s["line"], f"section '{s['title']}' has no {{#slug}}, so its link changes with its title"))
        elif s["slug"] in slugs:
            errors.append((s["line"], f"section link #{s['slug']} is used twice (also on line {slugs[s['slug']]})"))
        else:
            slugs[s["slug"]] = s["line"]
        for c in s["packages"]:
            if c["id"] in cards:
                errors.append((c["line"], f"{c['id']} is used twice (also on line {cards[c['id']]['line']})"))
            cards.setdefault(c["id"], c)
    series = {i.rsplit("-", 1)[0] for i in cards}
    state = {i: (c["pkg"] or {}).get("status") for i, c in cards.items()}
    deps = {}
    for i, c in cards.items():
        if c["pkg"] is None:
            errors.append((c["line"], f"{i} has no package line (<!-- pkg status=... -->) under its heading"))
            continue
        if state[i] not in STATUSES:
            errors.append((c["line"], f"{i} has status {state[i]!r}; use one of {', '.join(sorted(STATUSES))}"))
        if state[i] in PROVEN and not c["pkg"].get("pr") and len(c["evidence"].strip()) < 10:
            warnings.append((c["line"], f"{i} is {state[i]} with no Evidence and no pr= on its package line"))
        missing = [f for f in NEEDED if f not in c["fields"]]
        if missing:
            warnings.append((c["line"], f"{i} has no {', '.join(missing)}"))
        order = [FIELDS.index(f) for f in c["fields"] if f in FIELDS]
        if order != sorted(order):
            warnings.append((c["line"], f"{i} has its fields out of order"))
        deps[i] = [d for d in c["pkg"].get("depends", "").split(",") if d]
        for d in deps[i]:
            if d not in cards:
                # Another spec's package is fine; an unknown number in one of this spec's own series is a mistake.
                (errors if d.rsplit("-", 1)[0] in series else warnings).append(
                    (c["line"], f"{i} depends on {d}, which is not in this spec"))
            elif state[i] in PROVEN and state[d] in {"proposal", "draft", "not-started", "blocked"}:
                warnings.append((c["line"], f"{i} is {state[i]}, but {d}, which it depends on, is {state[d]}"))
    seen = {}

    def walk(i, path):
        seen[i] = "open"
        for d in deps.get(i, []):
            if seen.get(d) == "open":
                errors.append((cards[i]["line"], "dependencies go round in a circle: " + " -> ".join(path[path.index(d):] + [d])))
            elif d in deps and d not in seen:
                walk(d, path + [d])
        seen[i] = "closed"
    for i in deps:
        if i not in seen:
            walk(i, [i])
    for w in waves_of(sections):
        for i in w["packages"]:
            if i not in cards:
                warnings.append((w["line"], f"wave {w['id']} names {i}, which is not in this spec"))
            elif (cards[i]["pkg"] or {}).get("wave") not in (None, "", w["id"]):
                warnings.append((w["line"], f"{i} is in wave {w['id']} here and in {cards[i]['pkg']['wave']} on its card"))
    return sorted(errors), sorted(warnings)


def plan(text):
    out = []
    for s in parse(text)[1]:
        if not s["packages"]:
            continue
        prefixes = [c["id"].rsplit("-", 1)[0] for c in s["packages"]]
        doc = {"id": max(sorted(set(prefixes)), key=prefixes.count), "title": s["title"], "order": len(out) + 1, "packages": []}
        for c in s["packages"]:
            p = c["pkg"] or {}
            doc["packages"].append({"id": c["id"], "title": c["title"], "state": p.get("status", "not-started"),
                                    **{k: p[k] for k in ("wave", "strip", "pr") if p.get(k)}})
        out.append(doc)
    return out


def against(board_text, text):
    """Packages whose state on the board falls in another group than in the spec, and those the board lacks."""
    board = {}
    for line in board_text.splitlines():
        if line.startswith("{"):
            d = json.loads(line)
            for p in (d.get("data") or d).get("packages") or []:
                board[p["id"]] = p.get("state")
    spec = {p["id"]: p["state"] for d in plan(text) for p in d["packages"]}
    return ([f"{i}: {s} in the spec, {board[i] or 'no state'} on the board" for i, s in spec.items()
             if i in board and group(s) != group(board[i])]
            + [f"{i}: in the spec, not on the board" for i in spec if i not in board])


def main(argv):
    def read(f):
        return pathlib.Path(f).read_text(encoding="utf-8")
    if argv[:1] == ["--plan"] and len(argv) == 2:
        for d in plan(read(argv[1])):
            print(json.dumps(d, ensure_ascii=False))
        return 0
    if argv[:1] == ["--against"] and len(argv) == 3:
        found = against(read(argv[1]), read(argv[2]))
        print("\n".join(found) or "the board's plan matches the spec")
        return 1 if found else 0
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    bad = False
    for f in argv:
        errors, warnings = check(read(f))
        bad = bad or bool(errors)
        for kind, found in (("error", errors), ("warning", warnings)):
            for line, message in found:
                print(f"{f}:{line}: {kind}: {message}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
