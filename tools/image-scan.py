#!/usr/bin/env python3
"""The images a change moved, and whether a newer one is worse than the one
pinned now: what the moved pins workflow asks before it signs an image's
new digest with nobody's approval.

    tools/image-scan.py moved [--from REF]   a line for each image whose digest moved, in the tree
                                             against HEAD or in HEAD against REF: FOLDER OLD NEW
    tools/image-scan.py worse OLD NEW        two of the scanner's reports (Trivy, JSON): exit 1,
                                             with the counts, when NEW has more serious findings
                                             that a fix exists for than OLD
    tools/image-scan.py attested [--from REF]  a line for each moved image whose maker signs its
                                             builds (makers.json, main's own): FOLDER NEW OWNER

A scanner finds what is known: a library with a published flaw, at a
version a fix exists for. It does not find a maker's own bad release, which
the waiting period and the maker's attestation are for. So the question it
answers here is narrow and worth asking every time: does this move make
things worse than staying. Counted are the findings rated critical or high
that have a fixed version, each once; a move that adds to the critical
ones, or to the two together, is left for a person.

makers.json names, for an image's repository, the GitHub owner whose
workflows build it and attest to the build: {"images": {"ghcr.io/owner/name":
{"attested_by": "owner"}}}. An image named there is moved by itself only
when its new digest carries that attestation; one not named is not asked.
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(HERE)
SERIOUS = ("CRITICAL", "HIGH")

_spec = importlib.util.spec_from_file_location("moved_pins", os.path.join(HERE, "moved-pins.py"))
assert _spec and _spec.loader
mp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mp)


def _images(doc, text):
    """{where: image reference} of a manifest or a compose file."""
    out = {}
    if text:
        for i, ln in enumerate((doc or "").split("\n")):
            m = mp.IMAGE_LINE.fullmatch(ln)
            if m:
                out[f"line {i + 1}"] = f"{m.group(2)}@sha256:{m.group(3)}"
        return out

    def walk(d, path):
        if isinstance(d, dict):
            for k, v in d.items():
                if k == "images" and isinstance(v, dict):
                    for name, ref in v.items():
                        if isinstance(ref, str) and mp.IMAGE.fullmatch(ref):
                            out[f"{path}.images.{name}"] = ref
                else:
                    walk(v, f"{path}.{k}")
        elif isinstance(d, list):
            for i, v in enumerate(d):
                walk(v, f"{path}[{i}]")
    walk(doc, "")
    return out


def pairs(old, new, text):
    """[(old reference, new reference)] for each image that moved its digest."""
    a, b = _images(old, text), _images(new, text)
    return sorted({(a[k], b[k]) for k in a.keys() & b.keys() if a[k] != b[k]})


def moved(ref=None):
    """[(pack folder, old reference, new reference)]: the tree against HEAD,
    or HEAD against `ref`."""
    mp.ROOT = ROOT
    if ref:
        names = [n for n in mp._git("diff", "--name-only", "--no-renames", "-z", ref, "HEAD").stdout.split("\0") if n]
    else:
        names = [ln[3:] for ln in mp._git("status", "--porcelain", "--", "packs").stdout.splitlines()]
    out = []
    for n in sorted(names):
        text = bool(mp.COMPOSE.fullmatch(n))
        if not (text or mp.MANIFEST.fullmatch(n)):
            continue
        was = mp._at(ref or "HEAD", n, text)
        if ref:
            now = mp._at("HEAD", n, text)
        else:
            try:
                with open(os.path.join(ROOT, n), encoding="utf-8") as f:
                    now = f.read() if text else json.load(f)
            except (OSError, ValueError):
                continue
        out += [(os.path.dirname(n), a, b) for a, b in pairs(was, now, text)]
    return out


def serious(report):
    """{severity: how many} of a Trivy report's critical and high findings a
    fix exists for, each finding in each package once."""
    seen = set()
    for res in (report.get("Results") or []) if isinstance(report, dict) else []:
        for v in (res.get("Vulnerabilities") or []) if isinstance(res, dict) else []:
            if isinstance(v, dict) and v.get("Severity") in SERIOUS and v.get("FixedVersion"):
                seen.add((v["Severity"], str(v.get("VulnerabilityID")), str(v.get("PkgName"))))
    return {s: sum(1 for x in seen if x[0] == s) for s in SERIOUS}


def worse(old, new):
    """(whether the newer report is worse, the words for it)."""
    a, b = serious(old), serious(new)
    said = f"critical {a['CRITICAL']} -> {b['CRITICAL']}, high {a['HIGH']} -> {b['HIGH']} (findings a fix exists for)"
    return b["CRITICAL"] > a["CRITICAL"] or sum(b.values()) > sum(a.values()), said


def makers():
    try:
        with open(os.path.join(os.path.dirname(HERE), "makers.json"), encoding="utf-8") as f:
            d = json.load(f).get("images")
    except (OSError, ValueError, AttributeError):
        return {}
    return {k.lower(): v["attested_by"] for k, v in (d or {}).items()
            if isinstance(v, dict) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", str(v.get("attested_by") or ""))}


def repository(ref):
    """An image reference's repository, its tag and digest left off."""
    name = ref.split("@", 1)[0]
    head, _, tail = name.rpartition("/")
    return (f"{head}/" if head else "") + tail.split(":", 1)[0]


def _report(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    ref = argv[2] if len(argv) == 3 and argv[1] == "--from" else None
    if argv[:1] == ["moved"] and len(argv) in (1, 3) and (ref or len(argv) == 1):
        for row in moved(ref):
            print(*row)
        return 0
    if argv[:1] == ["attested"] and len(argv) in (1, 3) and (ref or len(argv) == 1):
        table = makers()
        for folder, _old, new in moved(ref):
            owner = table.get(repository(new).lower())
            if owner:
                print(folder, new, owner)
        return 0
    if argv[:1] == ["worse"] and len(argv) == 3:
        try:
            bad, said = worse(_report(argv[1]), _report(argv[2]))
        except (OSError, ValueError) as e:
            print(f"a report could not be read, so the move is not judged better: {e}", file=sys.stderr)
            return 1
        print(said)
        return 1 if bad else 0
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
