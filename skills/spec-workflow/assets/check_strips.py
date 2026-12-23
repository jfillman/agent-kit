#!/usr/bin/env python3
"""Check Strip Board strips against STRIP-BOARD-PROTOCOL.md before they are written.

Usage:
    python3 ~/.claude/skills/spec-workflow/assets/check_strips.py strip.json [more.json ...]
    echo '{"id":"Y-1",...}' | python3 ~/.claude/skills/spec-workflow/assets/check_strips.py -

Each input is one strip or one `log` entry as a JSON object, a JSON list of strips, or JSON lines (one strip per line, as the db_ tools
print them; a line of the form {"id":..., "data": {...}} is unwrapped). Prints one line per problem and exits 1 if
there is any, 0 if every strip conforms.

The same rules run in the board page (strip-board.html and architect-board.html, function protocolProblems), which marks a strip that
breaks them. Change both together; tests: test_check_strips.py.
"""
import datetime
import json
import re
import shlex
import sys

KINDS = {"ask", "yours", "owner", "advice", "spec", "mgr", "message", "work", "change", "risk", "issue"}
PREFIX_KIND = {"A": {"ask"}, "Y": {"yours"}, "M": {"mgr", "message"}, "W": {"work"}, "S": {"spec"}, "P": {"advice"},
               "O": {"owner"}, "C": {"change"}, "R": {"risk"}, "I": {"issue"}}
YOURS_STATES = {"open", "done"}
CLOSED_STATES = {"done", "closed", "answered", "withdrawn", "superseded", "declined", "accepted", "parked",
                 "cancelled", "live", "verified", "fixed"}
MERGE_TITLE = re.compile(r"^Merge ([\w.-]+)#(\d+): \S")
PR_URL = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)$")
SHA = re.compile(r"^[0-9a-f]{40}$")
# The GitHub owner is never hardcoded: it is read from the strip's PR link, and the command must name the same one.
MERGE_CMD_FORM = "gh pr merge <n> --repo <owner>/<repo> [--auto] --merge --match-head-commit <40-hex sha> [--delete-branch]"
SKEW = datetime.timedelta(minutes=2)


def _time(value):
    if not isinstance(value, str):
        return None
    try:
        t = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    # Machine times are UTC with a zone (date -u +%Y-%m-%dT%H:%M:%SZ); one without a zone is reported, not guessed.
    return t if t.tzinfo is not None else None


LOG_KINDS = {"shipped", "result", "finding", "problem", "progress"}


def log_problems(e, now=None):
    """Problems of one `log` entry: what the owner reads in Latest."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    out = []
    text = e.get("text")
    if not isinstance(text, str) or not text.strip():
        out.append("a log entry needs text; the page shows nothing else")
    elif len(text) > 320:
        out.append(f"text is {len(text)} characters; keep it to one or two sentences and put the rest in detail")
    if e.get("kind") not in LOG_KINDS:
        out.append(f"kind is one of {', '.join(sorted(LOG_KINDS))}, not {e.get('kind')!r}")
    for field in ("strip", "by"):
        if not e.get(field):
            out.append(f"{field} is missing")
    at = _time(e.get("at"))
    if at is None:
        out.append("at is not an ISO time with a zone")
    elif at > now + SKEW:
        out.append("at is in the future")
    unknown = set(e) - {"at", "strip", "kind", "text", "by", "detail", "links"}
    if unknown:
        out.append(f"the page does not show {', '.join(sorted(unknown))}")
    return out


def is_log(d):
    """A log entry names the strip it is about; a strip has an id of its own."""
    return "at" in d and ("strip" in d or "text" in d) and "state" not in d


def problems(s, now=None):
    """Return a list of protocol problems for one strip (empty when it conforms)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    out = []
    sid = s.get("id") or "?"
    kind = s.get("kind")
    state = s.get("state")
    if kind not in KINDS:
        out.append(f"unknown kind {kind!r}")
    prefix = sid.split("-", 1)[0]
    if prefix in PREFIX_KIND and kind in KINDS and kind not in PREFIX_KIND[prefix]:
        out.append(f"id {sid} needs kind {sorted(PREFIX_KIND[prefix])[0]!r}, not {kind!r}")
    if kind == "yours" and state not in YOURS_STATES:
        out.append(f"a yours strip is 'open' or 'done', not {state!r} (the page treats anything else as closed)")

    links = s.get("links")
    if links is not None:
        if not isinstance(links, list):
            out.append("links must be a list")
        else:
            for link in links:
                if not isinstance(link, dict) or not str(link.get("url", "")).startswith("https://"):
                    out.append(f"each link is {{label, url}} with a full https URL, not {link!r}")

    for field in ("created", "updated"):
        if field in s:
            t = _time(s[field])
            if t is None:
                out.append(f"{field} is not an ISO time with a zone (use date -u ...Z): {s[field]!r}")
            elif t > now + SKEW:
                out.append(f"{field} {s[field]} is in the future (use date -u)")

    needs = s.get("needs")
    is_closed = state in CLOSED_STATES
    if needs is not None:
        if not isinstance(needs, dict):
            out.append("needs must be an object {action, cmd?, why, default?, since}")
        else:
            if kind in ("mgr", "message"):
                out.append("needs is for the owner only; put what you need from an agent in next")
            done = bool(needs.get("done_at"))
            if is_closed and not done:
                out.append("closed strip still has an open needs (delete it or set needs.done_at)")
            if not done:
                for field in ("action", "why", "since"):
                    if not needs.get(field):
                        out.append(f"needs.{field} is missing")
                t = _time(needs.get("since"))
                if needs.get("since") and t is None:
                    out.append(f"needs.since is not an ISO time with a zone: {needs.get('since')!r}")
                elif t is not None and t > now + SKEW:
                    out.append(f"needs.since {needs['since']} is in the future")
    elif kind == "yours" and state == "open":
        out.append("an open yours strip needs a needs object with the action")

    title = s.get("title") or ""
    if kind == "yours" and title.startswith("Merge"):
        out.extend(_merge_problems(title, links, needs if isinstance(needs, dict) else {}))

    if kind == "ask":
        options = s.get("options")
        if not isinstance(options, list) or not options:
            out.append("an ask needs options [{key, label, note?}]")
        else:
            keys = [o.get("key") for o in options if isinstance(o, dict)]
            if len(keys) != len(options) or not all(keys) or not all(isinstance(o.get("label"), str) for o in options):
                out.append("each option is {key, label, note?}; plain strings render as 'undefined'")
            if s.get("recommend") not in keys:
                out.append(f"recommend {s.get('recommend')!r} is not one of the option keys {keys}")
    return out


def _parse_merge_cmd(cmd):
    """Return (number, owner/repo, problem) for a merge command; problem is None when the form is right."""
    try:
        t = shlex.split(cmd)
    except ValueError:
        return None, None, "needs.cmd does not parse"
    if len(t) < 4 or t[:3] != ["gh", "pr", "merge"] or not t[3].isdigit():
        return None, None, f"needs.cmd must be '{MERGE_CMD_FORM}'"
    num, repo, sha, merge, rest = t[3], None, None, False, t[4:]
    i = 0
    while i < len(rest):
        flag = rest[i]
        if flag in ("--repo", "-R") and i + 1 < len(rest):
            repo, i = rest[i + 1], i + 2
        elif flag == "--match-head-commit" and i + 1 < len(rest):
            sha, i = rest[i + 1], i + 2
        elif flag == "--merge":
            merge, i = True, i + 1
        elif flag in ("--delete-branch", "--auto"):
            i += 1
        else:
            return num, repo, f"needs.cmd has {flag!r}; the form is '{MERGE_CMD_FORM}'"
    if not repo or repo.count("/") != 1:
        return num, repo, "needs.cmd must name the repository as --repo <owner>/<repo>"
    if not merge:
        return num, repo, "needs.cmd must use --merge (these repositories keep merge commits)"
    if not sha or not SHA.match(sha):
        return num, repo, "needs.cmd must pin --match-head-commit <full 40-hex sha of the head you checked>"
    return num, repo, None


def _merge_problems(title, links, needs):
    out = []
    m = MERGE_TITLE.match(title)
    if not m:
        out.append("a merge strip covers one PR, titled 'Merge <repo>#<n>: <what it does>'")
        return out
    repo, num = m.group(1), m.group(2)
    owner_repo = None
    if not isinstance(links, list) or len(links) != 1:
        out.append("a merge strip has exactly one link, to its PR")
    else:
        u = PR_URL.match(str(links[0].get("url", "")) if isinstance(links[0], dict) else "")
        if not u or u.group(2) != repo or u.group(3) != num:
            out.append(f"the link must be https://github.com/<owner>/{repo}/pull/{num}")
        else:
            owner_repo = f"{u.group(1)}/{repo}"
    if needs.get("done_at"):
        return out
    c_num, c_repo, problem = _parse_merge_cmd(needs.get("cmd") or "")
    if problem:
        out.append(problem)
    elif c_num != num or c_repo.split("/")[1] != repo:
        out.append(f"needs.cmd merges {c_repo}#{c_num}, but the strip is {repo}#{num}")
    elif owner_repo and c_repo != owner_repo:
        out.append(f"needs.cmd names {c_repo}, but the link is {owner_repo}")
    return out


def _strips(text):
    text = text.strip()
    if not text:
        return []
    try:
        doc = json.loads(text)
        items = doc if isinstance(doc, list) else [doc]
    except json.JSONDecodeError:
        items = [json.loads(line) for line in text.splitlines() if line.strip().startswith("{")]
    out = []
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("data"), dict) and "kind" not in item:
            data = dict(item["data"])
            data.setdefault("id", item.get("id"))
            item = data
        out.append(item)
    return out


def main(argv):
    paths = argv[1:] or ["-"]
    bad = 0
    for path in paths:
        text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
        for s in _strips(text):
            log = is_log(s)
            for p in log_problems(s) if log else problems(s):
                print(f"{'log entry ' + str(s.get('strip', '?')) if log else s.get('id', '?')}: {p}")
                bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
