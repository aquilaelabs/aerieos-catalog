"""What the moved pins workflow asks of a coding agent's or a toolchain's
moved download before it signs it (download-scan.py): which packs moved in
more than an image, the two pins installed and scanned, and every way the
move is left for a person in a sentence, never passed over.

    python3 -m unittest discover -s tools -p 'test_*.py'

The installer and the scanner are stood in for here: what they are asked,
in what order, and what is made of each answer. That the scanner reads a
store on a runner is a run's to prove.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("download_scan", os.path.join(HERE, "download-scan.py"))
assert spec and spec.loader
ds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ds)

H1, H2 = "1" * 64, "2" * 64
AGENT = "packs/agents/claude"


def report(*found):
    return {"Results": [{"Target": "store", "Vulnerabilities": [
        {"Severity": s, "VulnerabilityID": i, "PkgName": p, "FixedVersion": "9"} for s, i, p in found]}]}


class Repo(unittest.TestCase):
    """A catalog on disk: an agent, a service and a third party's pack, an
    index that pins the agent, and the tree moved from it."""

    def setUp(self):
        self.repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.work = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.work, True)
        for mod in (ds, ds.mp):
            patch = mock.patch.object(mod, "ROOT", self.repo)
            patch.start()
            self.addCleanup(patch.stop)
        self.git("init", "-q", "-b", "main")
        self.write(f"{AGENT}/bbtool.json", {"name": "claude", "install": {"fetch": [{"version": "1.0", "sha256": H1}]}})
        self.write("packs/services/nginx/bbtool.json", {"name": "nginx", "images": {"nginx": f"nginx:1.31@sha256:{H1}"}})
        self.write("packs/vendor/x/bbtool.json", {"name": "x", "version": "1"})
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "the packs")
        self.first = self.git("rev-parse", "HEAD")
        self.write("index.json", {"packs": [{"name": "claude", "url": ds.SELF[0], "path": AGENT, "commit": self.first, "sha256": H1,
                                             "tier": "official", "older": [{"format": 5, "commit": "0" * 40}]}]})
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "the index")

    def git(self, *args):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
        return subprocess.run(["git", "-C", self.repo, *args], capture_output=True, text=True, check=True, env=env).stdout.strip()

    def write(self, path, what):
        os.makedirs(os.path.dirname(os.path.join(self.repo, path)), exist_ok=True)
        with open(os.path.join(self.repo, path), "w", encoding="utf-8") as f:
            json.dump(what, f)

    def move(self):
        self.write(f"{AGENT}/bbtool.json", {"name": "claude", "install": {"fetch": [{"version": "1.1", "sha256": H2}]}})


class Moved(Repo):
    def test_a_manifest_moved_in_more_than_an_image_is_a_download_to_scan(self):
        old = {"version": "1", "images": {"a": f"a:1@sha256:{H1}"}, "service": {"images": {"b": f"b:1@sha256:{H1}"}}}
        self.assertFalse(ds.more_than_images(old, json.loads(json.dumps(old).replace(H1, H2))))
        self.assertTrue(ds.more_than_images(old, {**old, "version": "2"}))

    def test_aeries_own_agents_and_toolchains_that_moved_and_nothing_else(self):
        self.assertEqual(ds.moved(), [])
        self.move()
        self.write("packs/services/nginx/bbtool.json", {"name": "nginx", "images": {"nginx": f"nginx:1.31@sha256:{H2}"}})
        self.write("packs/vendor/x/bbtool.json", {"name": "x", "version": "2"})
        self.assertEqual(ds.moved(), [AGENT], "a service is its images, and a third party's pack is not this job's")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ds.main(["moved"]), 0)
        self.assertEqual(out.getvalue(), AGENT + "\n")


class Scratch(Repo):
    def test_the_moved_folder_is_on_a_commit_the_installer_can_fetch_and_the_branch_is_as_it_was(self):
        self.move()
        head, status = self.git("rev-parse", "HEAD"), self.git("status", "--porcelain")
        commit, sha, ref = ds.scratch_commit(AGENT, self.work)
        self.assertEqual((self.git("rev-parse", "HEAD"), self.git("status", "--porcelain")), (head, status))
        self.assertEqual(ref, "refs/scan/claude")
        self.assertEqual(json.loads(self.git("show", f"{commit}:{AGENT}/bbtool.json"))["install"]["fetch"][0]["version"], "1.1")
        arc = subprocess.run(["git", "-C", self.repo, "archive", "--format=tar", commit, AGENT], capture_output=True, check=True).stdout
        self.assertEqual(sha, hashlib.sha256(arc).hexdigest())
        # Fetched at its commit as the release's installer fetches a pin.
        to = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, to, True)
        subprocess.run(["git", "init", "-q", to], check=True)
        got = subprocess.run(["git", "-C", to, "fetch", "-q", "--depth", "1", "file://" + self.repo, commit], capture_output=True, text=True, check=False)
        self.assertEqual(got.returncode, 0, got.stderr)


class Scanned(Repo):
    def setUp(self):
        super().setUp()
        self.move()
        self.asked, self.reports = [], {"old": report(("HIGH", "CVE-1", "zlib")), "new": report(("HIGH", "CVE-2", "zlib"))}
        self.installs = {}
        self.sizes = {}

    def install(self, entry, store, checkout, seconds):
        which = os.path.basename(store)
        self.asked.append(("install", which, entry["commit"], entry["sha256"], "older" in entry, checkout, seconds))
        said = self.installs.get(which, "")
        if said == "nothing":
            return ""
        if not said:
            os.makedirs(os.path.join(store, "store"))
            with open(os.path.join(store, "store", "tool"), "wb") as f:
                f.truncate(self.sizes.get(which, 10))
        return said

    def trivy(self, store, out, image, cache, seconds):
        which = os.path.basename(store)
        self.asked.append(("scan", which, image, seconds))
        if self.reports[which] is None:
            return False
        with open(out, "w", encoding="utf-8") as f:
            f.write(self.reports[which] if isinstance(self.reports[which], str) else json.dumps(self.reports[which]))
        return True

    def scan(self, folder=AGENT):
        return ds.scan(folder, "/aerieos", self.work, "trivy@sha256:" + H1, install=self.install, trivy=self.trivy)

    def test_both_pins_are_installed_and_scanned_and_no_worse_passes(self):
        held, said = self.scan()
        self.assertFalse(held, said)
        self.assertIn("scans no worse", said)
        self.assertIn("high 1 -> 1", said)
        old, new = self.asked[0], self.asked[1]
        self.assertEqual([a[:2] for a in self.asked], [("install", "old"), ("install", "new"), ("scan", "old"), ("scan", "new")])
        # The pin main serves as the index has it, and the tree's folder on a commit of its own.
        self.assertEqual(old[2:5], (self.first, H1, True))
        self.assertNotEqual(new[2], self.first)
        self.assertEqual(json.loads(self.git("show", f"{new[2]}:{AGENT}/bbtool.json"))["install"]["fetch"][0]["version"], "1.1")
        self.assertFalse(new[4], "the moved pin alone: no older pin of the entry stands in for it")
        self.assertEqual((old[5], old[6]), ("/aerieos", ds.INSTALL_SECONDS))
        self.assertEqual(self.asked[2][2:], ("trivy@sha256:" + H1, ds.SCAN_SECONDS))
        # Nothing is left behind: no store, and no ref of the scratch commit's.
        self.assertFalse(os.path.exists(os.path.join(self.work, "old")) or os.path.exists(os.path.join(self.work, "new")))
        self.assertEqual(self.git("for-each-ref", "refs/scan"), "")

    def test_a_move_that_scans_worse_is_a_persons(self):
        self.reports["new"] = report(("HIGH", "CVE-1", "zlib"), ("CRITICAL", "CVE-3", "openssl"))
        held, said = self.scan()
        self.assertTrue(held)
        self.assertIn("scans worse", said)
        self.assertIn("critical 0 -> 1", said)

    def test_a_pin_that_did_not_install_or_installs_nothing_here_is_never_a_pass(self):
        for which, how, words in (("old", "failed", "the pin main serves could not be installed"), ("new", "failed", "its moved pin could not be installed"),
                                  ("new", "late", f"its moved pin did not install within {ds.INSTALL_SECONDS} s"),
                                  ("new", "nothing", "its moved pin installs nothing on this job's machine")):
            self.installs = {which: how}
            self.asked = []
            held, said = self.scan()
            self.assertTrue(held, (which, how))
            self.assertIn(words, said)
            self.assertIn("was not scanned", said)
            self.assertFalse([a for a in self.asked if a[0] == "scan"], "nothing is scanned of a move one side of which is missing")

    def test_a_scan_that_did_not_run_or_said_nothing_readable_is_never_a_pass(self):
        self.reports["new"] = None
        self.assertEqual(self.scan(), (True, "what its moved pin installs could not be scanned"))
        self.reports["new"] = "the scanner said nothing"
        held, said = self.scan()
        self.assertTrue(held)
        self.assertIn("could not be read", said)

    def test_the_largest_are_held_with_their_size_said_and_never_skipped(self):
        # Declared too large: not installed at all.
        self.write(f"{AGENT}/bbtool.json", {"name": "claude", "shipped": {"source": {"download": {"bytes": ds.DECLARED_MOST + 1}, "version": "2"}}})
        held, said = self.scan()
        self.assertTrue(held)
        self.assertRegex(said, r"its download is declared at 2\.0 GB, over the 2\.0 GB this job installs twice and scans: it was not scanned")
        self.assertEqual(self.asked, [])
        # Installed and larger than is scanned: said, and not scanned.
        self.move()
        with mock.patch.object(ds, "STORE_MOST", 100):
            self.sizes = {"new": 101}
            held, said = self.scan()
        self.assertTrue(held)
        self.assertIn("its moved pin installs 0.0 GB, over the 0.0 GB this job scans: it was not scanned", said)
        self.assertFalse([a for a in self.asked if a[0] == "scan"])

    def test_the_runs_time_for_scans_is_shared_and_what_is_left_is_held(self):
        ticks = iter([0.0, ds.BUDGET_SECONDS + 1.0])
        held, _ = ds.scan(AGENT, "/aerieos", self.work, "t@sha256:" + H1, install=self.install, trivy=self.trivy, clock=lambda: next(ticks))
        self.assertFalse(held)
        self.asked = []
        held, said = self.scan()
        self.assertTrue(held)
        self.assertIn("was spent before its turn, so it was not scanned", said)
        self.assertEqual(self.asked, [])

    def test_a_pack_the_index_does_not_serve_or_no_pack_of_aeries(self):
        self.assertEqual(self.scan("packs/vendor/x")[0], True)
        self.assertEqual(self.scan("packs/agents/../../etc")[0], True)
        self.write("packs/official/new/bbtool.json", {"name": "new"})
        held, said = self.scan("packs/official/new")
        self.assertTrue(held)
        self.assertIn("has no entry for it", said)
        self.assertEqual(self.asked, [])

    def test_the_command_ends_1_with_the_sentence_when_the_move_is_held(self):
        out = io.StringIO()
        with mock.patch.object(ds, "scan", lambda folder, checkout, work, image: (True, "because")), contextlib.redirect_stdout(out):
            self.assertEqual(ds.main(["scan", AGENT, "--aerieos", "/aerieos", "--work", self.work]), 1)
        self.assertEqual(out.getvalue(), "because\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ds.main(["scan", AGENT, "--aerieos", "/aerieos", "--work", self.work, "--trivy", "aquasec/trivy:latest"]), 1)
        self.assertIn("not named by its digest", out.getvalue())


class Words(unittest.TestCase):
    def test_the_scanner_is_asked_for_serious_fixable_findings_of_a_directory_as_json(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        ran = []

        def run(words, **kw):
            ran.append((words, kw))
            return subprocess.CompletedProcess(words, 0)
        with mock.patch.object(ds.subprocess, "run", run):
            self.assertTrue(ds.trivy(os.path.join(d, "new"), os.path.join(d, "new.json"), "aquasec/trivy:1@sha256:" + H1, os.path.join(d, "cache"), 7))
        words, kw = ran[0]
        self.assertEqual(words, ["docker", "run", "--rm", "-v", f"{d}/cache:/root/.cache", "-v", f"{d}/new:/scan:ro", "aquasec/trivy:1@sha256:" + H1,
                                 "rootfs", "--quiet", "--scanners", "vuln", "--severity", "CRITICAL,HIGH", "--ignore-unfixed", "--format", "json", "/scan"])
        self.assertEqual(kw["timeout"], 7)

        def late(words, **kw):
            raise subprocess.TimeoutExpired(words, 7)
        with mock.patch.object(ds.subprocess, "run", late):
            self.assertFalse(ds.trivy(os.path.join(d, "new"), os.path.join(d, "new.json"), "t@sha256:" + H1, os.path.join(d, "cache"), 7))

    def test_the_bound_holds_the_largest_pack_this_catalog_keeps(self):
        with open(os.path.join(os.path.dirname(HERE), "packs", "official", "pytorch", "bbtool.json"), encoding="utf-8") as f:
            self.assertGreater(ds.declared_bytes(json.load(f)), ds.DECLARED_MOST)
        self.assertEqual(ds.declared_bytes({"install": {"fetch": [{"url": "x"}]}}), 0)
        self.assertEqual(ds.declared_bytes({"download": {"bytes": True}}), 0)


if __name__ == "__main__":
    unittest.main()
