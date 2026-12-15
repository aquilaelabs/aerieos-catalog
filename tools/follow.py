#!/usr/bin/env python3
"""A third party's pack followed where its own repository moved.

    tools/follow.py look [--write]         each third party's entry whose repository's default branch
                                           moved its pack: NAME move|ask|none WHY. With --write the
                                           index's entry of each `move` pins the new commit
    tools/follow.py look --write --asks    the same for each `ask`: what a pull request proposes
    tools/follow.py look ... --seen DIR TODAY   a `move` waits its days first (tools/pin-wait.py's
                                           count, kept in DIR): until then it is a `wait`
    tools/follow.py held --from REF        every third party's entry HEAD's index moved since REF was
                                           one this may move by itself: exit 1 naming each that was not

A third party's pack lives in its author's repository, and the index pins a
commit of it. Nobody should have to open a pull request for every release
of the tool a pack installs, so the daily jobs look at each such
repository's default branch themselves. What happens with a newer commit
is decided by two things:

  - whether the pack changed by a moved pin and nothing else between the
    commit pinned and the new one: its manifest alone, held to the shape
    tools/moved-pins.py holds Aerie's own packs to (a version, a digest, a
    lock's files, the same hosts and folders, every other word as it was);
  - whether a maintainer marked the entry to be followed (follows.json,
    main's own, changed only by a maintainer's merge).

Both, and the entry is a `move`: the moved pins workflow pins the new
commit, checks it as it checks its own (the wait, the catalog's check, the
install in a sandbox) and signs it with nobody's approval. Either missing,
and it is an `ask`: the pins workflow opens the pull request itself, saying
what changed, for a maintainer to read and sign. An author never opens one
by hand for a new version. A branch that no longer holds the pinned commit
is said and never followed.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(HERE)
SELF = ("https://github.com/aquilaelabs/aerieos-catalog", "https://github.com/aquilaelabs/builderbot-catalog")
URL = re.compile(r"https://[A-Za-z0-9.-]{1,100}(/[A-Za-z0-9._-]{1,100}){1,4}")
COMMIT = re.compile(r"[0-9a-f]{40}")
PATH = re.compile(r"[a-z0-9][\w./-]{0,120}")
# A suite's repository is one on disk; a run only ever follows https.
LOCAL = os.environ.get("FOLLOW_FILE_URLS") == "1"

_spec = importlib.util.spec_from_file_location("moved_pins", os.path.join(HERE, "moved-pins.py"))
assert _spec and _spec.loader
mp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mp)
_pspec = importlib.util.spec_from_file_location("prove", os.path.join(HERE, "prove.py"))
assert _pspec and _pspec.loader
prove = importlib.util.module_from_spec(_pspec)
_pspec.loader.exec_module(prove)


def follows():
    """The names a maintainer marked, from main's own follows.json beside these tools."""
    try:
        with open(os.path.join(os.path.dirname(HERE), "follows.json"), encoding="utf-8") as f:
            d = json.load(f).get("follows")
    except (OSError, ValueError, AttributeError):
        return set()
    return {n for n in d if isinstance(n, str)} if isinstance(d, list) else set()


def theirs(entry):
    """Whether an entry is a third party's, in a repository of its own."""
    return (isinstance(entry, dict) and entry.get("tier") not in ("official", "aerie")
            and str(entry.get("url") or "").rstrip("/") not in SELF)


def _git(tmp, *args, raw=False):
    r = subprocess.run(["git", "-C", tmp, "-c", "core.fsmonitor=false", *args], capture_output=True, timeout=300, check=False,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    return r if raw else (r.returncode, r.stdout.decode("utf-8", "replace").strip())


def weigh(entry, tmp):
    """(verdict, why, new commit, its archive's sha256) for one third
    party's entry, its repository fetched into the empty folder `tmp`:
    verdict is none, pins (a moved pin and nothing else) or more."""
    url, was, path = str(entry.get("url") or "").rstrip("/"), str(entry.get("commit") or ""), str(entry.get("path") or "").strip("/")
    if not (URL.fullmatch(url) or (LOCAL and url.startswith("file:///"))) or not COMMIT.fullmatch(was):
        return "none", "its entry names no repository and commit to follow", "", ""
    if path and (not PATH.fullmatch(path) or ".." in path.split("/")):
        return "none", "its folder is not a plain path", "", ""
    subprocess.run(["git", "init", "-q", "--bare", tmp], check=False, capture_output=True)
    if _git(tmp, "fetch", "-q", "--no-tags", url, "HEAD")[0] != 0:
        return "none", "its repository could not be read", "", ""
    tip = _git(tmp, "rev-parse", "FETCH_HEAD")[1]
    if tip == was:
        return "none", "its branch is at the commit pinned", "", ""
    if _git(tmp, "merge-base", "--is-ancestor", was, tip)[0] != 0:
        return "more", "its branch no longer holds the commit pinned, which a person looks at", "", ""
    code, names = _git(tmp, "diff", "--name-only", "--no-renames", was, tip, "--", *([path] if path else []))
    changed = [n for n in names.splitlines() if n]
    if code != 0:
        return "none", "its change could not be read", "", ""
    if not changed:
        return "none", "nothing of the pack changed", "", ""
    at = f"{path}/" if path else ""
    arch = _git(tmp, "archive", "--format=tar", tip, *([path] if path else []), raw=True)
    sha = hashlib.sha256(arch.stdout).hexdigest() if arch.returncode == 0 else ""
    if not sha:
        return "none", "its archive could not be made", "", ""
    said, why = [], []
    for n in changed:
        rel = n[len(at):]
        text = rel == "compose.yml"
        if rel not in ("bbtool.json", "compose.yml"):
            why.append(f"{n[:100]} changed")
            continue

        def read(commit, name=n, text=text):
            code, out = _git(tmp, "show", f"{commit}:{name}")
            if code != 0:
                return None
            if text:
                return out + "\n"
            try:
                return json.loads(out)
            except ValueError:
                return None
        moved, more = (mp.compose_moves if text else mp.manifest_moves)(read(was), read(tip))
        why += more
        if moved:
            said.append(moved)
    if why:
        return "more", "; ".join(why)[:400], tip, sha
    return "pins", "; ".join(said)[:200], tip, sha


def look(index, marked, write=False, asks=False, waited=None):
    """[(name, move|ask|wait|none, why)] for the index's third party
    entries; with `write`, the entries of each move (or, with `asks`, each
    ask) pin the new commit in `index`, which is changed in place.
    `waited(name, commit)` answers (verdict, words) for a pin that would
    move by itself: one that has not waited its days is a `wait`, and one
    that never settles an `ask`. A name it is handed no commit for is
    forgotten."""
    out = []
    for entry in index.get("packs") or []:
        if not theirs(entry):
            continue
        tmp = tempfile.mkdtemp(prefix="follow-")
        try:
            verdict, why, tip, sha = weigh(entry, tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        name = str(entry.get("name") or "")
        if verdict == "none":
            out.append((name, "none", why))
            if waited:
                waited(name, "")
            continue
        does = "move" if verdict == "pins" and name in marked else "ask"
        if does == "ask" and verdict == "pins":
            why = f"a moved pin and nothing else ({why}), and no maintainer marked it to be followed"
        if does == "move" and waited:
            said, words = waited(name, tip)
            if said != "move":
                does, why = ("wait" if said == "wait" else "ask"), f"{why}: {words}"
        out.append((name, does, why))
        if write and tip and does == ("ask" if asks else "move"):
            was = dict(entry)
            entry["commit"], entry["sha256"] = tip, sha
            # A coding agent's proof is of the pin that was walked: its
            # moved pin is unproven until it is. Anything else was walked
            # when it was added, and its proof goes with a moved pin alone
            # (prove.carry): a change that is more than that, written here
            # for a maintainer to look at, is a recipe a person edited,
            # and is walked.
            if does == "move":
                prove.carry(entry, was)
            else:
                entry.pop("proof", None)
    return out


def held(before, after, marked):
    """[why an entry's move from the index `before` to `after` is not one
    this may make by itself]: every third party's entry that moved is one
    a maintainer marked, moved only its pin, and to a commit whose pack
    differs by moved pins alone, asked of its repository again."""
    was = {p.get("name"): p for p in before.get("packs") or [] if isinstance(p, dict)}
    why = []
    for now in after.get("packs") or []:
        old = was.get(now.get("name")) if isinstance(now, dict) else None
        if not theirs(now) or old is None or old == now:
            continue
        name = str(now.get("name"))
        if name not in marked:
            why.append(f"{name} moved, and no maintainer marked it to be followed")
            continue
        # ...and its proof, which the catalog's check holds to the walk it names (prove.held).
        if {k: v for k, v in old.items() if k not in ("commit", "sha256", "proof", "proven")} != {k: v for k, v in now.items() if k not in ("commit", "sha256", "proof", "proven")} \
                or not prove.carried_right(old, now):
            why.append(f"{name} changed more than its commit and its sha256")
            continue
        tmp = tempfile.mkdtemp(prefix="follow-")
        try:
            verdict, said, tip, sha = weigh(old, tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if verdict != "pins":
            why.append(f"{name}: {said or 'nothing to follow'}")
        elif (tip, sha) != (now.get("commit"), now.get("sha256")):
            why.append(f"{name} pins {str(now.get('commit'))[:12]}, and its branch's moved pin is at {tip[:12]}")
    return why


def _index(ref=None):
    if ref:
        r = subprocess.run(["git", "-C", ROOT, "show", f"{ref}:index.json"], capture_output=True, text=True, check=False)
        return json.loads(r.stdout) if r.returncode == 0 else {}
    with open(os.path.join(ROOT, "index.json"), encoding="utf-8") as f:
        return json.load(f)


def _waiting(seen, today):
    """pin-wait.py's count of days for a third party's entry, kept in `seen`."""
    spec = importlib.util.spec_from_file_location("pin_wait", os.path.join(HERE, "pin-wait.py"))
    assert spec and spec.loader
    pw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pw)
    return lambda name, commit: pw.entry(seen, today, name, commit)


def main(argv):
    waited = None
    if len(argv) >= 4 and argv[0] == "look" and argv[-3] == "--seen" and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", argv[-1]):
        waited, argv = _waiting(argv[-2], argv[-1]), argv[:-3]
    if argv[:1] == ["look"] and set(argv[1:]) <= {"--write", "--asks"}:
        index = _index()
        rows = look(index, follows(), "--write" in argv, "--asks" in argv, waited)
        for name, does, why in rows:
            print(name, does, why)
        if "--write" in argv and any(does == ("ask" if "--asks" in argv else "move") for _n, does, _w in rows):
            with open(os.path.join(ROOT, "index.json"), "w", encoding="utf-8") as f:
                json.dump(index, f, indent=1)
                f.write("\n")
        return 0
    if len(argv) == 3 and argv[:2] == ["held", "--from"] and re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", argv[2]) and not argv[2].startswith("-"):
        why = held(_index(argv[2]), _index("HEAD"), follows())
        for w in why:
            print(w, file=sys.stderr)
        return 1 if why else 0
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
