"""The check's own rules (catalog-check.py) and the release tool
(aerieos-release.py): an entry read at the pin a release takes, no open
entry, nothing taken away from a release, and what is said while no release
is listed.

    python3 -m unittest discover -s tools -p 'test_*.py'

The readers the check uses are AerieOS's own, from a checkout. Here small
stand-ins answer for them, so the rules are held with no checkout; with
AERIEOS_CHECKOUT naming one, the rules that read an entry's pins are held
to that AerieOS's packformat too.
"""
import contextlib
import copy
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SELF = "https://github.com/aquilaelabs/aerieos-catalog"
CHECKOUT = os.environ.get("AERIEOS_CHECKOUT", "")


def load(name, root=None):
    """One of the tools as a module, reading the catalog at `root`."""
    was = os.environ.get("CATALOG_ROOT")
    if root:
        os.environ["CATALOG_ROOT"] = root
    try:
        spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(HERE, name + ".py"))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if was is None:
            os.environ.pop("CATALOG_ROOT", None)
        else:
            os.environ["CATALOG_ROOT"] = was


cc = load("catalog-check")


class Format:
    """An entry's pins as AerieOS's packformat reads them: the stand-in the
    rules are held with where no checkout is named."""
    FORMAT = 5

    @staticmethod
    def of(doc):
        v = doc.get("format", 1) if isinstance(doc, dict) else 1
        return v if isinstance(v, int) and not isinstance(v, bool) and v >= 1 else None

    @staticmethod
    def topics_refused(_doc):
        return ""

    @staticmethod
    def older_refused(entry):
        older, below = entry.get("older"), entry.get("format", 1)
        if older is None:
            return ""
        if not isinstance(older, list) or not older:
            return "older lists up to 8 earlier pins of the entry"
        for pin in older:
            if not isinstance(pin, dict) or not isinstance(pin.get("format"), int) or pin["format"] >= below:
                return "earlier pins go from the newest format down"
            below = pin["format"]
        return ""

    @classmethod
    def pin_for(cls, entry, reads=None):
        reads = cls.FORMAT if reads is None else reads
        fmt = cls.of(entry)
        if fmt is None:
            return None
        own = {k: v for k, v in entry.items() if k != "older"}
        if fmt <= reads:
            return own
        pin = next((p for p in entry.get("older") or [] if p["format"] <= reads), None) if not cls.older_refused(entry) else None
        keys = ("format", "framework", "commit", "sha256", "platforms", "label", "works_with", "held", "online", "install_rev", "adapter_rev", "shipped_rev")
        return {**{k: v for k, v in own.items() if k not in keys}, **pin} if pin else None


def real_format():
    """The packformat of the AerieOS AERIEOS_CHECKOUT names, which imports
    nothing of the rest of it."""
    spec = importlib.util.spec_from_file_location("packformat_real", os.path.join(CHECKOUT, "scripts", "dashboard", "packformat.py"))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FORMATS = [("the stand-in", Format)] + ([("the checkout's own", real_format())] if CHECKOUT else [])


def entry(name, tier="vetted", url="https://github.com/acme/pack", commit="a" * 40, **more):
    return {"name": name, "url": url, "commit": commit, "sha256": "0" * 64, "tier": tier, "withdrawn": False,
            "about": name, "platforms": ["linux/amd64"], "maker": "Somebody", "held": "pinned", **more}


def index(*packs):
    return {"version": 1, "formats": {}, "packs": list(packs)}


OLD = {"format": 5, "framework": "5.2", "commit": "b" * 40, "sha256": "1" * 64, "platforms": ["linux/amd64"], "held": "installer",
       "online": "Its installer downloads the rest from its vendor."}


class Away(unittest.TestCase):
    """Nothing is taken away from a release: what it could take of the
    index a change started from, it can still take."""

    def test_a_pack_that_moves_format_and_keeps_its_older_pin(self):
        was = index(entry("hexkit", format=5, framework="5.2"))
        now = index(entry("hexkit", format=6, commit="c" * 40, older=[OLD]))
        for what, pf in FORMATS:
            self.assertEqual(cc.away(was, now, 5, pf.pin_for), [], what)
            self.assertEqual(cc.away(was, now, 6, pf.pin_for), [], what)
            # ...and the release that reads only the older format is answered that pin.
            self.assertEqual(pf.pin_for(now["packs"][0], 5)["commit"], "b" * 40, what)

    def test_a_pack_that_moves_format_and_drops_the_pin(self):
        was = index(entry("hexkit", format=5))
        now = index(entry("hexkit", format=6, commit="c" * 40))
        for what, pf in FORMATS:
            said = cc.away(was, now, 5, pf.pin_for)
            self.assertEqual(len(said), 1, what)
            self.assertIn("hexkit has no pin left that it reads", said[0])
            self.assertIn("keeps its older pin (older) until no listed release needs it", said[0])
            # The release that reads the new format lost nothing.
            self.assertEqual(cc.away(was, now, 6, pf.pin_for), [], what)

    def test_an_older_pin_dropped_while_a_release_still_takes_it(self):
        was = index(entry("hexkit", format=6, commit="c" * 40, older=[OLD]))
        now = index(entry("hexkit", format=6, commit="c" * 40))
        for what, pf in FORMATS:
            self.assertTrue(cc.away(was, now, 5, pf.pin_for), what)
            self.assertEqual(cc.away(was, now, 6, pf.pin_for), [], what)

    def test_an_entry_removed_or_withdrawn(self):
        was = index(entry("hexkit"), entry("other"))
        for what, pf in FORMATS:
            said = cc.away(was, index(entry("other")), 5, pf.pin_for)
            self.assertTrue(len(said) == 1 and "hexkit is gone from the index" in said[0] and "withdrawn" in said[0], (what, said))
            # Withdrawn is how an entry goes: said to every install, and no failure here.
            self.assertEqual(cc.away(was, index(entry("hexkit", withdrawn=True), entry("other")), 5, pf.pin_for), [], what)
            # One that was withdrawn already, or that the release never read, owes it nothing.
            self.assertEqual(cc.away(index(entry("hexkit", withdrawn=True)), index(), 5, pf.pin_for), [], what)
            self.assertEqual(cc.away(index(entry("hexkit", format=6)), index(), 5, pf.pin_for), [], what)

    def test_a_new_entry_and_a_moved_pin(self):
        was = index(entry("hexkit"))
        now = index(entry("hexkit", commit="c" * 40), entry("new-tool"))
        for what, pf in FORMATS:
            self.assertEqual(cc.away(was, now, 5, pf.pin_for), [], what)
            self.assertEqual(cc.away({}, now, 5, pf.pin_for), [], what)


class Fetched:
    """Stand-ins for the AerieOS modules that read a folder at its pin:
    `manifests` maps a commit to what the folder says there."""

    def __init__(self, manifests, differs=()):
        self.manifests, self.said, self.asked = manifests, list(differs), []
        self.MANIFEST = "bbtool.json"

    # toolpacks
    def fetch(self, url, commit="", shipped=(), sha256="", path=""):
        self.asked.append(("fetch", url, commit, path))
        m = self.manifests.get(commit)
        if m is None:
            return {"error": f"could not fetch {url}"}
        return {"manifest": m["doc"], "held": {"word": m["held"][0], "why": m["held"][1]}}

    def fetch_folder(self, url, commit, sha256, path, files, cap=0):
        self.asked.append(("folder", url, commit, path))
        m = self.manifests.get(commit)
        if m is None:
            return {"error": f"could not fetch {url}"}
        return {"files": {name: (b"services: {}" if name == "compose.yml" else json.dumps(m["doc"]).encode()) for name in files}}

    def validate(self, doc, shipped=(), official=False):
        return dict(doc, _held=self.manifests[doc["_at"]]["held"]), []

    # nasapps
    def held_of(self, app):
        return {"word": self.held[0], "why": self.held[1]}

    # catalogentry
    def differs(self, entry, url=""):
        self.asked.append(("differs", url, entry["commit"], entry.get("path") or ""))
        return list(self.said)


def aerieos(fetched, pf=Format, held=("pinned", "every download is held")):
    fetched.held = held
    fmt = types.SimpleNamespace(of=pf.of, pin_for=pf.pin_for, older_refused=pf.older_refused, topics_refused=pf.topics_refused,
                                held=lambda m: m["_held"])
    return types.SimpleNamespace(toolpacks=fetched, nasapps=fetched, catalogentry=fetched, packformat=fmt, reads=5)


class History(unittest.TestCase):
    """What an entry keeps of the versions it served (history.json), read at
    its pin and held to growing only, by the AerieOS that reads one."""

    def reads(self, at):
        """An AerieOS whose folder read answers `at`'s history by commit:
        a list, a string for bytes that are no JSON, None for no file."""
        def fetch_folder(url, commit, sha256, path, files, cap=0, maybe=(), top=False):
            if commit not in at:
                return {"error": f"could not fetch {url}"}
            h = at[commit]
            return {"files": {} if h is None else {"history.json": h.encode() if isinstance(h, str) else json.dumps({"history": h}).encode()}}
        pf = types.SimpleNamespace(
            HISTORY="history.json", HISTORY_BYTES=1 << 18,
            history_checked=lambda doc: (doc["history"], []) if all("on" in e for e in doc.get("history", [{}])) else ([], ["history entry 1: on is the day the pin moved"]),
            history_grows=lambda was, now: "" if now[len(now) - len(was):] == was else "its history rewrites or drops an entry it had")
        return types.SimpleNamespace(packformat=pf, toolpacks=types.SimpleNamespace(fetch_folder=fetch_folder))

    def test_a_history_is_read_at_the_pin_and_only_ever_added_to(self):
        one, two = {"on": "2026-11-01", "version": "1.0"}, {"on": "2026-12-02", "version": "1.1"}
        a, b = entry("hexkit", commit="a" * 40), entry("hexkit", commit="b" * 40)
        said = lambda at, before=None: cc.history_said(b, "https://example.org/x", self.reads(at), before, "https://example.org/x")   # noqa: E731
        self.assertEqual(said({"b" * 40: None}), [], "an entry that keeps none")
        self.assertEqual(said({"a" * 40: [one], "b" * 40: [two, one]}, a), [], "one entry more on top")
        self.assertEqual(said({"a" * 40: None, "b" * 40: [two]}, a), [], "its first")
        self.assertEqual(said({"a" * 40: [one], "b" * 40: [two]}, a), ["hexkit: its history rewrites or drops an entry it had"])
        self.assertEqual(said({"a" * 40: [one], "b" * 40: None}, a), ["hexkit: its history rewrites or drops an entry it had"], "taken away whole")
        self.assertEqual(said({"b" * 40: [{"version": "1.1"}]}), ["hexkit: its history.json: history entry 1: on is the day the pin moved"])
        self.assertEqual(said({"b" * 40: "{not json"}), ["hexkit: its history.json is not JSON"])
        # The same pin compared with itself is no change to hold.
        self.assertEqual(cc.history_said(b, "u", self.reads({"b" * 40: [two]}), b, "u"), [])

    def test_an_aerieos_from_before_it_passes_it_over(self):
        self.assertEqual(cc.history_said(entry("hexkit"), "u", aerieos(Fetched({}))), [])


PINNED = ("pinned", "every download it makes is held to a pin")
OPEN = ("open", "its install steps run with the network, and its entry does not say what they fetch")


class Entry(unittest.TestCase):
    """One entry, at the pin a release takes of it."""

    def test_a_pack_whose_downloads_are_held(self):
        f = Fetched({"a" * 40: {"doc": {"name": "hexkit"}, "held": PINNED}})
        self.assertEqual(cc.check_entry(entry("hexkit"), aerieos(f)), [])
        # Read once for what it says of itself, and once by the reader an install uses.
        self.assertEqual(sorted(a[0] for a in f.asked), ["differs", "fetch"])

    def test_no_entry_is_open(self):
        f = Fetched({"a" * 40: {"doc": {"name": "hexkit"}, "held": OPEN}})
        said = cc.check_entry(entry("hexkit", held="open"), aerieos(f))
        self.assertEqual(len(said), 1, said)
        self.assertIn("hexkit reads open: its install steps run with the network", said[0])
        self.assertIn("The catalog holds no open entry", said[0])
        # An entry that says pinned of a manifest that reads open is refused twice
        # over: for being open, and for saying what its manifest does not.
        f = Fetched({"a" * 40: {"doc": {"name": "hexkit"}, "held": OPEN}}, differs=["the entry says held pinned and its manifest open"])
        said = cc.check_entry(entry("hexkit"), aerieos(f))
        self.assertTrue(any("reads open" in s for s in said) and any("the entry says held pinned" in s for s in said), said)

    def test_an_entry_that_says_no_word(self):
        f = Fetched({"a" * 40: {"doc": {"name": "hexkit"}, "held": PINNED}}, differs=["the entry says held (nothing) and its manifest pinned"])
        e = entry("hexkit")
        del e["held"]
        said = cc.check_entry(e, aerieos(f))
        self.assertTrue(any("says no held word" in s and "packs-export.py" in s for s in said), said)
        self.assertTrue(any("the entry says held (nothing)" in s for s in said), said)

    def test_what_its_folder_does_not_say_is_refused_in_the_readers_words(self):
        f = Fetched({"a" * 40: {"doc": {"name": "hexkit"}, "held": PINNED}},
                    differs=["the entry says format 5 and its manifest 6", "the entry says platforms ['linux/amd64'] and its manifest ['linux/arm64']"])
        said = cc.check_entry(entry("hexkit"), aerieos(f))
        self.assertEqual(said, ["hexkit: the entry says format 5 and its manifest 6",
                                "hexkit: the entry says platforms ['linux/amd64'] and its manifest ['linux/arm64']"])
        # A folder that cannot be read at the pin: said once.
        f = Fetched({}, differs=["could not fetch https://github.com/acme/pack"])
        self.assertEqual(cc.check_entry(entry("hexkit"), aerieos(f)), ["hexkit: could not fetch https://github.com/acme/pack"])

    def test_an_app(self):
        doc = {"name": "whoami", "port": 8089, "license": {"label": "MIT"}}
        e = entry("whoami", "aerie", url=SELF, path="packs/apps/whoami", kind="app")
        f = Fetched({"a" * 40: {"doc": doc, "held": PINNED}})
        self.assertEqual(cc.check_entry(e, aerieos(f, held=("pinned", "every image it runs is named by the digest its entry carries"))), [])
        # Its own repository is read from this checkout, never fetched back.
        self.assertTrue(all(a[1].startswith("file://") for a in f.asked), f.asked)
        said = cc.check_entry(e, aerieos(Fetched({"a" * 40: {"doc": doc, "held": PINNED}}),
                                         held=("open", "traefik/whoami:v1.10.4 is named by its tag alone: the registry may serve another image under it")))
        self.assertTrue(len(said) == 1 and "whoami reads open: traefik/whoami:v1.10.4 is named by its tag alone" in said[0], said)
        f = Fetched({"a" * 40: {"doc": {"name": "whoami"}, "held": PINNED}})
        said = cc.check_entry(e, aerieos(f))
        self.assertEqual(said, ["whoami: bbapp.json names no port", "whoami: bbapp.json names no license"])

    def test_an_official_entry(self):
        at = "a" * 40
        e = entry("jdk", "official", url=SELF, path="packs/official/jdk")
        f = Fetched({at: {"doc": {"name": "jdk", "tier": "official", "_at": at}, "held": PINNED}})
        self.assertEqual(cc.check_entry(e, aerieos(f)), [])
        # Its manifest is read whole, by the folder: a pack's own size does not hold it.
        self.assertIn("folder", [a[0] for a in f.asked])
        # One whose manifest is not written as AerieOS's own is no official entry.
        f = Fetched({at: {"doc": {"name": "jdk", "_at": at}, "held": PINNED}})
        self.assertEqual(cc.check_entry(e, aerieos(f)), ["jdk: the entry is official and its manifest url"])
        # ...and an official entry is one of this repository's own folders.
        said = cc.check_entry(entry("jdk", "official"), aerieos(Fetched({})))
        self.assertTrue(len(said) == 1 and "an official entry is one of this repository's own" in said[0], said)

    def test_who_it_is_by(self):
        said = cc.check_entry(entry("hexkit", maker=""), aerieos(Fetched({})))
        self.assertTrue(len(said) == 1 and "names who its tool is by" in said[0], said)


class Keys(unittest.TestCase):
    """Every key at the top of an entry's newest manifest is read by one of
    the releases named, and a key that is going is said."""

    def test_what_a_release_says_of_a_manifests_keys(self):
        doc = {"name": "hexkit", "verbz": {}, "notes": {}, "x-mine": 1}
        says = types.SimpleNamespace(unread=lambda d: [k for k in d if k in ("verbz", "notes")], deprecated=lambda d: [("about", "say it in label")] if "about" in d else [])
        self.assertEqual(cc.keys_said(doc, types.SimpleNamespace(packformat=says)), {"unread": ["verbz", "notes"], "deprecated": []})
        self.assertEqual(cc.keys_said({**doc, "about": "x"}, types.SimpleNamespace(packformat=says))["deprecated"], [["about", "say it in label"]])
        # A third party's pack is read by the fetch an install makes, whose answer carries both.
        checked = {"name": "hexkit", "unread": ["verbz"], "going": [{"key": "about", "instead": "say it in label"}]}
        self.assertEqual(cc.keys_said(checked, types.SimpleNamespace(packformat=says), True), {"unread": ["verbz"], "deprecated": [["about", "say it in label"]]})
        self.assertEqual(cc.keys_said({"name": "hexkit"}, types.SimpleNamespace(packformat=says), True), {"unread": [], "deprecated": []})
        self.assertEqual(cc.keys_said(checked, types.SimpleNamespace(packformat=types.SimpleNamespace()), True), {"unread": None, "deprecated": None})
        # A release from before it could say says nothing, which is not "none".
        self.assertEqual(cc.keys_said(doc, types.SimpleNamespace(packformat=types.SimpleNamespace())), {"unread": None, "deprecated": None})

    def test_a_key_every_release_asked_leaves_unread_is_read_by_nobody(self):
        self.assertEqual(cc.nobody_reads({"0.9.0": ["verbz", "notes"], "0.9.1": ["verbz"]}), (["verbz"], {"notes": ["0.9.0"]}))
        self.assertEqual(cc.nobody_reads({"0.9.0": None, "0.9.1": ["verbz"]}), (["verbz"], {}), "one that cannot say is not asked")
        self.assertEqual(cc.nobody_reads({"0.9.0": ["notes"], "0.9.1": []}), ([], {"notes": ["0.9.0"]}), "the second number at work")
        self.assertEqual(cc.nobody_reads({"0.9.0": None}), ([], {}), "nobody asked, nothing said")
        self.assertEqual(cc.nobody_reads({}), ([], {}))

    def test_an_entry_hands_back_the_manifest_it_was_read_from(self):
        f, seen = Fetched({"a" * 40: {"doc": {"name": "hexkit", "verbz": {}}, "held": PINNED}}), {}
        self.assertEqual(cc.check_entry(entry("hexkit"), aerieos(f), None, seen), [])
        self.assertEqual(seen, {"doc": {"name": "hexkit", "verbz": {}}, "checked": True})
        cc.check_entry(entry("zig", tier="official", url=SELF, path="packs/official/zig"), aerieos(Fetched({"a" * 40: {"doc": {"name": "zig", "tier": "official", "_at": "a" * 40}, "held": PINNED}})), None, seen)
        self.assertEqual(seen["checked"], False, "one of AerieOS's own is read as it is written")
        seen = {}
        cc.check_entry(entry("hexkit", commit="c" * 40), aerieos(f), None, seen)
        self.assertEqual(seen, {}, "one that could not be read hands back none")


class Kept(unittest.TestCase):
    """The manifests each AerieOS keeps of the pack formats it has read,
    read by every release named that reads the format."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def checkout(self, label, files):
        top = os.path.join(self.dir, label)
        for key, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(top, cc.KEPT, key)), exist_ok=True)
            with open(os.path.join(top, cc.KEPT, key), "w", encoding="utf-8") as f:
                f.write(text)
        os.makedirs(top, exist_ok=True)
        return label, top

    @staticmethod
    def reader(reads, refuses=()):
        """An AerieOS that reads up to `reads` and refuses a manifest that
        says one of `refuses`."""
        def validate(doc, shipped=(), official=False):
            return doc, [f"{k} is no key of {'an official' if official else 'a'} manifest" for k in refuses if k in doc]
        check_app = lambda meta, compose: {"error": "compose.yml names no service"} if "services" not in compose else {}   # noqa: E731
        return types.SimpleNamespace(reads=reads, toolpacks=types.SimpleNamespace(validate=validate), nasapps=types.SimpleNamespace(check_app=check_app))

    def test_what_an_aerieos_keeps(self):
        _, where = self.checkout("a", {"1/hexkit.json": "{}", "1/whoami.bbapp.json": "{}", "1/whoami.compose.yml": "services: {}", "1/README": "no"})
        os.makedirs(os.path.join(where, cc.KEPT, "notes"))
        self.assertEqual(cc.kept_in(where), {"1/hexkit.json": "{}", "1/whoami.bbapp.json": "{}", "1/whoami.compose.yml": "services: {}"})
        self.assertEqual(cc.kept_in(os.path.join(self.dir, "nowhere")), {}, "a release from before it kept any")

    def test_the_newest_that_keeps_one_is_its_keeper_and_a_kept_file_is_never_rewritten(self):
        old = self.checkout("0.9.0", {"1/hexkit.json": '{"name": "hexkit"}', "1/zig.json": "{}"})
        new = self.checkout("0.9.1", {"1/hexkit.json": '{"name": "hexkit"}', "1/zig.json": '{"moved": 1}', "2/heron.json": "{}"})
        kept, keeper, bad = cc.kept_by([old, new])
        self.assertEqual(sorted(kept), ["1/hexkit.json", "1/zig.json", "2/heron.json"])
        self.assertEqual(keeper, {"1/hexkit.json": "0.9.1", "1/zig.json": "0.9.1", "2/heron.json": "0.9.1"})
        self.assertEqual(len(bad), 1)
        self.assertIn("the kept manifest 1/zig.json is not the file in AerieOS 0.9.1 that it is in AerieOS 0.9.0", bad[0])
        self.assertEqual(cc.kept_by([old])[2], [])

    def test_each_release_reads_what_its_format_reaches(self):
        kept = {"1/hexkit.json": '{"name": "hexkit"}', "2/heron.json": '{"name": "heron", "launch": {}}', "2/broken.json": "{not json",
                "1/whoami.bbapp.json": "{}", "1/whoami.compose.yml": "services: {}", "1/bare.bbapp.json": "{}",
                "1/shipped.json": '{"tier": "official", "launch": 1}'}
        got = cc.kept_read(kept, self.reader(1, refuses=("launch",)))
        self.assertEqual(got, {"1/hexkit.json": [], "1/whoami.bbapp.json": [], "1/bare.bbapp.json": ["compose.yml names no service"],
                               "1/shipped.json": ["launch is no key of an official manifest"]})
        got = cc.kept_read(kept, self.reader(2, refuses=("launch",)))
        self.assertEqual((got["2/heron.json"], got["2/broken.json"]), (["launch is no key of a manifest"], ["it is not JSON"]))

    def test_a_manifest_its_keeper_reads_is_read_by_every_release_that_reads_its_format(self):
        keeper = {"1/hexkit.json": "0.9.1", "1/grok.json": "0.9.1", "2/heron.json": "0.9.1", "1/old.json": "0.9.0"}
        read_by = {"0.9.0": {"1/hexkit.json": [], "1/grok.json": ["script is no recipe"], "1/old.json": []},
                   "0.9.1": {"1/hexkit.json": [], "1/grok.json": ["script is no recipe"], "2/heron.json": [], "1/old.json": []}}
        self.assertEqual(cc.kept_said(read_by, keeper), ([], 3, 1), "one its keeper refuses is set aside")
        # A newer AerieOS writes into a format an older one reads what that one refuses.
        read_by["0.9.0"]["1/hexkit.json"] = ["launch is no key of a manifest"]
        lines, read, aside = cc.kept_said(read_by, keeper)
        self.assertEqual((len(lines), read, aside), (1, 3, 1))
        self.assertIn("AerieOS 0.9.0 refuses the kept manifest 1/hexkit.json, which AerieOS 0.9.1 keeps and reads: launch is no key of a manifest", lines[0])
        self.assertIn("pack format 1 is read by every AerieOS that reads that format", lines[0])
        # ...and a newer one that no longer reads what an older one kept.
        read_by["0.9.0"]["1/hexkit.json"] = []
        read_by["0.9.1"]["1/old.json"] = ["verbs names at least one command"]
        lines = cc.kept_said(read_by, keeper)[0]
        self.assertEqual(len(lines), 1)
        self.assertIn("AerieOS 0.9.1 refuses the kept manifest 1/old.json, which AerieOS 0.9.0 keeps and reads", lines[0])

    @unittest.skipUnless(CHECKOUT, "AERIEOS_CHECKOUT names no AerieOS")
    def test_the_checkout_reads_every_manifest_it_keeps_or_its_own_tests_name_the_refusal(self):
        label, where = "the checkout", CHECKOUT
        kept, keeper, bad = cc.kept_by([(label, where)])
        self.assertEqual(bad, [])
        if not kept:
            self.skipTest("this AerieOS keeps no manifests")
        r = subprocess.run(["python3", "-I", "-c", (
            "import json, sys, importlib.util\n"
            "spec = importlib.util.spec_from_file_location('cc', sys.argv[1]); cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)\n"
            "print(json.dumps(cc.kept_read(cc.kept_in(sys.argv[2]), cc.Aerieos(sys.argv[2]))))"),
            os.path.join(HERE, "catalog-check.py"), where], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        got = json.loads(r.stdout)
        lines, read, aside = cc.kept_said({label: got}, keeper)
        self.assertEqual(lines, [])
        self.assertGreater(read, 10)
        # Set aside are the ones its own reader refuses on purpose: an early
        # recipe, and a coding agent's manifest from before every agent was
        # a whole pack (pack format 7), one in each format that had them.
        self.assertLessEqual(aside, 3, [k for k, v in got.items() if v])


class Pins(unittest.TestCase):
    """Every pin of an entry a release reads is checked by it, the one it
    takes first."""

    def test_the_pin_a_release_takes_and_the_older_ones_it_reads(self):
        e = entry("hexkit", format=6, commit="c" * 40, older=[OLD, {"format": 3, "commit": "d" * 40, "sha256": "2" * 64, "held": "pinned"}])
        for what, pf in FORMATS:
            reads = lambda n, pf=pf: [(p["format"], p["commit"][0]) for p in cc.pins_read(e, types.SimpleNamespace(packformat=pf, reads=n))]
            self.assertEqual(reads(6), [(6, "c"), (5, "b"), (3, "d")], what)
            self.assertEqual(reads(5), [(5, "b"), (3, "d")], what)
            self.assertEqual(reads(4), [(3, "d")], what)
            self.assertEqual(reads(2), [], what)
            # A pin is whole: the older one takes nothing from the newest.
            pin = cc.pins_read(e, types.SimpleNamespace(packformat=pf, reads=5))[0]
            self.assertEqual((pin["held"], pin["online"], pin["name"], pin.get("older")), ("installer", OLD["online"], "hexkit", None), what)

    def test_a_release_says_for_itself_which_pins_it_takes(self):
        # A release may pass over a pin in a format it reads, by its own
        # reader's word (packformat.reads_pin): that pin is none of its, and
        # is held to the releases that take it. One with no such word takes
        # every pin in a format it reads, as ever.
        e = entry("hexkit", format=6, commit="c" * 40, older=[OLD])

        class Takes(Format):
            @staticmethod
            def reads_pin(pin, reads):
                return not (reads >= 6 and pin["format"] < 6)
        took = lambda pf, n: [p["format"] for p in cc.pins_read(e, types.SimpleNamespace(packformat=pf, reads=n))]  # noqa: E731
        self.assertEqual(took(Format, 6), [6, 5])
        self.assertEqual(took(Takes, 6), [6], "the earlier pin is passed over by a release that says so")
        self.assertEqual(took(Takes, 5), [5], "and taken by one that reads no later format")
        only = entry("hexkit", format=5, commit="b" * 40)
        self.assertEqual([p["format"] for p in cc.pins_read(only, types.SimpleNamespace(packformat=Takes, reads=6))], [], "an entry with no pin it takes is passed over whole")


class Installs(unittest.TestCase):
    """Which packs the check installs, and by whose installer (installs)."""

    def test_each_third_partys_pack_that_differs_by_each_release(self):
        mine = entry("hexkit")
        was = index(entry("jdk", "official", url=SELF, path="packs/official/jdk"), entry("gem", "aerie", url=SELF, path="packs/aerie/gem"),
                    mine, entry("same"), entry("gone"), entry("app-of-theirs", kind="app"))
        now = copy.deepcopy(was)
        for p in now["packs"]:
            if p["name"] != "same":
                p["commit"] = "c" * 40
        next(p for p in now["packs"] if p["name"] == "gone")["withdrawn"] = True
        now["packs"].append(entry("new-tool", commit="d" * 40))
        asked = []

        def install(p, where):
            asked.append((p["name"], p["commit"][0], where))
            return [f"{p['name']}: it did not install"] if p["name"] == "new-tool" and where == "/old" else []
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            got = cc.installs(was, now, ["v1=/old", "/somewhere/next"], install)
        # Aerie's own, an app, a withdrawn entry and one that did not move are not installed.
        self.assertEqual(asked, [("hexkit", "c", "/old"), ("hexkit", "c", "/somewhere/next"), ("new-tool", "d", "/old"), ("new-tool", "d", "/somewhere/next")])
        self.assertEqual(got, (4, 1))
        self.assertIn("== hexkit installed by AerieOS v1's own installer", out.getvalue())
        self.assertIn("== new-tool installed by AerieOS next's own installer", out.getvalue())
        self.assertIn("FAIL  new-tool: it did not install", out.getvalue())

    def test_the_installs_alone_need_an_index_to_start_from_and_a_release(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            for argv in (["--installs-only", "--whose-from", "HEAD"], ["--installs-only", "--release", "/nowhere"]):
                with self.assertRaises(SystemExit):
                    cc.main(argv)
        self.assertIn("--installs-only installs the packs that differ from an index", err.getvalue())


class NoRelease(unittest.TestCase):
    """While aerieos-releases lists none, nothing passes for want of one."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.ar = load("aerieos-release", self.d)
        with open(os.path.join(self.d, "aerieos-releases"), "w", encoding="utf-8") as f:
            f.write(self.ar.releases_text([]))
        # The catalog is a repository, and a pack kept in it is pinned at a
        # commit of the branch being checked.
        git = ["git", "-c", "user.name=Somebody", "-c", "user.email=somebody@example.org", "-c", "commit.gpgsign=false", "-C", self.d]
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "a catalog"]):
            subprocess.run([*git, *args], check=True, capture_output=True)
        at = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        self.index = index(entry("hexkit", "aerie", url=SELF, commit=at, path="packs/aerie/hexkit", format=5, framework="5.2"))
        self.write(self.index)
        self.cc = load("catalog-check", self.d)

    def write(self, d):
        with open(os.path.join(self.d, "index.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(d, indent=1) + "\n")

    def run_check(self, *argv):
        # The signing tool the check loads reads the same catalog.
        out, was = io.StringIO(), os.environ.get("CATALOG_ROOT")
        os.environ["CATALOG_ROOT"] = self.d
        try:
            with contextlib.redirect_stdout(out):
                try:
                    code = self.cc.main(list(argv))
                except SystemExit as e:
                    code = e.code
        finally:
            if was is None:
                os.environ.pop("CATALOG_ROOT", None)
            else:
                os.environ["CATALOG_ROOT"] = was
        return code, out.getvalue()

    def test_the_file_this_repository_carries_is_the_tools(self):
        with open(os.path.join(os.path.dirname(HERE), "aerieos-releases"), encoding="utf-8") as f:
            text = f.read()
        tags = [ln.split()[0] for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
        self.assertEqual(text, self.ar.releases_text(tags))
        self.assertEqual(cc.listed(), tags)

    def test_a_run_with_no_aerieos_named_fails_and_says_so(self):
        self.assertEqual(self.cc.listed(), [])
        code, _ = self.run_check()
        self.assertIn("no AerieOS release is listed yet", str(code))
        self.assertIn("tools/aerieos-release.py TAG", str(code))

    def test_what_only_a_release_can_say_is_said_as_missing(self):
        # Whose alone needs no release, and says that none is listed.
        code, out = self.run_check("--whose-from", "HEAD")
        self.assertEqual(code, 0, out)
        self.assertIn("note  no AerieOS release is listed yet", out)
        self.assertIn("formats does not say which AerieOS first reads pack format 5", out)
        # A signed index is main's, and main is held to the releases it
        # serves: with none listed that is a failure, whatever the signature.
        with open(os.path.join(self.d, "index.sig"), "w", encoding="utf-8") as f:
            f.write("not a signature\n")
        code, out = self.run_check("--whose-from", "HEAD", "--signed")
        self.assertIn("formats does not say which AerieOS first reads it", str(code))
        self.write({**self.index, "formats": {"5": "0.9.0-dev.5700"}})
        code, out = self.run_check("--whose-from", "HEAD", "--signed")
        self.assertNotEqual(code, 0)
        self.assertIn("FAIL  a signed index is held to the releases it serves, and none is listed", out)

    def test_once_a_release_is_listed_the_formats_are_held(self):
        with open(os.path.join(self.d, "aerieos-releases"), "w", encoding="utf-8") as f:
            f.write(self.ar.releases_text(["v0.9.0-dev.5700"]))
        code, _ = self.run_check("--whose-from", "HEAD")
        self.assertIn("formats does not say which AerieOS first reads it", str(code))
        self.write({**self.index, "formats": {"5": "0.9.0-dev.5700"}})
        code, out = self.run_check("--whose-from", "HEAD")
        self.assertEqual(code, 0, out)
        self.assertNotIn("no AerieOS release is listed", out)


class Release(unittest.TestCase):
    """aerieos-release.py: a release listed, and the formats it brought dated."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.ar = load("aerieos-release", self.d)
        # A checkout of an AerieOS that reads pack format 5, as far as the tool reads one.
        self.aerieos = os.path.join(self.d, "aerieos")
        os.makedirs(os.path.join(self.aerieos, "scripts", "dashboard"))
        self.reads(5)
        with open(os.path.join(self.aerieos, "scripts", "dashboard", "catalogentry.py"), "w", encoding="utf-8") as f:
            f.write("")
        with open(os.path.join(self.d, "aerieos-releases"), "w", encoding="utf-8") as f:
            f.write(self.ar.releases_text([]))
        self.text = json.dumps({"formats": {"2": "0.9.0"}, "version": 1, "generated": "2026-11-20T00:00:00Z",
                                "packs": [entry("hexkit", format=5, framework="5.2"), entry("plain")]}, indent=1) + "\n"
        with open(os.path.join(self.d, "index.json"), "w", encoding="utf-8") as f:
            f.write(self.text)

    def reads(self, n):
        with open(os.path.join(self.aerieos, "scripts", "dashboard", "packformat.py"), "w", encoding="utf-8") as f:
            f.write(f"FORMAT = {n}\n")

    def run_tool(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = self.ar.main([*argv, "--aerieos", self.aerieos])
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()

    def now(self):
        with open(os.path.join(self.d, "index.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_which_releases_stay_listed_is_a_rule(self):
        served = self.ar.served
        devs = ["v0.9.0-dev.6645", "v0.9.0-dev.6665", "v0.9.0-dev.6752"]
        self.assertEqual(served(devs), (devs, []), "with no stable release listed the rule holds nothing")
        self.assertEqual(served([*devs, "v0.9.0"]), (["v0.9.0"], devs), "the first stable release ends the dev builds before it")
        self.assertEqual(served(["v0.9.0", "v0.9.1-dev.7000", "v0.9.1-dev.7100"]), (["v0.9.0", "v0.9.1-dev.7100"], ["v0.9.1-dev.7000"]), "the newest dev build alone")
        self.assertEqual(served(["v0.9.0", "v0.9.1", "v1.0.0", "v1.0.1", "v1.1.0"]), (["v1.0.0", "v1.0.1", "v1.1.0"], ["v0.9.0", "v0.9.1"]),
                         "every patch of the two newest minor lines")
        self.assertEqual(served(["v1.9.0", "v1.9.1", "v2.0.0"])[0], ["v1.9.0", "v1.9.1", "v2.0.0"], "the line before, across a major")
        self.assertEqual(served(["v1.0.0", "v1.1.0", "v1.2.0", "v1.0.9"])[1], ["v1.0.0", "v1.0.9"], "a patch of a line no longer served is not kept by coming late")
        self.assertEqual(served([]), ([], []))

    def test_listing_a_release_takes_off_what_the_rule_no_longer_serves(self):
        for tag in ("v0.9.0-dev.6645", "v0.9.0-dev.6752"):
            self.assertEqual(self.run_tool(tag)[0], 0)
        self.assertEqual(self.ar.listed(), ["v0.9.0-dev.6645", "v0.9.0-dev.6752"], "dev builds stay until a stable release is listed")
        code, out = self.run_tool("v0.9.0")
        self.assertEqual((code, self.ar.listed()), (0, ["v0.9.0"]), out)
        self.assertIn("v0.9.0-dev.6645 is taken off the list: the catalog no longer serves it (the catalog serves the stable releases of the two newest "
                      "minor lines and the newest dev build)", out)
        self.assertEqual(set(self.now()["formats"].values()), {"0.9.0"}, "alone, every format it reads is dated to it")
        self.reads(6)
        self.assertEqual(self.run_tool("v0.9.1-dev.7000")[0], 0)
        self.assertEqual(self.now()["formats"]["6"], "0.9.1-dev.7000")
        self.reads(7)
        for tag in ("v1.0.0", "v1.1.0"):
            code, out = self.run_tool(tag)
            self.assertEqual(code, 0, out)
        self.assertEqual(self.ar.listed(), ["v1.0.0", "v1.1.0"])
        # What a release taken off was named for is named for the next one served.
        self.assertEqual(self.now()["formats"], {"2": "1.0.0", "3": "1.0.0", "4": "1.0.0", "5": "1.0.0", "6": "1.0.0", "7": "1.0.0"})
        self.assertIn("pack format 5 is first read by AerieOS 1.0.0 among the releases served (it said 0.9.0)", out)
        self.assertEqual(self.ar.redated({"5": "0.9.0", "6": "1.0.1-dev.7", "7": "1.1.0", "8": "0.1.0"}, ["v0.9.0", "v1.0.0", "v1.0.1-dev.7", "v1.1.0"], ["v1.0.0", "v1.1.0"])[0],
                         {"5": "1.0.0", "6": "1.1.0", "7": "1.1.0", "8": "0.1.0"}, "each to the first release still served that came after it")
        # One the rule would not serve is refused, and nothing is written.
        with open(os.path.join(self.d, "aerieos-releases"), encoding="utf-8") as f:
            before = f.read()
        code, _out = self.run_tool("v0.9.5")
        self.assertIn("v0.9.5 is no release the catalog would serve", str(code))
        with open(os.path.join(self.d, "aerieos-releases"), encoding="utf-8") as f:
            self.assertEqual(f.read(), before)

    def test_the_workflow_an_author_copies_names_a_release_that_is_listed(self):
        p = os.path.join(self.d, "templates", "follow-pins.yml")
        os.makedirs(os.path.dirname(p))
        body = 'env:\n  PACK: "."\n  AERIEOS: v0.8.0\nsteps:\n  - ref: ${{ env.AERIEOS }}   # AERIEOS: by its tag\n'
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
        code, out = self.run_tool("v0.9.0-dev.5700")
        self.assertEqual(code, 0, out)
        self.assertIn("templates/follow-pins.yml runs the pin tool of v0.9.0-dev.5700", out)
        with open(p, encoding="utf-8") as f:
            self.assertEqual(f.read(), body.replace("v0.8.0", "v0.9.0-dev.5700"))

    def test_the_first_release(self):
        code, out = self.run_tool("v0.9.0-dev.5700")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ar.listed(), ["v0.9.0-dev.5700"])
        # Every format it reads is its: it is the oldest the catalog serves.
        self.assertEqual(self.now()["formats"], {"2": "0.9.0-dev.5700", "3": "0.9.0-dev.5700", "4": "0.9.0-dev.5700", "5": "0.9.0-dev.5700"})
        # Nothing else of the index moved, its date among it: signing stamps that.
        was = json.loads(self.text)
        self.assertEqual({k: v for k, v in self.now().items() if k != "formats"}, {k: v for k, v in was.items() if k != "formats"})
        self.assertIn("needs signing again", out)
        # ...and the file no longer says that none is listed.
        with open(os.path.join(self.d, "aerieos-releases"), encoding="utf-8") as f:
            self.assertNotIn("No release is listed yet", f.read())
        # Run again, it changes nothing.
        before = self.now()
        code, out = self.run_tool("v0.9.0-dev.5700")
        self.assertEqual((code, self.now(), self.ar.listed()), (0, before, ["v0.9.0-dev.5700"]))
        self.assertIn("was listed already", out)

    def test_a_later_release_dates_only_what_it_brought(self):
        self.run_tool("v0.9.0-dev.5700")
        self.reads(6)
        code, out = self.run_tool("v0.9.0-dev.5900")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ar.listed(), ["v0.9.0-dev.5700", "v0.9.0-dev.5900"])
        self.assertEqual(self.now()["formats"], {"2": "0.9.0-dev.5700", "3": "0.9.0-dev.5700", "4": "0.9.0-dev.5700", "5": "0.9.0-dev.5700", "6": "0.9.0-dev.5900"})

    def test_only_takes_the_others_off(self):
        self.run_tool("v0.9.0-dev.5700")
        code, out = self.run_tool("v0.9.0", "--only")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ar.listed(), ["v0.9.0"])
        self.assertIn("v0.9.0-dev.5700 is taken off the list", out)
        self.assertEqual(set(self.now()["formats"].values()), {"0.9.0"})

    def test_a_format_the_release_does_not_read(self):
        self.reads(4)
        code, _ = self.run_tool("v0.9.0-dev.5700")
        self.assertIn("pack format 5, which AerieOS 0.9.0-dev.5700 does not read", str(code))
        self.assertIn("nothing was written", str(code))
        self.assertEqual((self.ar.listed(), json.dumps(self.now(), indent=1) + "\n"), ([], self.text))

    def test_what_is_no_release(self):
        code, _ = self.run_tool("0.9.0")
        self.assertIn("is no release's tag", str(code))
        code, _ = self.run_tool("main")
        self.assertIn("is no release's tag", str(code))
        os.remove(os.path.join(self.aerieos, "scripts", "dashboard", "catalogentry.py"))
        code, _ = self.run_tool("v0.9.0")
        self.assertIn("is not an AerieOS the catalog serves", str(code))
        self.assertEqual(self.ar.listed(), [])


class Whole(unittest.TestCase):
    """What this repository's own index carries is what the rules ask."""

    def test_no_entry_is_open_and_none_says_no_word(self):
        with open(os.path.join(os.path.dirname(HERE), "index.json"), encoding="utf-8") as f:
            d = json.load(f)
        for p in d["packs"]:
            for pin in (p, *(p.get("older") or [])):
                self.assertIn(pin.get("held"), ("pinned", "installer"), p["name"])
                self.assertEqual(pin.get("held") == "installer", "online" in pin, p["name"])
        self.assertEqual(load("catalog-sign").check_index(copy.deepcopy(d), dated=False), [])



class Fresh(unittest.TestCase):
    """fresh.json: which signed index is current, said by a key that can say
    nothing else, for AerieOS to hold a frozen index to."""

    def test_a_signed_index_is_said_current_for_the_days_asked(self):
        import datetime
        import hashlib
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        cs = load("catalog-sign", root=d)
        with open(os.path.join(d, "index.json"), "wb") as f:
            f.write(b'{"version": 1, "generated": "2026-11-20T00:00:00Z", "packs": []}\n')
        key = os.path.join(d, "fresh.key")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            cs.keygen(key, "fresh")
        pub = out.getvalue().split()
        self.assertEqual(pub[0], "builderbot-catalog-fresh-ed25519")
        with self.assertRaises(SystemExit):
            cs.fresh(key)                       # no index.sig: only a signed index is said current
        with open(os.path.join(d, "index.sig"), "w") as f:
            f.write("builderbot-catalog-ed25519-signature 00\n")
        at = datetime.datetime(2026, 11, 26, 4, 17, tzinfo=datetime.timezone.utc)
        with contextlib.redirect_stdout(io.StringIO()):
            cs.fresh(key, 14, now=at)
        with open(os.path.join(d, "fresh.json"), "rb") as f:
            body = f.read()
        said = json.loads(body)
        with open(os.path.join(d, "index.json"), "rb") as f:
            self.assertEqual(said["index_sha256"], hashlib.sha256(f.read()).hexdigest())
        self.assertEqual((said["made"], said["expires"]), ("2026-11-26T04:17:00Z", "2026-12-10T04:17:00Z"))
        with open(os.path.join(d, "fresh.sig")) as f:
            words = f.read().split()
        self.assertEqual(words[0], "builderbot-catalog-fresh-ed25519-signature")
        from cryptography.hazmat.primitives.asymmetric import ed25519
        ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub[1])).verify(bytes.fromhex(words[1]), body)
        with self.assertRaises(SystemExit):
            cs.fresh(os.path.join(d, "index.sig"))   # not a freshness key


if __name__ == "__main__":
    unittest.main()
