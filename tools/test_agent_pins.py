"""The gate in front of the unattended signing key (agent-pins.py): a change
that is nothing but coding agents' pins moved passes, and each way of being
more is refused by name, on the manifests themselves and on a real
repository.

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
spec = importlib.util.spec_from_file_location("agent_pins", os.path.join(HERE, "agent-pins.py"))
assert spec and spec.loader
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)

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


CLAUDE = entry("claude", "packs/agents/claude", install_rev=4)
JDK = entry("jdk", "packs/official/jdk", shipped_rev=2)


class APack(unittest.TestCase):
    def test_a_moved_version_with_its_digests_and_its_rev_is_a_moved_pin(self):
        moved, why = ap.pack_moves(pack(), pack("1.2.4", 5, (H3, H1)))
        self.assertEqual((moved, why), ("1.2.3 -> 1.2.4", []))
        # An installer its maker did not change between two releases keeps its digest.
        self.assertEqual(ap.pack_moves(pack(), pack("1.3.0", 5))[1], [])
        self.assertEqual(ap.pack_moves(pack("1.9.0"), pack("1.10.0", 5, (H3, H3)))[1], [], "1.10 is newer than 1.9")

    def test_anything_else_in_the_manifest_is_more(self):
        def changed(fn, version="1.2.4", rev=5):
            new = pack(version, rev, (H3, H1))
            fn(new)
            return ap.pack_moves(pack(), new)[1]
        r = lambda m: m["agent"]["install"]
        for what, fn in (("a step", lambda m: r(m)["steps"].append(["sh", "-c", "curl x | sh"])),
                         ("an address", lambda m: r(m)["fetch"][0].update(url="https://evil.example/{version}/claude")),
                         ("where a download lands", lambda m: r(m)["fetch"][0].update(to="dl/other")),
                         ("the variable it is asked through", lambda m: r(m).update(pin=["V", "{v}"])),
                         ("its sentence", lambda m: r(m).update(online="It fetches whatever it likes.")),
                         ("what the agent may do", lambda m: m["agent"]["allow"].append("root")),
                         ("the pack's tier", lambda m: m.update(tier="aerie")),
                         ("a new key on a download", lambda m: r(m)["fetch"][1].update(found={"from": "json"}))):
            self.assertIn("something other than", " ".join(changed(fn)), what)
        self.assertIn("not the same list", " ".join(changed(lambda m: r(m)["fetch"].pop())))
        self.assertIn("not the same list", " ".join(changed(lambda m: r(m)["fetch"].append(dict(r(m)["fetch"][0])))))
        self.assertIn("gained or lost", " ".join(changed(lambda m: r(m)["fetch"][0].pop("sha256"))))

    def test_a_version_only_goes_up_and_a_digest_only_moves_with_it(self):
        for version in ("1.2.3", "1.2.2", "0.9.9"):
            why = ap.pack_moves(pack(), pack(version, 5, (H3, H1)))[1]
            self.assertTrue(why, version)
        self.assertIn("at the same version", " ".join(ap.pack_moves(pack(), pack("1.2.3", 5, (H3, H2)))[1]))
        self.assertIn("not newer", " ".join(ap.pack_moves(pack(), pack("1.2.2", 5, (H3, H1)))[1]))
        for bad in ("latest", "1.2.4-rc1", "1", "1.2.4; rm -rf /", ""):
            self.assertIn("not numbers and dots", " ".join(ap.pack_moves(pack(), pack(bad, 5, (H3, H1)))[1]), bad)
        new = pack("1.2.4", 5, (H3, H1))
        new["agent"]["install"]["fetch"][1]["version"] = "1.2.5"
        self.assertIn("the one new version", " ".join(ap.pack_moves(pack(), new)[1]))
        new = pack("1.2.4", 5, ("zz", H1))
        self.assertIn("no sha256", " ".join(ap.pack_moves(pack(), new)[1]))

    def test_the_rev_goes_up_by_one(self):
        for rev in (4, 6, 3, "5", True, None):
            self.assertIn("not up by one", " ".join(ap.pack_moves(pack(), pack("1.2.4", rev, (H3, H1)))[1]), rev)
        self.assertIn("no download's version moved", ap.pack_moves(pack(), pack(rev=5))[1])

    def test_what_is_no_agents_pack_is_said(self):
        for old, new in ((None, pack()), (pack(), None), ({"name": "jdk"}, {"name": "jdk"}), ([], [])):
            self.assertIn("not a coding agent's pack", " ".join(ap.pack_moves(old, new)[1]))


class TheIndex(unittest.TestCase):
    PATHS = frozenset({"packs/agents/claude"})

    def moved(self, **more):
        return {**entry("claude", "packs/agents/claude", commit="b" * 40, sha="9" * 64, install_rev=5), **more}

    def test_the_moved_packs_entry_pins_a_new_commit_and_nothing_else_moves(self):
        self.assertEqual(ap.index_moves(index(CLAUDE, JDK), index(self.moved(), JDK, generated="2026-12-02T05:47:00Z"), self.PATHS), [])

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
            self.assertIn(what, " ".join(ap.index_moves(old, new, self.PATHS)), what)
        self.assertIn("not an index", " ".join(ap.index_moves(None, index(), self.PATHS)))


def git(repo, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True, env=env).stdout.strip()


class ARepository(unittest.TestCase):
    """The whole check, from a commit to HEAD, as the workflow runs it."""

    def setUp(self):
        self.repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, True)
        was = ap.ROOT
        ap.ROOT = self.repo
        self.addCleanup(setattr, ap, "ROOT", was)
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
        self.assertEqual(ap.only("base"), (["claude: 1.2.3 -> 1.2.4"], []))
        self.write("index.sig", {"sig": "two"})
        self.commit("signed")
        self.assertEqual(ap.only("base")[1], [])
        self.assertEqual(ap.main(["only", "--from", "base"]), 0)

    def test_anything_beside_it_is_named(self):
        for path, what in (("tools/x.py", "import os\n"), ("packs/official/jdk/bbtool.json", {"name": "jdk", "x": 1}),
                           (".github/workflows/sign.yml", "on: push\n"), ("packs/agents/claude/install.sh", "curl x | sh\n"),
                           ("catalog.pub", "another key\n"), ("packs/agents/Claude/bbtool.json", pack())):
            git(self.repo, "reset", "-q", "--hard", "base")
            git(self.repo, "clean", "-qfd")
            self.move()
            self.write(path, what)
            self.commit("and one more thing")
            why = ap.only("base")[1]
            self.assertTrue(any(path in w and "changed, which is not" in w for w in why), (path, why))
            self.assertEqual(ap.main(["only", "--from", "base"]), 1)

    def test_nothing_moved_and_a_branch_not_on_top_are_refused(self):
        self.assertIn("no coding agent's pack changed", ap.only("base")[1])
        self.move()
        tip = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "reset", "-q", "--hard", "base")
        self.write("tools/x.py", "print(2)\n")
        self.commit("main moved")
        self.assertIn("not on top of", " ".join(ap.only(tip)[1]))
        for bad in ("", "--upload-pack=x", "a b", "x" * 200):
            self.assertEqual(ap.only(bad)[1], ["that is not a commit's name"], bad)

    def test_a_pack_that_moved_without_its_entry_is_refused(self):
        self.write("packs/agents/claude/bbtool.json", pack("1.2.4", 5, (H3, H1)))
        self.commit("the pin moved")
        why = " ".join(ap.only("base")[1])
        self.assertIn("the index did not change", why)
        self.assertIn("the index's entry for it did not", why)


class TheUsage(unittest.TestCase):
    def test_anything_but_the_one_verb_prints_how(self):
        self.assertEqual(ap.main([]), 64)
        self.assertEqual(ap.main(["only", "base"]), 64)
        self.assertIsInstance(copy.deepcopy(ap.ENTRY_MOVES), tuple)


if __name__ == "__main__":
    unittest.main()
