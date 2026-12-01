#!/usr/bin/env python3
"""Whether a change to the catalog is nothing but coding agents' pins moved.

    tools/agent-pins.py only --from REF     the tree's HEAD against the commit REF: exit 0, a line
                                            for each pin that moved, when that is all the change is;
                                            exit 1 naming each thing that is more

A coding agent's program is pinned in its pack: each download its recipe
declares carries a version and the sha256 of that file. Its makers ship a
new one every few days, so the pins job's daily proposal for an agent is
always the same change: the version, its digests, the recipe's rev, and the
index's entry pinning the commit that holds them. That one shape is what
the agent pins workflow signs and lands with nobody's approval (the
environment sign-agents), and this is the gate in front of the key: read
by main's own copy, over the branch as data, before the signing job is
handed anything.

What passes, and nothing else:

  - the files changed are packs/agents/NAME/bbtool.json, index.json and
    index.sig;
  - in a pack, a declared download's `version` and `sha256` and the
    recipe's `rev`: every other word of the manifest is as it was (the
    addresses, the steps, the variables, what the agent may do). A version
    only ever goes up, a digest changes only with its version, every
    download of a recipe that says a version says the same one, and the rev
    goes up by one;
  - in the index, `generated`, and in the entry of each such pack its
    `commit`, `sha256` and the rev it says: every other entry is as it was,
    and none is added or taken out.

Whose a pin is, that each entry's archive is its sha256 and that every
AerieOS release listed takes the entry are the catalog's own check's
(tools/catalog-check.py), run beside this one.
"""
import copy
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# The catalog this reads: the one this file is in, or CATALOG_ROOT's, which
# is how main's copy reads a branch as data.
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(HERE)

PACK = re.compile(r"packs/agents/([a-z0-9][a-z0-9-]{0,40})/bbtool\.json")
VERSION = re.compile(r"[0-9]{1,6}(\.[0-9]{1,6}){1,3}")
SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
ALSO = ("index.json", "index.sig")
ENTRY_MOVES = ("commit", "sha256", "install_rev", "shipped_rev")


def vkey(v):
    return tuple(int(x) for x in v.split("."))


def _recipe(manifest):
    agent = manifest.get("agent") if isinstance(manifest, dict) else None
    install = agent.get("install") if isinstance(agent, dict) else None
    return install if isinstance(install, dict) else None


def pack_moves(old, new):
    """(what moved in a pack's manifest, [why it is more than a moved pin]):
    `old` and `new` are the manifest before and after. What moved is
    "OLD -> NEW", the one version its downloads say."""
    a, b = _recipe(old), _recipe(new)
    if a is None or b is None:
        return "", ["it is not a coding agent's pack with an install recipe, before or after"]
    fa, fb = a.get("fetch"), b.get("fetch")
    if not isinstance(fa, list) or not isinstance(fb, list) or len(fa) != len(fb) or not all(isinstance(f, dict) for f in fa + fb):
        return "", ["its recipe's downloads are not the same list of downloads"]
    bare_a, bare_b = copy.deepcopy(old), copy.deepcopy(new)
    for bare in (bare_a, bare_b):
        r = _recipe(bare) or {}
        r.pop("rev", None)
        for f in r.get("fetch") or []:
            f.pop("version", None)
            f.pop("sha256", None)
    if bare_a != bare_b:
        return "", ["something other than a download's version and sha256 and the recipe's rev changed"]
    why, moved = [], False
    for i, (x, y) in enumerate(zip(fa, fb)):
        vx, vy, hx, hy = x.get("version"), y.get("version"), x.get("sha256"), y.get("sha256")
        where = f"download {i + 1} ({str(y.get('to') or '')[:60]})"
        if ("version" in x) != ("version" in y) or ("sha256" in x) != ("sha256" in y):
            why.append(f"{where} gained or lost its version or its sha256")
            continue
        if vx == vy:
            if hx != hy:
                why.append(f"{where} changed its sha256 at the same version, which a person reads")
            continue
        moved = True
        if not (isinstance(vx, str) and isinstance(vy, str) and VERSION.fullmatch(vx) and VERSION.fullmatch(vy)):
            why.append(f"{where} names a version that is not numbers and dots")
        elif vkey(vy) <= vkey(vx):
            why.append(f"{where} goes from {vx} to {vy}, which is not newer")
        # The same digest at a newer version is an installer its maker did
        # not change between two releases: the pin tool read it there.
        if not (isinstance(hy, str) and SHA256.fullmatch(hy)):
            why.append(f"{where} carries no sha256 for its new version")
    was, now = {f["version"] for f in fa if "version" in f}, {f["version"] for f in fb if "version" in f}
    if moved and len(now) != 1:
        why.append("its downloads do not all say the one new version")
    ra, rb = a.get("rev"), b.get("rev")
    if not moved:
        why.append("no download's version moved")
    elif not (isinstance(ra, int) and isinstance(rb, int) and not isinstance(ra, bool) and not isinstance(rb, bool) and rb == ra + 1):
        why.append(f"the recipe's rev goes from {ra!r} to {rb!r}, not up by one")
    said = f"{'/'.join(sorted(was, key=str)) or 'none'} -> {'/'.join(sorted(now, key=str)) or 'none'}"
    return ("" if why else said), why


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
        return why + ["the index gained or lost an entry"]
    seen = set()
    for x, y in zip(pa, pb):
        if not isinstance(x, dict) or not isinstance(y, dict):
            why.append("an entry of the index is not an entry")
            continue
        name = str(y.get("name") or "")[:60]
        if x == y:
            continue
        if y.get("path") not in paths or x.get("path") != y.get("path"):
            why.append(f"the entry {name} changed, and its pack did not move")
            continue
        if {k: v for k, v in x.items() if k not in ENTRY_MOVES} != {k: v for k, v in y.items() if k not in ENTRY_MOVES}:
            why.append(f"the entry {name} changed more than its commit, its sha256 and its rev")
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


def _at(ref, path):
    """A file's JSON at a commit, or None."""
    r = _git("show", f"{ref}:{path}")
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None


def only(ref):
    """(lines for what moved, [why the change from `ref` to HEAD is more
    than coding agents' pins moved])."""
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", ref or "") or ref.startswith("-"):
        return [], ["that is not a commit's name"]
    if _git("merge-base", "--is-ancestor", ref, "HEAD").returncode != 0:
        return [], [f"HEAD is not on top of {ref}"]
    r = _git("diff", "--name-only", "--no-renames", "-z", ref, "HEAD")
    if r.returncode != 0:
        return [], ["the change could not be read"]
    names = [n for n in r.stdout.split("\0") if n]
    packs = [n for n in names if PACK.fullmatch(n)]
    why = [f"{n[:120]} changed, which is not a coding agent's pack, the index or its signature" for n in names if n not in ALSO and n not in packs]
    if not packs:
        why.append("no coding agent's pack changed")
    if "index.json" not in names:
        why.append("the index did not change, so it pins nothing new")
    said = []
    for n in packs:
        moved, more = pack_moves(_at(ref, n), _at("HEAD", n))
        why += [f"{n}: {m}" for m in more]
        if moved:
            said.append(f"{n.split('/')[2]}: {moved}")
    why += index_moves(_at(ref, "index.json"), _at("HEAD", "index.json"), {os.path.dirname(n) for n in packs})
    return said, why


def main(argv):
    if len(argv) != 3 or argv[0] != "only" or argv[1] != "--from":
        print(__doc__)
        return 64
    said, why = only(argv[2])
    for line in said:
        print(line)
    if why:
        print("this is more than coding agents' pins moved, so it is a person's to read and sign:", file=sys.stderr)
        for w in why:
            print(f"  {w}", file=sys.stderr)
        return 1
    print(f"{len(said)} coding agent pin(s) moved, and nothing else")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
