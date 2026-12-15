#!/usr/bin/env python3
"""Stamp an entry's pin as proven from a walk's result.

    tools/prove.py NAME RESULT.json [--aerieos DIR] [--check]

RESULT.json is what a walk wrote on a running AerieOS (AerieOS's
tools/proof/agent-walk.sh for a coding agent): what ran, each observation,
its verdict, the build it ran on and the pack it walked. A result stamps a
pin only when it says every step passed and the pack it walked is the pin's
own: the same commit of the same repository, or, for a pack the AerieOS
release carries itself, a folder whose digest is the pin's folder's (its
history aside, which a release's copy does not carry). A walk
of one manifest never stamps another.

Stamped, the result is kept as proofs/NAME/COMMIT.json (its verdicts and
the pack it walked: what the walk saw on the way stays with the walker), the entry's pin
gains `proof` (the walk and its revision, the AerieOS build, the day, and
the kept result's sha256, so the index's signature covers it), the entry
keeps that pin under `proven` (the one an install without the dev switch
stays on when the pin moves on), and the index says `proofs`: an AerieOS
that reads proofs passes over a pin without one.

--check stamps nothing and says what it would; the index is signed by the
sign workflow afterwards, as after any change to it.
"""
import argparse
import datetime
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tarfile

# The catalog this reads: the one this file is in, or CATALOG_ROOT's, which
# is how main's copy of the check is run over the branch it signs. The pins'
# folders are read from that tree's history, and the results kept are its.
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.json")
PROOFS = os.path.join(ROOT, "proofs")
SELF = ("https://github.com/aquilaelabs/aerieos-catalog", "https://github.com/aquilaelabs/builderbot-catalog")
HISTORY = "history.json"
# What a pin is, as `older` keeps one: the words `proven` keeps too.
PIN_KEYS = ("format", "framework", "commit", "sha256", "platforms", "label", "held", "online", "proof")
# The walks a proof may name, and the least revision of each that records
# the pack it walked.
WALKS = {"agent-walk": 2, "pack-walk": 1, "app-walk": 1, "service-walk": 1}


def folder_digest(files):
    """The digest AerieOS keeps of a pack folder a release carries
    (toolpacks.keep_bundled): every file by its path under the folder, in
    path order, name and bytes."""
    seen = hashlib.sha256()
    for rel in sorted(files, key=pathlib.PurePosixPath):
        seen.update(rel.encode() + b"\0" + files[rel] + b"\0")
    return seen.hexdigest()


def pin_files(commit, path, root=ROOT):
    """{path under the folder: bytes} of a pack kept in this repository at
    a commit, or None where the commit holds no such folder."""
    r = subprocess.run(["git", "-C", root, "archive", "--format=tar", commit, path], capture_output=True, check=False)
    if r.returncode != 0:
        return None
    out = {}
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
        for m in tar.getmembers():
            if m.isfile():
                out[os.path.relpath(m.name, path)] = tar.extractfile(m).read()
    return out or None


def refused(entry, result, files=pin_files):
    """Why this result does not prove this entry's pin, or ""."""
    name = entry.get("name")
    if not isinstance(result, dict) or result.get("walk") not in WALKS:
        return f"the result names no walk this catalog keeps ({', '.join(sorted(WALKS))})"
    walk = result["walk"]
    if not isinstance(result.get("rev"), int) or result["rev"] < WALKS[walk]:
        return f"the result is {walk} revision {result.get('rev')}, from before a walk recorded the pack it walked: walk it again"
    # (a part of a larger kit is NAME:PART on a node and NAME-PART here, a folder's name)
    if str(result.get("agent") or "").replace(":", "-") != name:
        return f"the result is a walk of {result.get('agent')}, not of {name}"
    steps = result.get("steps")
    if result.get("ok") is not True or not isinstance(steps, list) or not steps or not all(isinstance(s, dict) and s.get("ok") is True for s in steps):
        missed = [str(s.get("name")) for s in steps or [] if isinstance(s, dict) and s.get("ok") is not True]
        return "the walk did not pass" + (f": {', '.join(missed)}" if missed else "")
    if not result.get("aerieos") or not result.get("at"):
        return "the result does not say the AerieOS build it ran on and when"
    pack = result.get("pack")
    if not isinstance(pack, dict) or not pack.get("installed"):
        return "the result does not say the pack it walked as installed on the node"
    if walk == "pack-walk":
        return _pack_refused(entry, pack, files)
    if pack.get("commit") and not pack.get("bundled"):
        # Installed from a repository at a commit: the pin's own, or nothing.
        if pack.get("url") not in ((entry.get("url"),) if entry.get("url") not in SELF else SELF) \
                or pack["commit"] != entry.get("commit") or (pack.get("path") or "") != (entry.get("path") or ""):
            return (f"the walk was of {pack.get('url')} at {str(pack['commit'])[:12]}, and the pin is "
                    f"{entry.get('url')} at {str(entry.get('commit'))[:12]}: install the pin on the node and walk that")
        return ""
    if not pack.get("bundled"):
        return "the result names neither the commit nor the folder digest of the pack it walked"
    # The copy the AerieOS release carries: held to the pin's folder by its digest.
    if entry.get("url") not in SELF or not entry.get("path"):
        return "the walk was of the copy an AerieOS release carries, and this entry's pack is not kept in this repository: its digest cannot be held to the pin"
    got = files(str(entry.get("commit")), entry["path"])
    if got is None:
        return f"the pin's folder {entry['path']} could not be read at {str(entry.get('commit'))[:12]}"
    # ...but for its history (history.json), which the catalog's folder
    # keeps and a release's copy does not carry: what an update changed,
    # read by a page and by nothing that runs.
    if folder_digest({k: v for k, v in got.items() if k != HISTORY}) != pack["bundled"]:
        return (f"the walk was of the copy of {name} its AerieOS carries, whose folder is not the pin's at {str(entry.get('commit'))[:12]} "
                "(the two differ): pin the manifest that was walked, or install the pin on the node and walk that")
    return ""


def kept_form(result):
    """A walk's result as a proof keeps it: the walk, the build, when, the
    pack walked and each step's verdict. What the walk saw on the way (a
    terminal's rows, a session's rows, the node's and the account's names)
    is the walker's own evidence and stays with them: a kept proof is
    public."""
    pack = result.get("pack") if isinstance(result.get("pack"), dict) else {}
    return {"walk": result.get("walk"), "rev": result.get("rev"), "agent": result.get("agent"), "at": result.get("at"),
            "aerieos": result.get("aerieos"), "ok": result.get("ok"),
            "steps": [{"name": s.get("name"), "ok": s.get("ok")} for s in result.get("steps") or [] if isinstance(s, dict)],
            "pack": {k: pack.get(k) for k in ("kind", "program", "installed", "url", "commit", "path", "bundled", "tree") if k in pack}}


def kept_text(result):
    """The bytes a proof is kept as, which the pin's proof names by sha256."""
    return (json.dumps(kept_form(result), indent=1) + "\n").encode()


def _strings(v):
    """Every string in a value, at any depth."""
    if isinstance(v, str):
        return {v}
    if isinstance(v, dict):
        v = list(v.values())
    return set().union(*(_strings(x) for x in v)) if isinstance(v, list) else set()


def _said(doc, key):
    """Every string a manifest says under `key`, at any depth: the one
    string, or one for each platform it names."""
    out = set()
    if isinstance(doc, dict):
        for k, v in doc.items():
            if k == key:
                out |= _strings(v)
            out |= _said(v, key)
    elif isinstance(doc, list):
        for v in doc:
            out |= _said(v, key)
    return out


def _pack_refused(entry, pack, files):
    """Why a walk of an installed toolchain or tool pack is not a walk of
    this pin, or "". The copy on the node names what it was installed from
    (its receipt): the pin's own commit for a pack fetched at one, or the
    sha256 the download was held to, which the pin's manifest must be the
    one to say. One its maker's own installer fetches (held installer), or
    one held by its publisher's signature, names neither, and is held to
    the version the manifest says."""
    name = entry.get("name")
    got = files(str(entry.get("commit")), str(entry.get("path") or "")) if entry.get("url") in SELF and entry.get("path") else None
    from_ = str(pack.get("commit") or "")
    if from_ == entry.get("commit"):
        return ""
    if got is None:
        return (f"the walk was of a copy installed from {from_[:12] or 'nothing it names'}, and the pin is {str(entry.get('commit'))[:12]}: "
                "install the pin on the node and walk that")
    doc = None
    for rel in ("bbtool.json", "bbapp.json"):
        if rel in got:
            try:
                doc = json.loads(got[rel])
            except ValueError:
                doc = None
            break
    if doc is None:
        return f"the pin's folder {entry['path']} holds no manifest that reads"
    versions = _said(doc, "version")
    if from_:
        digests = _said(doc, "sha256")
        # One whose digest is read from a file its publisher signs names
        # none itself: the version the manifest says is what was checked.
        if from_ in digests | _said(doc, "commit") or (not digests and str(pack.get("program") or "-") in versions):
            return ""
        return (f"the walk was of a copy of {name} installed from another download than this pin holds it to ({from_[:12]}): "
                "update it on the node to the pin and walk that")
    # One held by its publisher's signature names no digest either: the
    # version the pin's manifest says is what the signature was checked on.
    if pack.get("program") and (str(pack["program"]) in versions or (entry.get("held") == "installer" and not versions)):
        return ""
    return (f"the walk does not say what the copy of {name} was installed from, and its version ({pack.get('program') or 'none said'}) "
            "is not one this pin's manifest names: update it on the node to the pin and walk that")


def stamp(index, name, result, today=None, files=pin_files):
    """(index with the pin stamped, the proof, error): the entry's pin
    gains `proof`, the entry keeps the pin under `proven`, and the index
    says it carries proofs."""
    entry = next((p for p in index.get("packs") or [] if isinstance(p, dict) and p.get("name") == name), None)
    if entry is None:
        return None, None, f"the index lists no {name}"
    why = refused(entry, result, files)
    if why:
        return None, None, f"{name}: {why}"
    proof = {"walk": f"{result['walk']}/{result['rev']}", "aerieos": str(result["aerieos"]),
             "at": (today or datetime.date.today()).isoformat(), "result": hashlib.sha256(kept_text(result)).hexdigest()}
    entry["proof"] = proof
    entry["proven"] = {k: entry[k] for k in PIN_KEYS if k in entry}
    index["proofs"] = True
    return index, proof, ""


def _read_kept(name, commit):
    try:
        with open(kept_path(name, commit), "rb") as f:
            return f.read()
    except OSError:
        return None


def held(index, before=None, read=_read_kept, files=pin_files):
    """What is wrong with the proofs an index carries, a list: each proof
    is held to the result kept for its pin (proofs/NAME/COMMIT.json, by its
    sha256), the result to the pin it stamps, the proven pin to the proof
    that made it, and an entry that was proven at the index this one is
    compared with (`before`) still names a proven pin. A coding agent's
    pin that moved carries no proof until it is walked: there is no result
    under its commit, so a proof left on it is refused here. Any other
    entry's moved pin carries the proof of the commit that was walked
    (`of`), held to that commit's kept result (carry)."""
    bad = []
    was = {p.get("name"): p for p in (before or {}).get("packs") or [] if isinstance(p, dict)}
    any_proof = False
    for p in index.get("packs") or []:
        if not isinstance(p, dict):
            continue
        name = p.get("name")
        for what, pin in (("its pin", p), ("its proven pin", p.get("proven"))):
            if what == "its proven pin" and pin is None:
                continue
            if not isinstance(pin, dict):
                bad.append(f"{name}: proven is a pin, as older keeps one")
                continue
            proof = pin.get("proof")
            if proof is None and what == "its pin":
                continue
            any_proof = True
            if not (isinstance(proof, dict) and all(isinstance(proof.get(k), str) and proof[k] for k in ("walk", "aerieos", "at", "result"))):
                bad.append(f"{name}: {what} carries a proof that does not say its walk, the AerieOS build, the day and the result's sha256")
                continue
            # The commit that was walked: the pin's own, or for a pin that
            # moved since, the one its proof names (never a coding agent's).
            walked = str(proof.get("of") or pin.get("commit"))
            if proof.get("of") is not None and (is_agent(p) or not isinstance(proof["of"], str)):
                bad.append(f"{name}: {what} carries a proof of another commit, and a coding agent's pin is proven by a walk of itself")
                continue
            text = read(name, walked)
            if text is None:
                bad.append(f"{name}: {what} at {str(pin.get('commit'))[:12]} says it is proven, and proofs/{name}/{walked}.json is not kept: "
                           "a coding agent's pin that moved is unproven until it is walked (take its proof off, its proven pin stays)")
                continue
            if hashlib.sha256(text).hexdigest() != proof["result"]:
                bad.append(f"{name}: the result kept for {what} is not the one its proof names (sha256)")
                continue
            try:
                result = json.loads(text)
            except ValueError:
                result = None
            why = refused({**p, **{k: pin[k] for k in ("commit", "sha256") if k in pin}, "commit": walked}, result, files)
            if why:
                bad.append(f"{name}: the result kept for {what} does not prove it: {why}")
        proven = p.get("proven")
        if isinstance(p.get("proof"), dict) and not (isinstance(proven, dict) and proven.get("commit") == p.get("commit") and proven.get("proof") == p["proof"]):
            bad.append(f"{name}: a proven pin is kept under proven, with its proof: tools/prove.py writes both")
        if isinstance(proven, dict) and proven.get("commit") == p.get("commit") and "proof" not in p:
            bad.append(f"{name}: its pin is the one kept under proven, and says no proof itself")
        had = was.get(name)
        if isinstance(had, dict) and isinstance(had.get("proven"), dict) and not isinstance(proven, dict) and not p.get("withdrawn"):
            bad.append(f"{name}: it was proven at {str(had['proven'].get('commit'))[:12]} and names no proven pin now: "
                       "an install without the dev switch would lose it")
    if any_proof and index.get("proofs") is not True:
        bad.append("the index carries proofs and does not say so (proofs: true): an AerieOS that reads proofs would hold nothing to them")
    return bad


def is_agent(entry):
    """Whether an entry brings a coding agent, in either word an index says it."""
    return entry.get("agent") is True or entry.get("kind") == "agent"


def carry(entry, was):
    """An entry whose pin moved from the pin `was` had, with the proof that
    pin carried where it may go with it. A coding agent is walked at every
    pin, so its moved pin carries none and its proven pin stands. Anything
    else (a toolchain, a tool pack, a service, a Docker app) is walked
    when it is first added, and a later pin of it is held by what its move
    is held to (its publisher's checksum or signature, the waiting period,
    the image scan): its proof goes with it, naming the commit that was
    walked (`of`), and the moved pin is the proven one."""
    proof = was.get("proof") if isinstance(was, dict) else None
    entry.pop("proof", None)
    if not isinstance(proof, dict) or is_agent(entry) or entry.get("commit") == was.get("commit"):
        if isinstance(proof, dict) and entry.get("commit") == was.get("commit"):
            entry["proof"] = proof
        return entry
    entry["proof"] = {**proof, "of": proof.get("of") or was.get("commit")}
    entry["proven"] = {k: entry[k] for k in PIN_KEYS if k in entry}
    return entry


def carried_right(was, now):
    """Whether the moved entry `now` says of its proof and its proven pin
    exactly what carry gives the entry `was` at that pin: nothing a move
    may add or drop by itself."""
    want = carry({k: v for k, v in now.items() if k not in ("proof", "proven")} | ({"proven": was["proven"]} if "proven" in was else {}), was)
    # (a move that leaves the proof behind is always allowed: the pin is
    # then unproven until it is walked, and the proven pin stays)
    if "proof" not in now:
        return now.get("proven") == was.get("proven")
    if now.get("proof") != want.get("proof"):
        return False
    # (the proven pin is the moved one, however many of a pin's words its writer keeps there)
    proven = now.get("proven")
    return isinstance(proven, dict) and proven.get("commit") == now.get("commit") and proven.get("proof") == now["proof"]


def kept_path(name, commit):
    return os.path.join(PROOFS, name, f"{commit}.json")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name")
    ap.add_argument("result")
    ap.add_argument("--check", action="store_true", help="say what would be stamped and write nothing")
    a = ap.parse_args(argv)
    with open(a.result, "rb") as f:
        text = f.read()
    try:
        result = json.loads(text)
    except ValueError:
        print(f"prove: {a.result} is not JSON", file=sys.stderr)
        return 1
    with open(INDEX, encoding="utf-8") as f:
        index = json.load(f)
    new, proof, why = stamp(index, a.name, result)
    if why:
        print(f"prove: {why}", file=sys.stderr)
        return 1
    commit = next(p["commit"] for p in new["packs"] if p.get("name") == a.name)
    print(f"prove: {a.name} at {commit[:12]} is proven by {proof['walk']} on AerieOS {proof['aerieos']}" + (" (nothing written)" if a.check else ""))
    if a.check:
        return 0
    dest = kept_path(a.name, commit)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(kept_text(result))
    with open(INDEX, "w", encoding="utf-8") as f:
        f.write(json.dumps(new, indent=1) + "\n")
    print(f"prove: kept {os.path.relpath(dest, ROOT)}; run the sign workflow for this branch before it merges")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
