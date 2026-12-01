#!/usr/bin/env python3
"""The waiting period a moved pin sits out before it is signed with nobody's
approval, and the list of what is left for a person.

    tools/pin-wait.py weigh SEEN TODAY        every pack file the tree moved, noted in SEEN/seen.json
                                              with the day its newer pin was first seen; one that has
                                              not waited its kind's days is put back as it was
    tools/pin-wait.py hold SEEN PATH WHY...   a pack folder left for a person, with why, in
                                              SEEN/held.txt; its moved file is put back

A third party's entry followed in its own repository waits the same way
(entry(), asked by tools/follow.py), under its name and the commit it
would move to, for the days pin-waits.json gives `third-party`.

A release its maker pulls is usually pulled within days, so a pin moves by
itself only once the version it would move to has been its maker's newest
for a while: a day for a coding agent, a few days for the rest
(pin-waits.json, main's own). The day is the catalog's own, the day this
job first saw that exact newer pin, never a date a maker states. A newer
one seen meanwhile starts the wait again, and a pack whose newer pin keeps
changing for longer than `longest` days is not waited out for ever: it is
left for a person.

SEEN is a checkout of the branch `seen`, which the job's writer pushes when
this is done and which holds nothing but these two files. What it says
gives nothing away to main: a pin moves only when the tree the pin tool
wrote holds it, and what is signed is held to its shape by moved-pins.py.
The pins workflow reads held.txt for what to propose as a pull request.
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(HERE)
FILE = re.compile(r"packs/((official|agents|services|aerie)/[a-z0-9][a-z0-9-]{0,40}/bbtool\.json|(apps)/[a-z0-9][a-z0-9-]{0,40}/compose\.yml)")
# A third party's entry, followed in a repository of its own (tools/follow.py).
ENTRY = re.compile(r"entry:[A-Za-z0-9][A-Za-z0-9._-]{0,80}")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def waits():
    """{kind: days}, from main's own pin-waits.json beside these tools."""
    with open(os.path.join(os.path.dirname(HERE), "pin-waits.json"), encoding="utf-8") as f:
        d = json.load(f)
    return {k: int(v) for k, v in d.items() if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 365}


def days(a, b):
    return (datetime.date.fromisoformat(b) - datetime.date.fromisoformat(a)).days


def _git(*args):
    return subprocess.run(["git", "-C", ROOT, "-c", "core.fsmonitor=false", *args], capture_output=True, text=True, check=False)


def moved_files():
    """The pack files the tree changed from HEAD."""
    out = _git("status", "--porcelain", "--", "packs").stdout.splitlines()
    return sorted(ln[3:] for ln in out if FILE.fullmatch(ln[3:]))


def put_back(path):
    _git("checkout", "--", path)


def _load(seen):
    try:
        with open(os.path.join(seen, "seen.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in d.items() if isinstance(v, dict) and (FILE.fullmatch(k) or ENTRY.fullmatch(k))
            and all(isinstance(v.get(x), str) and DAY.fullmatch(v[x]) for x in ("since", "first"))} if isinstance(d, dict) else {}


def one(e, sha, today, need, longest):
    """(the record of one newer pin after today, verdict, words): `e` is
    what was recorded of it before, `sha` what it would move to now."""
    e = e or {}
    first = e.get("first") or today
    since = e["since"] if e.get("sha256") == sha else today
    waited = days(since, today)
    if waited >= need:
        said = ("move", f"its newer pin was first seen {since}, {waited} day(s) ago")
    elif days(first, today) > longest:
        said = ("hold", f"its newer pin has kept changing since {first}, longer than is waited out")
    else:
        said = ("wait", f"its newer pin was first seen {since}: {need - waited} more day(s)")
    return {"sha256": sha, "since": since, "first": first}, said


def weigh(seen, today, files, digest, wait):
    """(the record after today, {file: (verdict, words)}): verdict is move,
    wait or hold. `files` are the pack files that moved, `digest` gives a
    file's sha256 as the tree holds it now. What is recorded of a third
    party's entry is kept as it is: that is tools/follow.py's to weigh."""
    was, said = _load(seen) if isinstance(seen, str) else dict(seen), {}
    now = {k: v for k, v in was.items() if ENTRY.fullmatch(k)}
    for f in files:
        kind = f.split("/")[1]
        now[f], said[f] = one(was.get(f), digest(f), today, wait.get(kind, max(wait.values())), wait.get("longest", 14))
    return now, said


def entry(seen, today, name, commit):
    """(verdict, words) for a third party's entry that would move to
    `commit`, noted in SEEN/seen.json; with no commit, forgotten."""
    key = f"entry:{name}"
    if not ENTRY.fullmatch(key):
        return "hold", "its name is not one this job keeps a day for"
    os.makedirs(seen, exist_ok=True)
    was, wait = _load(seen), waits()
    if not commit:
        was.pop(key, None)
        said = ("none", "")
    else:
        was[key], said = one(was.get(key), commit, today, wait.get("third-party", max(v for k, v in wait.items() if k != "longest")), wait.get("longest", 14))
    with open(os.path.join(seen, "seen.json"), "w", encoding="utf-8") as out:
        json.dump(was, out, indent=1, sort_keys=True)
        out.write("\n")
    return said


def main(argv):
    if len(argv) >= 4 and argv[0] == "hold" and re.fullmatch(r"packs/[a-z]+/[a-z0-9][a-z0-9-]{0,40}", argv[2]):
        seen, folder, why = argv[1], argv[2], " ".join(argv[3:])
        for f in moved_files():
            if f.startswith(folder + "/"):
                put_back(f)
        with open(os.path.join(seen, "held.txt"), "a", encoding="utf-8") as out:
            out.write(f"{folder} {re.sub(r'[^ -~]', '?', why)[:300]}\n")
        print(f"{folder}: left for a person: {why[:300]}")
        return 0
    if len(argv) == 3 and argv[0] == "weigh" and DAY.fullmatch(argv[2]):
        seen, today = argv[1], argv[2]
        os.makedirs(seen, exist_ok=True)

        def digest(f):
            with open(os.path.join(ROOT, f), "rb") as fh:
                return hashlib.sha256(fh.read()).hexdigest()
        now, said = weigh(seen, today, moved_files(), digest, waits())
        # A new day's list of what is left for a person: yesterday's is spent.
        with open(os.path.join(seen, "held.txt"), "w", encoding="utf-8") as out:
            for f, (verdict, words) in sorted(said.items()):
                print(f"{f}: {verdict}: {words}")
                if verdict != "move":
                    put_back(f)
                if verdict == "hold":
                    out.write(f"{'/'.join(f.split('/')[:3])} {words}\n")
        with open(os.path.join(seen, "seen.json"), "w", encoding="utf-8") as out:
            json.dump(now, out, indent=1, sort_keys=True)
            out.write("\n")
        return 0
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
