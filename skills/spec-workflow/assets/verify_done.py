#!/usr/bin/env python3
"""Check a spec's executable "Done when" against CI on main.

A package line may carry `checks=` (see SPEC-FORMAT.md): a `;`-separated list where each entry is either a CI job
name (`admission-policy`) or `<job>:<Go test name>` (`go:TestParseHeader`). For each card with checks, this reads the
latest completed runs on `main` of the card's repository and reports, per entry:

  pass       the job's latest completed run on main succeeded and, for a test entry, the test ran and passed in it
  fail       the job failed, or the test is reported as failing
  not-found  no run on main has that job, or the test does not exist at the run's commit (renamed or deleted)

A test passes when the job's log shows `--- PASS: <name>`, or when the test function exists at the run's commit and
the log shows its package as `ok` (CI that runs `go test ./...` without -v prints only package lines). A test that
calls t.Skip still counts as passed in the second case; name a `-v` job when that matters.

Usage: verify_done.py SPEC.md --checkout DIR [--repo OWNER/NAME] [--json OUT] [--runs N]
  --checkout  a local clone of the repository (used for `git grep` at the run's commit; fetched first)
  --repo      the repository when a card has no pr= to name it
A job name also matches every leg of a matrix job ("cmp-conformance" for "cmp-conformance (3.6.2)"); it passes only
when every leg of the newest run that has it passed.
Exit status: 0 when every check passes, 1 otherwise, 2 on usage errors.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys

PKG_HEAD = re.compile(r"^###\s+`?([A-Z][A-Z0-9]*-\d+[a-z]?)`?\b")
META = re.compile(r"^<!--\s*pkg\s+(.*?)\s*-->\s*$")
PR_REPO = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/pull/\d+")


def cards(text):
    """Yield (id, attrs, line number) for every package line."""
    pid = None
    for n, line in enumerate(text.splitlines(), 1):
        m = PKG_HEAD.match(line)
        if m:
            pid = m.group(1)
            continue
        mm = META.match(line.strip())
        if mm and pid:
            attrs = dict(kv.split("=", 1) for kv in mm.group(1).split() if "=" in kv)
            yield pid, attrs, n
            pid = None


def parse_checks(value):
    out = []
    for entry in filter(None, (e.strip() for e in value.split(";"))):
        job, _, test = entry.partition(":")
        out.append((job, test or None))
    return out


class GitHub:
    """The CI and source reads verify_done needs. Tests replace it with a fake."""

    def __init__(self, checkout, runs):
        self.checkout, self.runs, self._logs, self._jobs = checkout, runs, {}, {}

    def _gh(self, *args):
        return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout

    def latest_job(self, repo, job):
        """The newest completed job on main with this name: {id, conclusion, sha, date}, or None."""
        if repo not in self._jobs:
            runs = json.loads(self._gh("run", "list", "--repo", repo, "--branch", "main", "--status", "completed",
                                       "--limit", str(self.runs), "--json", "databaseId,headSha,createdAt"))
            found = {}
            for r in sorted(runs, key=lambda r: r["createdAt"], reverse=True):
                jobs = json.loads(self._gh("run", "view", str(r["databaseId"]), "--repo", repo, "--json", "jobs"))["jobs"]
                legs = {}  # a matrix job's legs ("cmp-conformance (3.6.2)") answer to the job's own name too
                for j in jobs:
                    if j.get("conclusion") in (None, "", "skipped", "cancelled"):
                        continue
                    for name in {j["name"], re.sub(r" \(.*\)$", "", j["name"])}:
                        legs.setdefault(name, []).append(j)
                for name, js in legs.items():
                    if name not in found:
                        bad = [j for j in js if j["conclusion"] != "success"]
                        found[name] = {"id": js[0]["databaseId"], "run": r["databaseId"],
                                       "conclusion": bad[0]["conclusion"] if bad else "success",
                                       "sha": r["headSha"], "date": r["createdAt"][:10], "legs": len(js)}
            self._jobs[repo] = found
        return self._jobs[repo].get(job)

    def log(self, repo, j):
        key = j["id"]
        if key not in self._logs:
            self._logs[key] = self._gh("run", "view", str(j["run"]), "--repo", repo, "--job", str(j["id"]), "--log")
        return self._logs[key]

    def test_package(self, sha, test):
        """The Go import path of the package that defines test at sha, or None if no _test.go defines it."""
        subprocess.run(["git", "-C", self.checkout, "fetch", "--quiet", "origin", sha], capture_output=True)
        g = subprocess.run(["git", "-C", self.checkout, "grep", "-l", "-E", rf"^func {re.escape(test)}\(", sha,
                            "--", "*_test.go"], capture_output=True, text=True)
        files = [l.split(":", 1)[1] for l in g.stdout.splitlines() if ":" in l]
        if not files:
            return None
        d = files[0].rsplit("/", 1)[0] if "/" in files[0] else "."
        mod_dir, rel = d, ""
        while True:  # the nearest go.mod above the test's directory names the module
            gm = subprocess.run(["git", "-C", self.checkout, "show", f"{sha}:{(mod_dir + '/') if mod_dir != '.' else ''}go.mod"],
                                capture_output=True, text=True)
            if gm.returncode == 0:
                mod = re.search(r"^module\s+(\S+)", gm.stdout, re.M).group(1)
                return mod + (("/" + rel) if rel else "")
            if mod_dir == ".":
                return None
            head, _, tail = mod_dir.rpartition("/")
            rel = tail + (("/" + rel) if rel else "")
            mod_dir = head or "."


def check(gh, repo, job, test):
    j = gh.latest_job(repo, job)
    if j is None:
        return "not-found", f"no completed run on main has a job named {job!r}"
    if j["conclusion"] != "success":
        return "fail", f"{job} {j['conclusion']} on main {j['sha'][:8]} ({j['date']})"
    if not test:
        return "pass", f"{job} success on main {j['sha'][:8]} ({j['date']})"
    pkg = gh.test_package(j["sha"], test)
    if pkg is None:
        return "not-found", f"no test named {test} at {j['sha'][:8]} (renamed or deleted?)"
    log = gh.log(repo, j)
    if re.search(rf"--- FAIL: {re.escape(test)}\b", log):
        return "fail", f"{test} failed in {job} at {j['sha'][:8]}"
    if re.search(rf"--- PASS: {re.escape(test)}\b", log):
        return "pass", f"{test} passed in {job} at {j['sha'][:8]} ({j['date']})"
    if re.search(rf"(^|\s)ok\s+{re.escape(pkg)}(\s|$)", log, re.M):
        return "pass", f"{test} in {pkg}, package ok in {job} at {j['sha'][:8]} ({j['date']})"
    return "not-found", f"{job} at {j['sha'][:8]} shows no result for {test} or for its package {pkg}"


def verify(text, gh, default_repo=None):
    results = []
    for pid, attrs, n in cards(text):
        if "checks" not in attrs:
            continue
        m = PR_REPO.match(attrs.get("pr", ""))
        repo = m.group(1) if m else default_repo
        entries = []
        for job, test in parse_checks(attrs["checks"]):
            if repo is None:
                entries.append({"check": job + (":" + test if test else ""), "result": "not-found",
                                "detail": "no repository: add pr= to the card or pass --repo"})
                continue
            r, d = check(gh, repo, job, test)
            entries.append({"check": job + (":" + test if test else ""), "result": r, "detail": d})
        results.append({"id": pid, "line": n, "repo": repo, "checks": entries,
                        "verified": bool(entries) and all(e["result"] == "pass" for e in entries)})
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec")
    ap.add_argument("--checkout", required=True)
    ap.add_argument("--repo")
    ap.add_argument("--json")
    ap.add_argument("--runs", type=int, default=30)
    a = ap.parse_args(argv)
    text = open(a.spec, encoding="utf-8").read()
    results = verify(text, GitHub(a.checkout, a.runs), a.repo)
    if not results:
        print("no card carries checks=")
        return 2
    for c in results:
        print(f"{c['id']}: {'verified' if c['verified'] else 'NOT verified'}")
        for e in c["checks"]:
            print(f"  {e['result']:9} {e['check']}  ({e['detail']})")
    if a.json:
        out = {"spec": a.spec, "checked": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
               "cards": {c["id"]: c for c in results}}
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    return 0 if all(c["verified"] for c in results) else 1


if __name__ == "__main__":
    sys.exit(main())
