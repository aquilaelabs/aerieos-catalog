#!/usr/bin/env python3
"""Whether a change to the catalog is nothing but pins moved.

    tools/moved-pins.py only --from REF     the tree's HEAD against the commit REF: exit 0, a line
                                            for each pack whose pins moved, when that is all the
                                            change is; exit 1 naming each thing that is more
    tools/moved-pins.py one FILE            one pack file as the tree holds it against HEAD's: exit 0
                                            when its change is moved pins and nothing else
    tools/moved-pins.py histories           put back each history.json the tree changed whose pack
                                            beside it is as HEAD has it: a history moves with its
                                            pack's pins, and one whose move was put back goes with it

An install takes the pin its entry carries and asks nobody what is newest,
so a newer version arrives as a change here: a download's version and
digest, a lock's set of files, an image's digest, and the index's entry
pinning the commit that holds them. That one shape is what the moved pins
workflow signs and lands with nobody's approval (the environment
sign-pins), and this is the gate in front of the key: read by main's own
copy, over the change as data, before the signing job is handed anything
and again over exactly what it is about to push.

What passes, and nothing else:

  - the files changed are a pack's manifest under packs/official, agents,
    services or aerie (bbtool.json), a Docker app's compose.yml under
    packs/apps, the history.json beside one of those that moved, index.json
    and index.sig;
  - in a history: one entry more, at its top, saying the day, the version
    before and after, what moved, the maker's notes for that version as
    plain text and their address, which is the one the pack's own manifest
    gives for that version (its notes.url); every entry it had is as it
    was, the oldest past thirty gone;
  - in a manifest: a `version`, a `sha256` (one, or one for each platform
    it named before), a `rev` one higher, an image's digest under the
    name and tag it had, a lock's files (`files` beside a `lock`), and a
    list of downloads (`fetch`) whose every download comes from a host the
    pack already downloaded from, over https, lands in a folder it already
    wrote to, and is otherwise one of the downloads it was (its platform,
    how its newer version is found), as many as there were but for a
    lock's own files; a download the pack names by its address comes
    from the place it did, its address moved only where a version or a
    digest stands in it (another repository, package or bucket on the
    same host is another download). Every other word is as it was: the
    steps, the variables, what an agent may do, what a service is given;
  - in a compose file: an image's digest, on its own line, under the name
    and tag it had;
  - in the index: its date, and in the entry of each such pack its
    `commit`, `sha256` and the rev it repeats; and, of a third party's pack
    in a repository of its own, its `commit` and `sha256` alone (whether a
    maintainer marked it to be followed, and whether its repository's
    change is moved pins and nothing else, is tools/follow.py's to ask of
    that repository). Every other entry is as it was, and none is added or
    taken out.

Whose a pin is, that each entry's archive is its sha256 and that every
AerieOS release listed takes the entry are the catalog's own check's
(tools/catalog-check.py), run beside this one.
"""
import collections
import json
import os
import re
import subprocess
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
# What a moved pin says of its proof is the prover's to say (prove.carry).
import importlib.util  # noqa: E402
_pspec = importlib.util.spec_from_file_location("prove", os.path.join(HERE, "prove.py"))
assert _pspec and _pspec.loader
prove = importlib.util.module_from_spec(_pspec)
_pspec.loader.exec_module(prove)
# The catalog this reads: the one this file is in, or CATALOG_ROOT's, which
# is how main's copy reads a branch as data.
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(HERE)

MANIFEST = re.compile(r"packs/(official|agents|services|aerie)/([a-z0-9][a-z0-9-]{0,40})/bbtool\.json")
COMPOSE = re.compile(r"packs/(apps)/([a-z0-9][a-z0-9-]{0,40})/compose\.yml")
SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,79}")
NUMBERS = re.compile(r"[0-9]{1,6}(\.[0-9]{1,6}){1,3}")
IMAGE = re.compile(r"([A-Za-z0-9][A-Za-z0-9._/:-]{0,200})@sha256:([0-9a-f]{64})")
IMAGE_LINE = re.compile(r"(\s*image:\s*)([A-Za-z0-9][A-Za-z0-9._/:-]{0,200})@sha256:([0-9a-f]{64})\s*")
HISTORY = re.compile(r"packs/(official|agents|services|aerie|apps)/([a-z0-9][a-z0-9-]{0,40})/history\.json")
HISTORY_MOST, NOTES_MAX = 30, 4000
HISTORY_KEYS = {"on", "version", "was", "moved", "notes", "url", "after"}
DAY = re.compile(r"20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])")
ALSO = ("index.json", "index.sig")
SELF = ("https://github.com/aquilaelabs/aerieos-catalog", "https://github.com/aquilaelabs/builderbot-catalog")
# What of an entry a moved pin moves: where it is pinned, and the rev of
# the recipe whose pin moved. Never the rev of a coding agent's adapter
# (adapter_rev): how an agent is launched and hooked is written by a person
# and comes as a pull request a maintainer reads.
ENTRY_MOVES = ("commit", "sha256", "install_rev", "shipped_rev")
# What of one download is its pin, and not which download it is.
PINNED = ("url", "to", "sha256", "version")


def _is_sha(v, was=None):
    """A digest, or one for each platform the earlier one named."""
    if isinstance(v, str):
        return bool(SHA256.fullmatch(v)) and (was is None or isinstance(was, str))
    return (isinstance(v, dict) and bool(v) and all(isinstance(x, str) and SHA256.fullmatch(x) for x in v.values())
            and (was is None or (isinstance(was, dict) and set(was) == set(v))))


def _host(url):
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return ""
    return (u.hostname or "").lower() if u.scheme == "https" else ""


def _shape(url):
    """An address with what a version moves in it taken out: its host, and
    its path with each digest and each run of digits one mark. A release at
    v1.2 and the same at v1.10 are one shape, and another repository on the
    same host is another: github.com, a registry and a bucket's host each
    serve everybody, so the host alone says nothing of whose download it is."""
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return ""
    path = re.sub(r"(?<![0-9A-Za-z])(?=[0-9a-f]*[0-9])[0-9a-f]{7,64}(?![0-9A-Za-z])", "0", u.path)
    return (u.hostname or "").lower() + re.sub(r"[0-9]+", "0", path) + ("?" if u.query else "")


def _form(d):
    """Which download one is: everything of it but its pin."""
    return json.dumps({k: v for k, v in d.items() if k not in PINNED}, sort_keys=True)


def _fetch(old, new, path, why, moved, locked):
    """A list of downloads, before and after; `locked`, beside a lock, whose
    set of files a resolver writes whole."""
    hosts = {_host(d.get("url") or "") for d in old} - {""}
    dirs = {os.path.dirname(str(d.get("to") or "")) for d in old}
    # A lock's file is its address, its place and its digest, for a platform
    # or for all: how many there are is the resolver's. Any other download
    # is one the pack names, and stays one of the same.
    loose = lambda d: locked and set(d) - set(PINNED) <= {"platform"}
    fixed_old = collections.Counter(_form(d) for d in old if not loose(d))
    fixed_new = collections.Counter(_form(d) for d in new if not loose(d))
    if fixed_old != fixed_new:
        why.append(f"{path}: a download is no longer the download it was (more than its address's version, its place and its digest)")
    lock_old = {_form(d) for d in old if loose(d)}
    if any(_form(d) not in lock_old for d in new if loose(d)):
        why.append(f"{path}: a file with no way of its own to be found, where the pack had none like it")
    # A download the pack names stays at the place it was, at another
    # version: its address may move only in what a version moves.
    shapes = {(_form(d), _shape(str(d.get("url") or ""))) for d in old if not loose(d)}
    for d in new:
        if not loose(d) and (_form(d), _shape(str(d.get("url") or ""))) not in shapes:
            why.append(f"{path}: {str(d.get('url') or '')[:100]} is not where the pack downloaded this from, at another version")
    if sum(1 for d in old if "sha256" not in d) != sum(1 for d in new if "sha256" not in d):
        why.append(f"{path}: a download gained or lost its sha256")
    for d in new:
        to, url = str(d.get("to") or ""), str(d.get("url") or "")
        if _host(url) not in hosts:
            why.append(f"{path}: {url[:100]} is not https from a host the pack already downloaded from")
        if os.path.dirname(to) not in dirs or to.startswith("/") or ".." in to.split("/"):
            why.append(f"{path}: {to[:100]} is not in a folder the pack already wrote to")
        if "sha256" in d and not _is_sha(d["sha256"]):
            why.append(f"{path}: a download's sha256 is not one")
        if "version" in d and not (isinstance(d["version"], str) and VERSION.fullmatch(d["version"])):
            why.append(f"{path}: a download's version is not a version's name")
    key = lambda d: json.dumps(d, sort_keys=True)
    if sorted(map(key, old)) != sorted(map(key, new)):
        moved.append(path)


def _walk(a, b, path, why, moved):
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            why.append(f"{path or 'the manifest'} gained or lost {', '.join(sorted(set(a) ^ set(b)))[:120]}")
            return
        for k in sorted(a):
            x, y, p = a[k], b[k], f"{path}.{k}" if path else k
            if x == y:
                continue
            if k == "sha256":
                if not (_is_sha(x) and _is_sha(y, x)):
                    why.append(f"{p} is not a digest in the shape it had")
                moved.append(p)
            elif k == "version" and isinstance(x, str) and isinstance(y, str):
                if not VERSION.fullmatch(y):
                    why.append(f"{p} is not a version's name")
                elif NUMBERS.fullmatch(x) and NUMBERS.fullmatch(y) and tuple(map(int, y.split("."))) < tuple(map(int, x.split("."))):
                    why.append(f"{p} goes from {x} to {y}, which is older")
                moved.append(p)
            elif k == "rev" and all(isinstance(v, int) and not isinstance(v, bool) for v in (x, y)):
                if y != x + 1:
                    why.append(f"{p} goes from {x} to {y}, not up by one")
            elif k == "images" and all(isinstance(v, dict) and all(isinstance(i, str) for i in v.values()) for v in (x, y)):
                if set(x) != set(y):
                    why.append(f"{p} names other images than it did")
                    continue
                for name in sorted(x):
                    m, n = IMAGE.fullmatch(x[name]), IMAGE.fullmatch(y[name])
                    if not (m and n and m.group(1) == n.group(1)):
                        why.append(f"{p}.{name} is not the image it was at another digest")
                    elif x[name] != y[name]:
                        moved.append(f"{p}.{name}")
            elif k == "fetch" and all(isinstance(v, list) and all(isinstance(d, dict) for d in v) for v in (x, y)):
                _fetch(x, y, p, why, moved, "lock" in a)
            elif k == "files" and "lock" in a and all(isinstance(v, dict) and all(isinstance(t, str) for t in v.values()) for v in (x, y)):
                if set(x) != set(y):
                    why.append(f"{p} names other files than the lock's")
                moved.append(p)
            else:
                _walk(x, y, p, why, moved)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            _walk(x, y, f"{path}[{i}]", why, moved)
    elif a != b:
        why.append(f"{path} changed, which is no pin")


def _versions(d, out):
    if isinstance(d, dict):
        for k, v in d.items():
            if k == "version" and isinstance(v, str):
                out.add(v)
            else:
                _versions(v, out)
    elif isinstance(d, list):
        for v in d:
            _versions(v, out)
    return out


def manifest_moves(old, new):
    """(what moved in a pack's manifest, [why it is more than moved pins])."""
    if not isinstance(old, dict) or not isinstance(new, dict):
        return "", ["it is not a pack's manifest, before or after"]
    why, moved = [], []
    _walk(old, new, "", why, moved)
    if not moved and not why:
        why.append("no pin moved")
    was, now = _versions(old, set()), _versions(new, set())
    said = (f"{', '.join(sorted(was - now)) or 'as it was'} -> {', '.join(sorted(now - was))}" if now - was
            else f"{len(moved)} pin(s) moved at the version it had")
    return ("" if why else said), why


def history_moves(old, new, manifest):
    """[why a pack's history.json, `old` to `new`, is more than the entry
    a move adds]: one entry at its top in the shape the pin tool writes
    (never the mover's own words, which are a person's), its address the
    one `manifest` (the pack's own, as the change leaves it) gives for the
    version, and everything it had as it was."""
    had = old.get("history") if isinstance(old, dict) else [] if old is None else None
    now = new.get("history") if isinstance(new, dict) else None
    if not isinstance(had, list) or not isinstance(now, list) or set(new) != {"history"}:
        return ["it is not a history, before or after"]
    if not now or len(now) > HISTORY_MOST:
        return [f"it holds no entry, or more than {HISTORY_MOST}"]
    e, rest = now[0], now[1:]
    if rest != had[:len(rest)] or not (len(rest) == len(had) or len(now) == HISTORY_MOST):
        return ["an entry it had is rewritten or gone: a move adds one entry at the top, and the rest is as it was"]
    if not isinstance(e, dict) or set(e) - HISTORY_KEYS:
        return ["its new entry says more than a move writes: " + ", ".join(sorted(set(e) - HISTORY_KEYS)) if isinstance(e, dict) else "its new entry is no entry"]
    why = []
    if not (isinstance(e.get("on"), str) and DAY.fullmatch(e["on"])):
        why.append("its new entry names no day")
    for k in ("version", "was"):
        if k in e and not (isinstance(e[k], str) and VERSION.fullmatch(e[k])):
            why.append(f"its new entry's {k} is no version")
    moved = e.get("moved", [])
    if not (isinstance(moved, list) and len(moved) <= 40 and all(
            isinstance(m, dict) and set(m) <= {"what", "from", "to"} and all(isinstance(v, str) and len(v) <= 120 and v.isprintable() for v in m.values())
            for m in moved)):
        why.append("its new entry's moved is not a list of what moved, from and to")
    if "notes" in e and not (isinstance(e["notes"], str) and len(e["notes"]) <= NOTES_MAX
                              and all(c == "\n" or c == "\t" or c.isprintable() for c in e["notes"])):
        why.append(f"its new entry's notes are not plain text of up to {NOTES_MAX} characters")
    if "after" in e and not (isinstance(e["after"], str) and COMMIT.fullmatch(e["after"])):
        why.append("its new entry's after is no commit")
    if "url" in e:
        notes = manifest.get("notes") if isinstance(manifest, dict) else None
        want = str(notes.get("url") or "").replace("{version}", str(e.get("version") or "")) if isinstance(notes, dict) else ""
        if not want or e["url"] != want or not want.startswith("https://"):
            why.append("its new entry's url is not the address the pack's own manifest gives for that version's notes")
    if "notes" in e and "url" not in e:
        why.append("its new entry carries notes with no address they came from")
    return why


def compose_moves(old, new):
    """(what moved in a Docker app's compose file, [why it is more than an image's digest])."""
    if not isinstance(old, str) or not isinstance(new, str):
        return "", ["it is not a compose file, before or after"]
    a, b = old.split("\n"), new.split("\n")
    if len(a) != len(b):
        return "", ["it gained or lost a line"]
    why, moved = [], []
    for i, (x, y) in enumerate(zip(a, b)):
        if x == y:
            continue
        m, n = IMAGE_LINE.fullmatch(x), IMAGE_LINE.fullmatch(y)
        if not (m and n and m.group(1) == n.group(1) and m.group(2) == n.group(2)):
            why.append(f"line {i + 1} changed, and it is not an image at another digest under the name and tag it had")
        else:
            moved.append(n.group(2))
    if not moved and not why:
        why.append("no pin moved")
    return ("" if why else f"{', '.join(sorted(set(moved)))} at another digest"), why


def followed(entry):
    """Whether an entry is a third party's pack in a repository of its own."""
    return (isinstance(entry, dict) and entry.get("tier") not in ("official", "aerie")
            and isinstance(entry.get("url"), str) and entry["url"].rstrip("/") not in SELF)


def index_moves(old, new, paths):
    """[why the index changed by more than the entries of `paths` pinning a
    new commit]: `old` and `new` are the index before and after, `paths`
    the pack folders that moved."""
    if not isinstance(old, dict) or not isinstance(new, dict):
        return ["index.json is not an index, before or after"]
    why = []
    if {k: v for k, v in old.items() if k not in ("generated", "packs")} != {k: v for k, v in new.items() if k not in ("generated", "packs")}:
        why.append("the index changed outside its packs and its date")
    pa, pb = old.get("packs"), new.get("packs")
    if not isinstance(pa, list) or not isinstance(pb, list) or len(pa) != len(pb):
        return [*why, "the index gained or lost an entry"]
    seen = set()
    for x, y in zip(pa, pb):
        if not isinstance(x, dict) or not isinstance(y, dict):
            why.append("an entry of the index is not an entry")
            continue
        name = str(y.get("name") or "")[:60]
        if x == y:
            continue
        if followed(x) and followed(y):
            # A third party's pack in a repository of its own: its pin, and
            # nothing else of its entry. Whether a maintainer marked it and
            # whether its repository's change is moved pins alone is asked
            # of that repository beside this (tools/follow.py held).
            if {k: v for k, v in x.items() if k not in ("commit", "sha256", "proof", "proven")} != {k: v for k, v in y.items() if k not in ("commit", "sha256", "proof", "proven")}:
                why.append(f"the entry {name} changed more than its commit and its sha256")
            elif not prove.carried_right(x, y):
                why.append(f"the entry {name} does not say of its proof what a moved pin does (a coding agent's carries none and its proven pin stays; any other's goes with it)")
            elif not (isinstance(y.get("commit"), str) and COMMIT.fullmatch(y["commit"]) and y["commit"] != x.get("commit")
                      and isinstance(y.get("sha256"), str) and SHA256.fullmatch(y["sha256"])):
                why.append(f"the entry {name} does not pin a new commit with its archive's sha256")
            continue
        if y.get("path") not in paths or x.get("path") != y.get("path"):
            why.append(f"the entry {name} changed, and its pack did not move")
            continue
        # ...and its proof, which the catalog's check holds to the walk it names (prove.held).
        if {k: v for k, v in x.items() if k not in (*ENTRY_MOVES, "proof", "proven")} != {k: v for k, v in y.items() if k not in (*ENTRY_MOVES, "proof", "proven")}:
            why.append(f"the entry {name} changed more than its commit, its sha256 and its rev")
        elif not prove.carried_right(x, y):
            why.append(f"the entry {name} does not say of its proof what a moved pin does (a coding agent's carries none and its proven pin stays; any other's goes with it)")
        if not (isinstance(y.get("commit"), str) and COMMIT.fullmatch(y["commit"]) and y["commit"] != x.get("commit")):
            why.append(f"the entry {name} does not pin a new commit")
        if not (isinstance(y.get("sha256"), str) and SHA256.fullmatch(y["sha256"])):
            why.append(f"the entry {name} carries no sha256 of its archive")
        seen.add(y.get("path"))
    for p in sorted(set(paths) - seen):
        why.append(f"{p} moved and the index's entry for it did not")
    return why


def _git(*args):
    return subprocess.run(["git", "-C", ROOT, "-c", "core.fsmonitor=false", *args], capture_output=True, text=True, check=False)


def _at(ref, path, text=False):
    """A file at a commit: its JSON, or its text; None where it is not there."""
    r = _git("show", f"{ref}:{path}")
    if r.returncode != 0:
        return None
    if text:
        return r.stdout
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None


def only(ref):
    """(lines for what moved, [why the change from `ref` to HEAD is more
    than pins moved])."""
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", ref or "") or ref.startswith("-"):
        return [], ["that is not a commit's name"]
    if _git("merge-base", "--is-ancestor", ref, "HEAD").returncode != 0:
        return [], [f"HEAD is not on top of {ref}"]
    r = _git("diff", "--name-only", "--no-renames", "-z", ref, "HEAD")
    if r.returncode != 0:
        return [], ["the change could not be read"]
    names = [n for n in r.stdout.split("\0") if n]
    packs = [n for n in names if MANIFEST.fullmatch(n) or COMPOSE.fullmatch(n)]
    histories = [n for n in names if HISTORY.fullmatch(n)]
    why = [f"{n[:120]} changed, which is not a pack's manifest, an app's compose file, a history beside one that moved, the index or its signature"
           for n in names if n not in ALSO and n not in packs and n not in histories]
    # A history moves with its pack's pins and never by itself.
    for n in histories:
        folder = os.path.dirname(n)
        beside = next((p for p in packs if os.path.dirname(p) == folder), "")
        if not beside:
            why.append(f"{n}: its pack's pins did not move")
            continue
        manifest = _at("HEAD", f"{folder}/{'bbapp.json' if COMPOSE.fullmatch(beside) else 'bbtool.json'}")
        why += [f"{n}: {m}" for m in history_moves(_at(ref, n), _at("HEAD", n), manifest)]
    was, now = _at(ref, "index.json"), _at("HEAD", "index.json")
    theirs = [str(y.get("name")) for x, y in zip((was or {}).get("packs") or [], (now or {}).get("packs") or [])
              if x != y and followed(x) and followed(y)] if isinstance(was, dict) and isinstance(now, dict) else []
    if not packs and not theirs:
        why.append("no pack changed")
    if "index.json" not in names:
        why.append("the index did not change, so it pins nothing new")
    said = []
    for n in packs:
        text = bool(COMPOSE.fullmatch(n))
        moved, more = (compose_moves if text else manifest_moves)(_at(ref, n, text), _at("HEAD", n, text))
        why += [f"{n}: {m}" for m in more]
        if moved:
            said.append(f"{'/'.join(n.split('/')[1:3])}: {moved}")
    why += index_moves(was, now, {os.path.dirname(n) for n in packs})
    said += [f"{name}: its own repository's newer commit" for name in theirs]
    return said, why


def _tree(path, text=False):
    """A file as the tree holds it: its JSON, or its text; None where it is not there."""
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return f.read() if text else json.load(f)
    except (OSError, ValueError):
        return None


def histories():
    """Each history.json the tree changed from HEAD whose pack file beside
    it did not, put back (a new one taken away): the paths."""
    changed = [ln[3:] for ln in _git("status", "--porcelain", "--untracked-files=all", "--", "packs").stdout.splitlines()]
    moved = {os.path.dirname(n) for n in changed if MANIFEST.fullmatch(n) or COMPOSE.fullmatch(n)}
    back = [n for n in changed if HISTORY.fullmatch(n) and os.path.dirname(n) not in moved]
    for n in back:
        if _git("checkout", "--", n).returncode != 0:
            os.remove(os.path.join(ROOT, n))
    return back


def one(path):
    """(what moved, [why it is more]) for one pack file, the tree's against HEAD's."""
    if HISTORY.fullmatch(path or ""):
        folder = os.path.dirname(path)
        manifest = _tree(f"{folder}/bbtool.json") if _tree(f"{folder}/bbtool.json") is not None else _tree(f"{folder}/bbapp.json")
        why = history_moves(_at("HEAD", path), _tree(path), manifest)
        return ("" if why else "one entry more of its history"), why
    text = bool(COMPOSE.fullmatch(path or ""))
    if not (text or MANIFEST.fullmatch(path or "")):
        return "", ["it is not a pack's manifest or an app's compose file"]
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            now = f.read() if text else json.load(f)
    except (OSError, ValueError):
        now = None
    return (compose_moves if text else manifest_moves)(_at("HEAD", path, text), now)


def main(argv):
    if len(argv) == 2 and argv[0] == "one":
        said, why = one(argv[1])
        for w in why:
            print(w, file=sys.stderr)
        if not why:
            print(said)
        return 1 if why else 0
    if argv == ["histories"]:
        for n in histories():
            print(f"{n}: put back with its pack's move")
        return 0
    if len(argv) != 3 or argv[0] != "only" or argv[1] != "--from":
        print(__doc__)
        return 64
    said, why = only(argv[2])
    for line in said:
        print(line)
    if why:
        print("this is more than pins moved, so it is a person's to read and sign:", file=sys.stderr)
        for w in why:
            print(f"  {w}", file=sys.stderr)
        return 1
    print(f"{len(said)} pack(s) moved their pins, and nothing else")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
