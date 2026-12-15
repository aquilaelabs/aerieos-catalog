#!/usr/bin/env python3
"""The downloads a change moved, installed and scanned beside the ones
pinned now: what the moved pins workflow asks of a coding agent's or a
toolchain's newer pin before it signs it with nobody's approval, as it asks
image-scan.py of an image's newer digest.

    tools/download-scan.py moved              a line for each pack of Aerie's own whose manifest the
                                              tree moved in more than an image's digest: FOLDER
    tools/download-scan.py scan FOLDER --aerieos CHECKOUT --work DIR [--trivy IMAGE]
                                              exit 0, with the counts, when the moved pin scans no
                                              worse than the pin main serves; exit 1 with one
                                              sentence saying why the move is a person's

What is scanned is what an install leaves. The pin main serves (the entry
HEAD's index.json has for FOLDER) and the moved pin (the tree's FOLDER, on
a scratch commit no branch holds) are each installed into a scratch store
by an AerieOS release's own installer (offline-install.py --entry --store:
every download held to its checksum or its publisher's signature, the steps
behind the network cut and with no way to root). Each store is then read by
the scanner the image scan uses, named by its digest (scan-image.txt), as a
directory of files: `rootfs`, the findings rated critical or high that a
fix exists for, as JSON. The two reports are compared by image-scan.py's
own `worse`, so a download is judged in the words an image is.

Never a pass by default. Each of these leaves the move for a person, with
the sentence that says which it was:

  - the newer pin scans worse than the one main serves;
  - either pin could not be installed here, or is not for the job's machine
    (a pack for another system installs nothing to scan);
  - either store could not be scanned, or the scanner did not end in time;
  - the pack is larger than this job takes on: a download its manifest
    declares at more than DECLARED_MOST bytes is not installed at all, a
    store that comes to more than STORE_MOST is not scanned, an install is
    given INSTALL_SECONDS and a scan SCAN_SECONDS, and all the scans of one
    run share BUDGET_SECONDS (kept in DIR/spent), after which each pack
    left is held with those words.

What the scan does not see: the system packages a pack names (installed on
the machine itself, the distribution's own), and anything a maker's bad
release does that no advisory names yet, which the waiting period is for.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(HERE)
SELF = ("https://github.com/aquilaelabs/aerieos-catalog", "https://github.com/aquilaelabs/builderbot-catalog")
FOLDER = re.compile(r"packs/(official|agents|aerie)/[a-z0-9][a-z0-9-]{0,40}")
# The bounds, in one place. A pack over one is held, never passed over.
DECLARED_MOST = 2 * 10**9
STORE_MOST = 4 * 10**9
INSTALL_SECONDS = 1200
SCAN_SECONDS = 900
BUDGET_SECONDS = 7200
# The scanner's words for a directory of files: the image scan's, with the
# target read as a root filesystem and the findings alone asked for.
TRIVY = ("rootfs", "--quiet", "--scanners", "vuln", "--severity", "CRITICAL,HIGH", "--ignore-unfixed", "--format", "json")

_spec = importlib.util.spec_from_file_location("image_scan", os.path.join(HERE, "image-scan.py"))
assert _spec and _spec.loader
images = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(images)
mp = images.mp


def _git(*args, env=None, binary=False):
    return subprocess.run(["git", "-C", ROOT, "-c", "core.fsmonitor=false", *args], capture_output=True, text=not binary, check=False,
                          env={**os.environ, **(env or {})})


def _json_at(ref, path):
    r = _git("show", f"{ref}:{path}")
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        return None


def _no_images(doc):
    """A manifest with every image it names left out: what is left is what
    an install downloads and runs."""
    if isinstance(doc, dict):
        return {k: _no_images(v) for k, v in doc.items() if not (k == "images" and isinstance(v, dict))}
    if isinstance(doc, list):
        return [_no_images(v) for v in doc]
    return doc


def more_than_images(old, new):
    """Whether a manifest moved in more than an image's digest."""
    return _no_images(old) != _no_images(new)


def moved():
    """The folders of Aerie's own packs whose manifest the tree moved from
    HEAD in more than an image's digest. A service or an app is its images,
    which image-scan.py answers for."""
    out = []
    for ln in _git("status", "--porcelain", "--", "packs").stdout.splitlines():
        n = ln[3:]
        folder = os.path.dirname(n)
        if not (mp.MANIFEST.fullmatch(n) and FOLDER.fullmatch(folder)):
            continue
        try:
            with open(os.path.join(ROOT, n), encoding="utf-8") as f:
                now = json.load(f)
        except (OSError, ValueError):
            continue
        if more_than_images(_json_at("HEAD", n), now):
            out.append(folder)
    return sorted(out)


def declared_bytes(doc):
    """The largest size a manifest declares for what it downloads
    (`download.bytes`), 0 where it declares none."""
    most = 0
    if isinstance(doc, dict):
        d = doc.get("download")
        if isinstance(d, dict) and isinstance(d.get("bytes"), int) and not isinstance(d.get("bytes"), bool):
            most = d["bytes"]
        most = max([most, *(declared_bytes(v) for v in doc.values())])
    elif isinstance(doc, list):
        most = max([0, *(declared_bytes(v) for v in doc)])
    return most


def gb(n):
    return f"{n / 10**9:.1f} GB"


def served(folder):
    """The entry HEAD's index has for a pack kept in `folder`, or None."""
    d = _json_at("HEAD", "index.json")
    for p in (d or {}).get("packs") or []:
        if isinstance(p, dict) and str(p.get("url") or "").rstrip("/") in SELF and str(p.get("path") or "").strip("/") == folder:
            return p
    return None


def scratch_commit(folder, work):
    """(commit, sha256 of its archive of `folder`, the ref that holds it):
    the tree's `folder` on a commit of its own on top of HEAD, made with an
    index of this run's and held by a ref under refs/scan, so that neither
    the branch nor the tree's own index is touched. The installer fetches a
    pack at a commit, and the moved pin has none until this job's later
    step commits what passed."""
    env = {"GIT_INDEX_FILE": os.path.join(work, "index")}
    who = ["-c", "user.name=AerieOS catalog", "-c", "user.email=catalog@localhost", "-c", "commit.gpgsign=false"]
    for args in (["read-tree", "HEAD"], ["add", "--", folder]):
        r = _git(*args, env=env)
        if r.returncode != 0:
            raise OSError(f"git {args[0]}: {(r.stderr or r.stdout).strip()[-200:]}")
    tree = _git("write-tree", env=env).stdout.strip()
    r = _git(*who, "commit-tree", tree, "-p", "HEAD", "-m", f"{folder} as the tree holds it, for the scan of its moved pin")
    commit = r.stdout.strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise OSError(f"git commit-tree: {(r.stderr or r.stdout).strip()[-200:]}")
    ref = "refs/scan/" + folder.rsplit("/", 1)[1]
    if _git("update-ref", ref, commit).returncode != 0:
        raise OSError("git update-ref refused the scratch commit's ref")
    arc = _git("archive", "--format=tar", commit, folder, binary=True)
    if arc.returncode != 0:
        raise OSError("git archive of the scratch commit failed")
    return commit, hashlib.sha256(arc.stdout).hexdigest(), ref


def install(entry, store, checkout, seconds):
    """One entry installed into `store` by the release's own installer, in
    a process of its own whose lines go to this one's stderr: "" when it
    went through, "late" when it did not end in time, else "failed"."""
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "offline-install.py"), "--aerieos", checkout, "--entry", "-", "--cut", "required", "--store", store],
                            stdin=subprocess.PIPE, stdout=sys.stderr, stderr=sys.stderr, text=True, start_new_session=True,
                            env={**os.environ, "CATALOG_ROOT": ROOT})
    try:
        proc.communicate(json.dumps(entry), timeout=seconds)
    except subprocess.TimeoutExpired:
        return "late"
    finally:
        # Whatever the install left running in its own session ends with it.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (OSError, ProcessLookupError):
            pass
        proc.wait()
    return "" if proc.returncode == 0 else "failed"


def trivy(store, report, image, cache, seconds):
    """The scanner's report of the directory `store`, written to `report`:
    whether it ran to its end. The scanner is the image `image`, named by
    its digest, handed the store to read and nothing to write but its own
    cache."""
    os.makedirs(cache, exist_ok=True)
    words = ["docker", "run", "--rm", "-v", f"{cache}:/root/.cache", "-v", f"{store}:/scan:ro", image, *TRIVY, "/scan"]
    try:
        with open(report, "wb") as out:
            return subprocess.run(words, stdout=out, stderr=sys.stderr, timeout=seconds, check=False).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def size_of(d):
    """The bytes of the files under `d`, links not followed."""
    total = 0
    for base, _dirs, files in os.walk(d):
        for f in files:
            try:
                total += os.lstat(os.path.join(base, f)).st_size
            except OSError:
                pass
    return total


def _spent(work, more=None):
    """The seconds this run's scans have taken so far, kept in work/spent;
    with `more`, that many added."""
    path = os.path.join(work, "spent")
    try:
        with open(path, encoding="utf-8") as f:
            was = float(f.read().strip() or 0)
    except (OSError, ValueError):
        was = 0.0
    if more is not None:
        was += max(0.0, more)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"{was:.0f}\n")
    return was


def scan(folder, checkout, work, image, install=install, trivy=trivy, clock=time.monotonic, commit=scratch_commit):
    """(whether the move is held for a person, the sentence): the pin main
    serves and the moved pin of the pack in `folder`, each installed and
    scanned, and the two reports compared."""
    os.makedirs(work, exist_ok=True)
    if not FOLDER.fullmatch(folder or ""):
        return True, "it is not a pack this job installs and scans"
    spent = _spent(work)
    if spent >= BUDGET_SECONDS:
        return True, f"the time this job gives its scans of downloads ({BUDGET_SECONDS} s a run) was spent before its turn, so it was not scanned"
    try:
        with open(os.path.join(ROOT, folder, "bbtool.json"), encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError):
        return True, "its manifest could not be read, so it was not scanned"
    declared = declared_bytes(manifest)
    if declared > DECLARED_MOST:
        return True, (f"its download is declared at {gb(declared)}, over the {gb(DECLARED_MOST)} this job installs twice and scans: "
                      "it was not scanned, and a person scans it")
    old = served(folder)
    if old is None:
        return True, "the index main serves has no entry for it, so there is no pin to scan it beside"
    started, ref = clock(), ""
    stores = {w: os.path.join(work, w) for w in ("old", "new")}
    try:
        at, sha, ref = commit(folder, work)
        new = {**copy.deepcopy(old), "commit": at, "sha256": sha}
        # The moved pin alone: never an older pin of the entry in its place.
        new.pop("older", None)
        named = {"old": "the pin main serves", "new": "its moved pin"}
        for which, entry in (("old", old), ("new", new)):
            shutil.rmtree(stores[which], ignore_errors=True)
            said = install(entry, stores[which], checkout, INSTALL_SECONDS)
            if said == "late":
                return True, f"{named[which]} did not install within {INSTALL_SECONDS} s, so it was not scanned"
            if said:
                return True, f"{named[which]} could not be installed by the release's own installer, so it was not scanned"
            if not os.path.isdir(stores[which]):
                return True, f"{named[which]} installs nothing on this job's machine (it is for another system or release line), so it was not scanned"
            size = size_of(stores[which])
            if size > STORE_MOST:
                return True, f"{named[which]} installs {gb(size)}, over the {gb(STORE_MOST)} this job scans: it was not scanned, and a person scans it"
        for which in ("old", "new"):
            if not trivy(stores[which], os.path.join(work, f"{which}.json"), image, os.path.join(work, "trivy"), SCAN_SECONDS):
                return True, f"what {named[which]} installs could not be scanned"
        try:
            bad, said = images.worse(images._report(os.path.join(work, "old.json")), images._report(os.path.join(work, "new.json")))
        except (OSError, ValueError):
            return True, "a report of the scanner's could not be read, so the move is not judged better"
        if bad:
            return True, f"what its moved pin installs scans worse than what the pin main serves does: {said}"
        return False, f"what its moved pin installs scans no worse than what the pin main serves does: {said}"
    except OSError as e:
        return True, f"its scan could not be run ({str(e)[:120]})"
    finally:
        if ref:
            _git("update-ref", "-d", ref)
        for d in stores.values():
            shutil.rmtree(d, ignore_errors=True)
        _spent(work, clock() - started)


def main(argv):
    if argv == ["moved"]:
        for folder in moved():
            print(folder)
        return 0
    if argv[:1] == ["scan"]:
        ap = argparse.ArgumentParser(prog="download-scan.py scan")
        ap.add_argument("folder")
        ap.add_argument("--aerieos", required=True, metavar="CHECKOUT")
        ap.add_argument("--work", required=True, metavar="DIR")
        ap.add_argument("--trivy", metavar="IMAGE", default="")
        a = ap.parse_args(argv[1:])
        image = a.trivy
        if not image:
            with open(os.path.join(HERE, "scan-image.txt"), encoding="utf-8") as f:
                image = f.read().strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/:-]{0,200}@sha256:[0-9a-f]{64}", image):
            print("the scanner is not named by its digest, so nothing was scanned")
            return 1
        held, said = scan(a.folder, a.aerieos, os.path.abspath(a.work), image)
        print(said)
        return 1 if held else 0
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
