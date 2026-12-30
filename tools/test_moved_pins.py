"""The gate in front of the unattended signing key (moved-pins.py): a change
that is nothing but pins moved passes, for each kind of pack Aerie keeps
here, and each way of being more is refused by name, on the manifests
themselves and on a real repository.

    python3 -m unittest discover -s tools -p 'test_*.py'
"""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("moved_pins", os.path.join(HERE, "moved-pins.py"))
assert spec and spec.loader
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)

H1, H2, H3 = "1" * 64, "2" * 64, "3" * 64


def pack(version="1.2.3", rev=4, sha=(H1, H2)):
    return {"name": "claude", "format": 5, "tier": "official",
            "agent": {"command": "claude", "allow": ["read"],
                      "install": {"rev": rev, "bin": ".local/bin/claude", "pin": None, "online": "It installs itself.",
                                  "steps": [["chmod", "755", "{dir}/dl/claude"], ["{dir}/dl/claude", "install", "{version}"]],
                                  "fetch": [{"url": "https://maker.example/{version}/x64/claude", "to": "dl/claude", "platform": "linux/amd64",
                                             "version": version, "sha256": sha[0]},
                                            {"url": "https://maker.example/{version}/arm64/claude", "to": "dl/claude", "platform": "linux/arm64",
                                             "version": version, "sha256": sha[1]}]}}}


def entry(name, path, commit="a" * 40, sha="0" * 64, **more):
    return {"name": name, "url": "https://github.com/aquilaelabs/aerieos-catalog", "path": path, "commit": commit, "sha256": sha,
            "tier": "official", "withdrawn": False, "about": name, **more}


def index(*packs, generated="2026-12-01T00:00:00Z"):
    return {"version": 1, "formats": {"5": "0.9.0"}, "generated": generated, "packs": list(packs)}


CLAUDE = entry("claude", "packs/agents/claude", agent=True, install_rev=4)
JDK = entry("jdk", "packs/official/jdk", shipped_rev=2)


def toolchain(version="21.0.1", rev=2, sha=None, files=None, lock=None):
    """A toolchain as packs/official holds one: a checksum for each
    platform, and beside it a lock's set of files."""
    return {"name": "jdk", "format": 5, "tier": "official",
            "shipped": {"rev": rev, "verify": ["java", "-version"],
                        "source": {"kind": "archive", "url": "https://maker.example/{version}/jdk.tar.gz",
                                   "checksum": {"version": version, "sha256": sha or {"linux/amd64": H1, "linux/arm64": H2}},
                                   "lock": {"pip": ["ruff"]},
                                   "files": files or {"dl/pip/requirements.txt": "ruff==1.0 --hash=sha256:" + H1 + "\n"},
                                   "fetch": lock or [{"url": "https://files.example/packages/ruff-1.0.whl", "to": "dl/pip/ruff-1.0.whl", "sha256": H1},
                                                     {"url": "https://files.example/packages/dep-2.0.whl", "to": "dl/pip/dep-2.0.whl", "sha256": H2,
                                                      "platform": "linux/amd64"}]}}}


def service(digest=H1):
    return {"name": "nginx", "format": 5, "service": {"port": 80}, "config": {"mount": "/etc/nginx"},
            "images": {"nginx": f"nginx:1.31-alpine@sha256:{digest}", "db": f"postgres:16-alpine@sha256:{H2}"}}


COMPOSE = f"""services:
  app:
    image: nextcloud:30@sha256:{H1}
    ports:
      - "${{PORT}}:80"
  db:
    image: mariadb:11.4@sha256:{H2}
"""


class AnAgent(unittest.TestCase):
    def test_a_moved_version_with_its_digests_and_its_rev_is_a_moved_pin(self):
        moved, why = mp.manifest_moves(pack(), pack("1.2.4", 5, (H3, H1)))
        self.assertEqual((moved, why), ("1.2.3 -> 1.2.4", []))
        # An installer its maker did not change between two releases keeps its digest.
        self.assertEqual(mp.manifest_moves(pack(), pack("1.3.0", 5))[1], [])
        self.assertEqual(mp.manifest_moves(pack("1.9.0"), pack("1.10.0", 5, (H3, H3)))[1], [], "1.10 is newer than 1.9")
        self.assertEqual(mp.manifest_moves(pack("1.5.6-62"), pack("1.5.20-67", 5, (H3, H3)))[1], [], "a maker's own way of numbering")

    def test_anything_else_in_the_manifest_is_more(self):
        def changed(fn, version="1.2.4", rev=5):
            new = pack(version, rev, (H3, H1))
            fn(new)
            return " ".join(mp.manifest_moves(pack(), new)[1])
        r = lambda m: m["agent"]["install"]
        for what, fn in (("a step", lambda m: r(m)["steps"].append(["sh", "-c", "curl x | sh"])),
                         ("a word of a step", lambda m: r(m)["steps"][1].__setitem__(2, "--yes")),
                         ("the variable it is asked through", lambda m: r(m).update(pin=["V", "{v}"])),
                         ("its sentence", lambda m: r(m).update(online="It fetches whatever it likes.")),
                         ("what the agent may do", lambda m: m["agent"]["allow"].append("root")),
                         ("the pack's tier", lambda m: m.update(tier="aerie"))):
            self.assertRegex(changed(fn), "no pin|gained or lost", what)
        self.assertIn("not https from a host the pack already downloaded from", changed(lambda m: r(m)["fetch"][0].update(url="https://evil.example/{version}/claude")))
        self.assertIn("not https from a host", changed(lambda m: r(m)["fetch"][0].update(url="http://maker.example/{version}/x64/claude")))
        self.assertIn("not in a folder the pack already wrote to", changed(lambda m: r(m)["fetch"][0].update(to="bin/claude")))
        self.assertIn("not in a folder", changed(lambda m: r(m)["fetch"][0].update(to="dl/../../etc/claude")))
        self.assertIn("no longer the download it was", changed(lambda m: r(m)["fetch"][1].update(found={"from": "json"})))
        self.assertIn("no longer the download it was", changed(lambda m: r(m)["fetch"][1].update(platform="darwin/arm64")))
        self.assertIn("no longer the download it was", changed(lambda m: r(m)["fetch"].pop()))
        self.assertIn("no longer the download it was", changed(lambda m: r(m)["fetch"].append(dict(r(m)["fetch"][0]))))
        self.assertIn("gained or lost its sha256", changed(lambda m: r(m)["fetch"][0].pop("sha256")))
        self.assertIn("a download's sha256 is not one", changed(lambda m: r(m)["fetch"][0].update(sha256="latest")))
        self.assertIn("no longer the download it was", changed(lambda m: r(m)["fetch"].append({"url": "https://maker.example/extra", "to": "dl/extra", "sha256": H3})))

    def test_a_numbered_version_does_not_go_back_and_the_rev_goes_up_by_one(self):
        whole = pack()
        whole["version"] = "1.2.3"
        older = pack()
        older["version"] = "1.2.2"
        self.assertIn("which is older", " ".join(mp.manifest_moves(whole, older)[1]))
        for bad in ("1.2.4; rm -rf /", "", "a b", "x" * 90):
            self.assertIn("not a version's name", " ".join(mp.manifest_moves(pack(), pack(bad, 5, (H3, H1)))[1]), bad)
        for rev in (6, 3):
            self.assertIn("not up by one", " ".join(mp.manifest_moves(pack(), pack("1.2.4", rev, (H3, H1)))[1]), rev)
        for rev in ("5", True, None):
            self.assertIn("no pin", " ".join(mp.manifest_moves(pack(), pack("1.2.4", rev, (H3, H1)))[1]), rev)
        self.assertEqual(mp.manifest_moves(pack(), pack())[1], ["no pin moved"])
        self.assertEqual(mp.manifest_moves(pack(), pack(rev=5))[1], ["no pin moved"], "a rev alone moves nothing")

    def test_what_is_no_manifest_is_said(self):
        for old, new in ((None, pack()), (pack(), None), ([], [])):
            self.assertIn("not a pack's manifest", " ".join(mp.manifest_moves(old, new)[1]))


class AToolchain(unittest.TestCase):
    def test_a_checksum_for_each_platform_and_a_locks_whole_set_move(self):
        new = toolchain("21.0.2", 3, {"linux/amd64": H3, "linux/arm64": H1},
                        {"dl/pip/requirements.txt": "ruff==1.1 --hash=sha256:" + H3 + "\n"},
                        [{"url": "https://files.example/packages/ruff-1.1.whl", "to": "dl/pip/ruff-1.1.whl", "sha256": H3},
                         {"url": "https://files.example/packages/dep-2.1.whl", "to": "dl/pip/dep-2.1.whl", "sha256": H2, "platform": "linux/amd64"},
                         {"url": "https://files.example/packages/new-0.1.whl", "to": "dl/pip/new-0.1.whl", "sha256": H1}])
        self.assertEqual(mp.manifest_moves(toolchain(), new), ("21.0.1 -> 21.0.2", []))

    def test_each_way_of_being_more(self):
        def changed(fn):
            new = toolchain("21.0.2", 3)
            fn(new)
            return " ".join(mp.manifest_moves(toolchain(), new)[1])
        src = lambda m: m["shipped"]["source"]
        self.assertIn("not a digest in the shape it had", changed(lambda m: src(m)["checksum"].update(sha256={"linux/amd64": H3})))
        self.assertIn("not a digest in the shape it had", changed(lambda m: src(m)["checksum"].update(sha256=H3)))
        self.assertIn("no pin", changed(lambda m: src(m).update(url="https://evil.example/{version}/jdk.tar.gz")))
        self.assertIn("no pin", changed(lambda m: m["shipped"].update(verify=["sh", "-c", "curl x | sh"])))
        self.assertIn("no pin", changed(lambda m: src(m).update(lock={"pip": ["ruff", "evil"]})))
        self.assertIn("names other files than the lock's", changed(lambda m: src(m)["files"].update({"dl/pip/setup.sh": "x"})))
        self.assertIn("not https from a host", changed(lambda m: src(m)["fetch"].append({"url": "https://evil.example/x.whl", "to": "dl/pip/x.whl", "sha256": H3})))
        self.assertIn("not in a folder", changed(lambda m: src(m)["fetch"].append({"url": "https://files.example/x.whl", "to": "bin/x", "sha256": H3})))
        self.assertIn("a file with no way of its own", changed(lambda m: src(m)["fetch"].append(
            {"url": "https://files.example/x.whl", "to": "dl/pip/x.whl", "sha256": H3, "platform": "darwin/arm64"})))
        # A lock's files are a lock's: text beside no lock is a word like any other.
        bare, new = toolchain(), toolchain("21.0.2", 3, files={"dl/pip/requirements.txt": "evil\n"})
        for m in (bare, new):
            del m["shipped"]["source"]["lock"]
        self.assertIn("no pin", " ".join(mp.manifest_moves(bare, new)[1]))


class ADownloadsAddress(unittest.TestCase):
    """A host that serves everybody (a git host, a registry, a bucket) says
    nothing of whose download it is: an address moves only in what a
    version moves, and anywhere else on the host is more than a pin."""
    @staticmethod
    def pack(url, version="1.4.0", sha=H1):
        return {"name": "tool", "format": 5, "shipped": {"rev": 1, "source": {
            "kind": "archive", "fetch": [{"url": url, "to": "dl/tool.tgz", "version": version, "sha256": sha}]}}}

    def moves(self, old, new, version="1.10.2"):
        return mp.manifest_moves(self.pack(old), self.pack(new, version, H2))[1]

    def test_the_same_place_at_another_version_is_a_moved_pin(self):
        for old, new in (("https://github.com/good-org/good-tool/releases/download/v1.4.0/tool-1.4.0.tgz",
                          "https://github.com/good-org/good-tool/releases/download/v1.10.2/tool-1.10.2.tgz"),
                         ("https://github.com/good-org/good-tool/archive/" + "a1" * 20 + ".tar.gz",
                          "https://github.com/good-org/good-tool/archive/" + "9f" * 20 + ".tar.gz"),
                         ("https://registry.npmjs.org/@good/tool/-/tool-1.4.0.tgz", "https://registry.npmjs.org/@good/tool/-/tool-1.10.2.tgz")):
            self.assertEqual(self.moves(old, new), [], new)

    def test_another_place_on_the_same_host_is_more(self):
        old = "https://github.com/good-org/good-tool/releases/download/v1.4.0/tool.tgz"
        for new in ("https://github.com/attacker/malware/releases/download/v9/evil.tgz",
                    "https://github.com/good-org/other-tool/releases/download/v1.5.0/tool.tgz",
                    "https://github.com/good-org/good-tool/releases/download/v1.5.0/tool.tgz?from=elsewhere",
                    "https://github.com/good-org/good-tool/releases/download/v1.5.0/setup.tgz"):
            said = " ".join(self.moves(old, new))
            self.assertIn("is not where the pack downloaded this from", said, new)
        for old, new in (("https://storage.googleapis.com/good-bucket/tool/1.4.0/tool.tgz", "https://storage.googleapis.com/bad-bucket/tool/1.5.0/tool.tgz"),
                         ("https://registry.npmjs.org/@good/tool/-/tool-1.4.0.tgz", "https://registry.npmjs.org/@evil/tool/-/tool-1.5.0.tgz")):
            self.assertIn("is not where the pack downloaded this from", " ".join(self.moves(old, new)), new)


class AServiceAndAnApp(unittest.TestCase):
    def test_an_images_digest_moves_under_the_name_and_tag_it_had(self):
        self.assertEqual(mp.manifest_moves(service(), service(H3))[1], [])
        for what, fn in (("another tag", lambda m: m["images"].update(nginx=f"nginx:1.32-alpine@sha256:{H3}")),
                         ("another image", lambda m: m["images"].update(nginx=f"evil/nginx:1.31-alpine@sha256:{H3}")),
                         ("no digest", lambda m: m["images"].update(nginx="nginx:1.31-alpine")),
                         ("latest", lambda m: m["images"].update(nginx="nginx:latest"))):
            new = service(H3)
            fn(new)
            self.assertIn("not the image it was at another digest", " ".join(mp.manifest_moves(service(), new)[1]), what)
        new = service(H3)
        new["images"]["extra"] = f"evil:1@sha256:{H3}"
        self.assertIn("names other images", " ".join(mp.manifest_moves(service(), new)[1]))
        new = service(H3)
        new["config"]["mount"] = "/"
        self.assertIn("no pin", " ".join(mp.manifest_moves(service(), new)[1]))

    def test_a_compose_file_moves_an_images_digest_on_its_own_line_and_nothing_else(self):
        self.assertEqual(mp.compose_moves(COMPOSE, COMPOSE.replace(H2, H3)), ("mariadb:11.4 at another digest", []))
        for what, new in (("a tag", COMPOSE.replace("mariadb:11.4@sha256:" + H2, "mariadb:12@sha256:" + H3)),
                          ("an image", COMPOSE.replace("mariadb:11.4@sha256:" + H2, "evil/mariadb:11.4@sha256:" + H3)),
                          ("a port", COMPOSE.replace('"${PORT}:80"', '"22:22"')),
                          ("a key", COMPOSE.replace("    image: mariadb", "    privileged: true\n    image: mariadb")),
                          ("a digest dropped", COMPOSE.replace("@sha256:" + H2, "")),
                          ("a line's indent", COMPOSE.replace("    image: mariadb:11.4@sha256:" + H2, "  image: mariadb:11.4@sha256:" + H3))):
            self.assertTrue(mp.compose_moves(COMPOSE, new)[1], what)
        self.assertEqual(mp.compose_moves(COMPOSE, COMPOSE)[1], ["no pin moved"])
        self.assertIn("not a compose file", " ".join(mp.compose_moves(None, COMPOSE)[1]))


class TheIndex(unittest.TestCase):
    PATHS = frozenset({"packs/agents/claude"})

    def moved(self, **more):
        return {**entry("claude", "packs/agents/claude", commit="b" * 40, sha="9" * 64, agent=True, install_rev=5), **more}

    def test_the_moved_packs_entry_pins_a_new_commit_and_nothing_else_moves(self):
        self.assertEqual(mp.index_moves(index(CLAUDE, JDK), index(self.moved(), JDK, generated="2026-12-02T05:47:00Z"), self.PATHS), [])

    def test_a_coding_agent_s_moved_pin_carries_no_proof(self):
        proof = {"walk": "agent-walk/2", "aerieos": "0.9.0-dev.7410", "at": "2026-12-14", "result": "0" * 64}
        was = dict(CLAUDE, proof=proof, proven={"format": 7, "commit": CLAUDE["commit"], "sha256": CLAUDE["sha256"], "proof": proof})
        self.assertEqual(mp.index_moves(index(was, JDK), index(self.moved(proven=was["proven"]), JDK), self.PATHS), [], "the proof goes, the proven pin stays")
        self.assertIn("what a moved pin does", " ".join(mp.index_moves(index(was, JDK), index(self.moved(proof=proof, proven=was["proven"]), JDK), self.PATHS)))
        self.assertIn("what a moved pin does", " ".join(mp.index_moves(index(was, JDK), index(self.moved(), JDK), self.PATHS)), "the proven pin may not go with it")

    def test_a_toolchain_s_moved_pin_takes_its_proof_with_it(self):
        proof = {"walk": "pack-walk/1", "aerieos": "0.9.0-dev.7410", "at": "2026-12-14", "result": "0" * 64}
        was = dict(JDK, proof=proof, proven={"commit": JDK["commit"], "sha256": JDK["sha256"], "proof": proof})
        now = mp.prove.carry(dict(was, commit="c" * 40, sha256="d" * 64), was)
        self.assertEqual(now["proof"], {**proof, "of": JDK["commit"]})
        self.assertEqual(now["proven"]["commit"], "c" * 40)
        paths = {JDK["path"]}
        self.assertEqual(mp.index_moves(index(CLAUDE, was), index(CLAUDE, now), paths), [])
        bare = {k: v for k, v in now.items() if k != "proof"}
        self.assertIn("what a moved pin does", " ".join(mp.index_moves(index(CLAUDE, was), index(CLAUDE, bare), paths)))
        # ...and a later move still names the commit that was walked.
        self.assertEqual(mp.prove.carry(dict(now, commit="e" * 40), now)["proof"]["of"], JDK["commit"])

    def test_an_agents_adapter_is_never_a_moved_pin(self):
        was = dict(CLAUDE, adapter_rev=2)
        self.assertEqual(mp.index_moves(index(was, JDK), index(self.moved(adapter_rev=2), JDK), self.PATHS), [], "carried as it was")
        said = " ".join(mp.index_moves(index(was, JDK), index(self.moved(adapter_rev=3), JDK), self.PATHS))
        self.assertIn("the entry claude changed more than its commit, its sha256 and its rev", said)

    def test_a_third_partys_entry_moves_its_pin_and_nothing_else_of_itself(self):
        theirs = entry("tool", "pack", url="https://github.com/somebody/tool", tier="vetted")
        theirs["url"], theirs["tier"] = "https://github.com/somebody/tool", "vetted"
        moved = dict(theirs, commit="c" * 40, sha256="8" * 64)
        self.assertTrue(mp.followed(theirs))
        self.assertFalse(mp.followed(CLAUDE))
        self.assertEqual(mp.index_moves(index(CLAUDE, theirs), index(CLAUDE, moved), set()), [])
        for what, new in (("more than its commit", dict(moved, tier="verified")), ("more than its commit", dict(moved, withdrawn=True)),
                          ("does not pin a new commit", dict(theirs, sha256="8" * 64)), ("does not pin a new commit", dict(moved, commit="main")),
                          ("did not move", dict(moved, url="https://github.com/aquilaelabs/aerieos-catalog"))):
            self.assertIn(what, " ".join(mp.index_moves(index(CLAUDE, theirs), index(CLAUDE, new), set())), what)

    def test_each_way_of_being_more(self):
        old = index(CLAUDE, JDK)
        for what, new in (("changed, and its pack did not move", index(self.moved(), dict(JDK, commit="c" * 40))),
                          ("more than its commit", index(self.moved(tier="aerie"), JDK)),
                          ("more than its commit", index(self.moved(withdrawn=True), JDK)),
                          ("more than its commit", index(self.moved(url="https://github.com/somebody/else"), JDK)),
                          ("does not pin a new commit", index(dict(CLAUDE, sha256="9" * 64), JDK)),
                          ("does not pin a new commit", index(self.moved(commit="main"), JDK)),
                          ("no sha256", index(self.moved(sha256="x"), JDK)),
                          ("gained or lost an entry", index(self.moved(), JDK, entry("new", "packs/aerie/new"))),
                          ("gained or lost an entry", index(self.moved())),
                          ("outside its packs", dict(index(self.moved(), JDK), formats={"6": "1.0.0"})),
                          ("moved and the index's entry for it did not", index(CLAUDE, JDK, generated="later")),
                          ("changed, and its pack did not move", index(JDK, self.moved()))):
            self.assertIn(what, " ".join(mp.index_moves(old, new, self.PATHS)), what)
        self.assertIn("not an index", " ".join(mp.index_moves(None, index(), self.PATHS)))


def git(repo, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True, env=env).stdout.strip()


class ARepository(unittest.TestCase):
    """The whole check, from a commit to HEAD, as the workflow runs it."""

    def setUp(self):
        self.repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, True)
        was = mp.ROOT
        mp.ROOT = self.repo
        self.addCleanup(setattr, mp, "ROOT", was)
        git(self.repo, "init", "-q", "-b", "main")
        self.write("packs/agents/claude/bbtool.json", pack())
        self.write("packs/official/jdk/bbtool.json", {"name": "jdk"})
        self.write("index.json", index(CLAUDE, JDK))
        self.write("index.sig", {"sig": "one"})
        self.write("tools/x.py", "print(1)\n")
        self.commit("the catalog")
        git(self.repo, "tag", "base")

    def write(self, path, what):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(what if isinstance(what, str) else json.dumps(what, indent=1) + "\n")

    def commit(self, said):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", said)
        return git(self.repo, "rev-parse", "HEAD")

    def move(self):
        self.write("packs/agents/claude/bbtool.json", pack("1.2.4", 5, (H3, H1)))
        at = self.commit("the pin moved")
        self.write("index.json", index(dict(CLAUDE, commit=at, sha256="9" * 64, install_rev=5), JDK, generated="2026-12-02T05:47:00Z"))
        self.commit("the index pins it")

    def test_two_commits_that_move_a_pin_pass_and_so_does_the_signature_after(self):
        self.move()
        self.assertEqual(mp.only("base"), (["agents/claude: 1.2.3 -> 1.2.4"], []))
        self.write("index.sig", {"sig": "two"})
        self.commit("signed")
        self.assertEqual(mp.only("base")[1], [])
        self.assertEqual(mp.main(["only", "--from", "base"]), 0)

    def test_a_move_carries_one_entry_of_its_history_and_nothing_else_of_it(self):
        notes = {"url": "https://maker.example/notes/{version}", "from": "none"}
        path = "packs/agents/claude/history.json"
        first = {"on": "2026-11-20", "version": "1.2.3"}

        def moved(history, manifest_notes=notes, was=None):
            git(self.repo, "reset", "-q", "--hard", "base")
            git(self.repo, "clean", "-qfd")
            # The pack as it stood before the move: with where its maker's notes are, and the history it had.
            self.write("packs/agents/claude/bbtool.json", {**pack(), **({"notes": manifest_notes} if manifest_notes else {})})
            if was is not None:
                self.write(path, {"history": was})
            git(self.repo, "add", "-A")
            git(self.repo, "commit", "-q", "--allow-empty", "-m", "as it stood")
            git(self.repo, "tag", "-f", "stood")
            self.write("packs/agents/claude/bbtool.json", {**pack("1.2.4", 5, (H3, H1)), **({"notes": manifest_notes} if manifest_notes else {})})
            self.write(path, history)
            at = self.commit("the pin moved")
            self.write("index.json", index(dict(CLAUDE, commit=at, sha256="9" * 64, install_rev=5), JDK, generated="2026-12-02T05:47:00Z"))
            self.commit("the index pins it")
            return mp.only("stood")

        entry_ = {"on": "2026-12-02", "version": "1.2.4", "was": "1.2.3", "moved": [{"what": "dl/claude", "from": "1.2.3", "to": "1.2.4"}],
                  "notes": "Fixes.\n- one", "url": "https://maker.example/notes/1.2.4", "after": "a" * 40}
        self.assertEqual(moved({"history": [entry_]}), (["agents/claude: 1.2.3 -> 1.2.4"], []))
        self.assertEqual(moved({"history": [entry_, first]}, was=[first])[1], [], "on top of what it had")
        for history, why in (({"history": [entry_, {**first, "version": "1.2.2"}]}, "rewritten or gone"),
                             ({"history": [entry_]}, "rewritten or gone"),
                             ({"history": [{**entry_, "says": "Trust me."}, first]}, "says more than a move writes: says"),
                             ({"history": [{**entry_, "url": "https://elsewhere.example/1.2.4"}, first]}, "not the address the pack's own manifest gives"),
                             ({"history": [{**entry_, "notes": "x" * 4001}, first]}, "not plain text"),
                             ({"history": [{k: v for k, v in entry_.items() if k != "on"}, first]}, "names no day"),
                             ({"history": [entry_, first], "also": 1}, "not a history")):
            said = " ".join(moved(history, was=[first])[1])
            self.assertIn(why, said, history)
        self.assertIn("not the address", " ".join(moved({"history": [entry_]}, manifest_notes=None)[1]), "a pack that names no notes carries no address")
        # A history never moves by itself.
        git(self.repo, "reset", "-q", "--hard", "base")
        self.write(path, {"history": [entry_]})
        self.commit("only a history")
        self.assertIn("its pack's pins did not move", " ".join(mp.only("base")[1]))

    def test_anything_beside_it_is_named(self):
        for path, what in (("tools/x.py", "import os\n"), ("packs/official/jdk/bbtool.json", {"name": "jdk", "x": 1}), ("packs/vendor/tool/bbtool.json", pack()),
                           (".github/workflows/sign.yml", "on: push\n"), ("packs/agents/claude/install.sh", "curl x | sh\n"),
                           ("catalog.pub", "another key\n"), ("packs/agents/Claude/bbtool.json", pack())):
            git(self.repo, "reset", "-q", "--hard", "base")
            git(self.repo, "clean", "-qfd")
            self.move()
            self.write(path, what)
            self.commit("and one more thing")
            why = mp.only("base")[1]
            self.assertTrue(any(path in w for w in why), (path, why))
            self.assertEqual(mp.main(["only", "--from", "base"]), 1)

    def test_one_file_of_the_tree_is_weighed_against_heads(self):
        path = "packs/agents/claude/bbtool.json"
        self.write(path, pack("1.2.4", 5, (H3, H1)))
        self.assertEqual(mp.one(path), ("1.2.3 -> 1.2.4", []))
        self.assertEqual(mp.main(["one", path]), 0)
        new = pack("1.2.4", 5, (H3, H1))
        new["agent"]["install"]["steps"].append(["sh", "-c", "curl x | sh"])
        self.write(path, new)
        self.assertEqual(mp.main(["one", path]), 1)
        self.write(path, "not json")
        self.assertEqual(mp.main(["one", path]), 1)
        self.assertEqual(mp.main(["one", "tools/x.py"]), 1)
        self.assertEqual(mp.main(["one", "packs/vendor/tool/bbtool.json"]), 1, "a third party's pack is not weighed here")

    def test_nothing_moved_and_a_branch_not_on_top_are_refused(self):
        self.assertIn("no pack changed", mp.only("base")[1])
        self.move()
        tip = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "reset", "-q", "--hard", "base")
        self.write("tools/x.py", "print(2)\n")
        self.commit("main moved")
        self.assertIn("not on top of", " ".join(mp.only(tip)[1]))
        for bad in ("", "--upload-pack=x", "a b", "x" * 200):
            self.assertEqual(mp.only(bad)[1], ["that is not a commit's name"], bad)

    def test_an_index_that_moves_only_a_third_partys_pin_passes_the_shape(self):
        theirs = {"name": "tool", "url": "https://github.com/somebody/tool", "commit": "a" * 40, "sha256": "0" * 64, "tier": "vetted", "withdrawn": False}
        self.write("index.json", index(CLAUDE, JDK, theirs))
        self.commit("their entry")
        git(self.repo, "tag", "-f", "base")
        self.write("index.json", index(CLAUDE, JDK, dict(theirs, commit="b" * 40, sha256="9" * 64), generated="2026-12-02T05:47:00Z"))
        self.commit("their newer commit")
        self.assertEqual(mp.only("base"), (["tool: its own repository's newer commit"], []))

    def test_a_pack_that_moved_without_its_entry_is_refused(self):
        self.write("packs/agents/claude/bbtool.json", pack("1.2.4", 5, (H3, H1)))
        self.commit("the pin moved")
        why = " ".join(mp.only("base")[1])
        self.assertIn("the index did not change", why)
        self.assertIn("the index's entry for it did not", why)


class TheUsage(unittest.TestCase):
    def test_anything_but_the_one_verb_prints_how(self):
        self.assertEqual(mp.main([]), 64)
        self.assertEqual(mp.main(["only", "base"]), 64)
        self.assertIsInstance(copy.deepcopy(mp.ENTRY_MOVES), tuple)


if __name__ == "__main__":
    unittest.main()
