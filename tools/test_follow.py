"""A third party's pack followed where its own repository moved (follow.py),
against real repositories on disk: a moved pin in a marked entry is moved,
anything more or an unmarked entry is asked of a maintainer, and what the
signing run is handed is asked of the repository again.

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
spec = importlib.util.spec_from_file_location("follow", os.path.join(HERE, "follow.py"))
assert spec and spec.loader
fo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fo)

H1, H2 = "1" * 64, "2" * 64


def manifest(version="1.0.0", sha=H1, steps=None):
    return {"name": "tool", "format": 5, "tier": "vetted",
            "install": {"fetch": [{"url": "https://maker.example/{version}/tool.tgz", "to": "dl/tool.tgz", "version": version, "sha256": sha}],
                        "steps": steps or [["tar", "-xzf", "{dir}/dl/tool.tgz"]]}}


class Followed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        was = fo.LOCAL
        fo.LOCAL = True
        self.addCleanup(setattr, fo, "LOCAL", was)
        self.repo = os.path.join(self.tmp, "their-pack")
        os.mkdir(self.repo)
        self.git("init", "-q", "-b", "main")
        self.write("pack/bbtool.json", manifest())
        self.write("README.md", "a tool\n")
        self.one = self.commit("the pack")
        self.entry = {"name": "tool", "url": "file://" + self.repo, "commit": self.one, "path": "pack", "sha256": "0" * 64, "tier": "vetted",
                      "withdrawn": False, "about": "a tool"}
        self.ours = {"name": "jdk", "url": fo.SELF[0], "commit": "a" * 40, "path": "packs/official/jdk", "sha256": "0" * 64, "tier": "official"}

    def git(self, *args):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
        return subprocess.run(["git", "-C", self.repo, *args], capture_output=True, text=True, check=True, env=env).stdout.strip()

    def write(self, path, what):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(what if isinstance(what, str) else json.dumps(what, indent=1) + "\n")

    def commit(self, said):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", said)
        return self.git("rev-parse", "HEAD")

    def index(self):
        return {"version": 1, "packs": [copy.deepcopy(self.ours), copy.deepcopy(self.entry)]}

    def test_a_branch_where_it_was_and_a_change_outside_the_pack_are_nothing(self):
        self.assertEqual(fo.look(self.index(), {"tool"}), [("tool", "none", "its branch is at the commit pinned")])
        self.write("README.md", "a tool, said better\n")
        self.commit("the readme")
        self.assertEqual(fo.look(self.index(), {"tool"}), [("tool", "none", "nothing of the pack changed")])

    def test_a_moved_pin_in_a_marked_entry_is_moved_and_pinned_to_the_new_archive(self):
        self.write("pack/bbtool.json", manifest("1.1.0", H2))
        two = self.commit("1.1.0")
        index = self.index()
        self.assertEqual(fo.look(index, {"tool"}, write=True), [("tool", "move", "1.0.0 -> 1.1.0")])
        moved = index["packs"][1]
        tar = subprocess.run(["git", "-C", self.repo, "archive", "--format=tar", two, "pack"], capture_output=True, check=True).stdout
        self.assertEqual((moved["commit"], moved["sha256"]), (two, __import__("hashlib").sha256(tar).hexdigest()))
        self.assertEqual({k: v for k, v in moved.items() if k not in ("commit", "sha256")},
                         {k: v for k, v in self.entry.items() if k not in ("commit", "sha256")}, "nothing else of the entry")
        self.assertEqual(index["packs"][0], self.ours, "and nothing of Aerie's own")
        # What the signing run is handed is asked of the repository again.
        self.assertEqual(fo.held(self.index(), index, {"tool"}), [])
        self.assertIn("no maintainer marked it", " ".join(fo.held(self.index(), index, set())))
        other = copy.deepcopy(index)
        other["packs"][1]["commit"] = self.one[::-1]
        self.assertIn("its branch's moved pin is at", " ".join(fo.held(self.index(), other, {"tool"})))
        more = copy.deepcopy(index)
        more["packs"][1]["tier"] = "verified"
        self.assertIn("more than its commit and its sha256", " ".join(fo.held(self.index(), more, {"tool"})))

    def test_a_coding_agent_s_moved_pin_loses_its_proof_and_keeps_its_proven_pin(self):
        self.write("pack/bbtool.json", manifest("1.1.0", H2))
        self.commit("1.1.0")
        proof = {"walk": "agent-walk/2", "aerieos": "0.9.0-dev.7410", "at": "2026-12-14", "result": "0" * 64}
        was = self.index()
        was["packs"][1].update(agent=True, proof=proof, proven={"format": 7, "commit": self.one, "sha256": "1" * 64, "proof": proof})
        index = copy.deepcopy(was)
        self.assertEqual(fo.look(index, {"tool"}, write=True)[0][:2], ("tool", "move"))
        self.assertNotIn("proof", index["packs"][1])
        self.assertEqual(index["packs"][1]["proven"]["commit"], self.one)
        self.assertEqual(fo.held(was, index, {"tool"}), [])
        # A proof on the moved pin is more than a move.
        kept = copy.deepcopy(index)
        kept["packs"][1]["proof"] = proof
        self.assertIn("more than its commit and its sha256", " ".join(fo.held(was, kept, {"tool"})))

    def test_a_moved_pin_of_anything_but_an_agent_takes_its_proof_with_it(self):
        self.write("pack/bbtool.json", manifest("1.1.0", H2))
        self.commit("1.1.0")
        proof = {"walk": "pack-walk/1", "aerieos": "0.9.0-dev.7410", "at": "2026-12-14", "result": "0" * 64}
        was = self.index()
        was["packs"][1].pop("agent", None)
        was["packs"][1].update(proof=proof, proven={"format": 7, "commit": self.one, "sha256": "1" * 64, "proof": proof})
        index = copy.deepcopy(was)
        self.assertEqual(fo.look(index, {"tool"}, write=True)[0][:2], ("tool", "move"))
        self.assertEqual(index["packs"][1]["proof"], {**proof, "of": self.one})
        self.assertEqual(index["packs"][1]["proven"]["commit"], index["packs"][1]["commit"])
        self.assertEqual(fo.held(was, index, {"tool"}), [])

    def test_a_marked_entrys_moved_pin_waits_its_days_before_it_is_moved(self):
        self.write("pack/bbtool.json", manifest("1.1.0", H2))
        two = self.commit("1.1.0")
        seen = os.path.join(self.tmp, "seen")
        index = self.index()
        rows = fo.look(index, {"tool"}, write=True, waited=fo._waiting(seen, "2026-12-01"))
        self.assertEqual(rows[0][:2], ("tool", "wait"))
        self.assertIn("3 more day(s)", rows[0][2])
        self.assertEqual(index["packs"][1]["commit"], self.one)
        rows = fo.look(index, {"tool"}, write=True, waited=fo._waiting(seen, "2026-12-04"))
        self.assertEqual((rows[0][1], index["packs"][1]["commit"]), ("move", two))
        with open(os.path.join(seen, "seen.json")) as f:
            self.assertEqual(json.load(f)["entry:tool"]["sha256"], two)
        # Once the index holds it there is nothing to follow, and the day is forgotten.
        self.entry = index["packs"][1]
        fo.look(self.index(), {"tool"}, waited=fo._waiting(seen, "2026-12-05"))
        with open(os.path.join(seen, "seen.json")) as f:
            self.assertEqual(json.load(f), {})

    def test_an_unmarked_entry_and_a_change_that_is_more_are_asked_of_a_maintainer(self):
        self.write("pack/bbtool.json", manifest("1.1.0", H2))
        self.commit("1.1.0")
        index = self.index()
        rows = fo.look(index, set(), write=True)
        self.assertEqual(rows[0][:2], ("tool", "ask"))
        self.assertIn("no maintainer marked it", rows[0][2])
        self.assertEqual(index["packs"][1]["commit"], self.one, "the moved pins job writes no ask")
        asked = self.index()
        fo.look(asked, set(), write=True, asks=True)
        self.assertNotEqual(asked["packs"][1]["commit"], self.one, "the pins job's proposal does")
        # A step, or a file beside the manifest: more than a pin, marked or not.
        for what, change in (("a step", lambda: self.write("pack/bbtool.json", manifest("1.2.0", H2, [["sh", "-c", "curl x | sh"]]))),
                             ("a script", lambda: self.write("pack/install.sh", "curl x | sh\n"))):
            change()
            self.commit(what)
            index = self.index()
            rows = fo.look(index, {"tool"}, write=True)
            self.assertEqual(rows[0][:2], ("tool", "ask"), what)
            self.assertEqual(index["packs"][1]["commit"], self.one, what)
            moved = self.index()
            fo.look(moved, {"tool"}, write=True, asks=True)
            self.assertTrue(fo.held(self.index(), moved, {"tool"}), f"{what}: never signed by itself")

    def test_a_branch_that_lost_the_pinned_commit_is_a_persons(self):
        self.git("checkout", "-q", "--orphan", "fresh")
        self.write("pack/bbtool.json", manifest("9.9.9", H2))
        self.commit("history written again")
        self.git("branch", "-M", "main")
        rows = fo.look(self.index(), {"tool"})
        self.assertEqual(rows[0][:2], ("tool", "ask"))
        self.assertIn("no longer holds the commit pinned", rows[0][2])

    def test_only_a_third_partys_entry_in_a_repository_of_its_own_is_followed(self):
        self.assertFalse(fo.theirs(self.ours))
        self.assertFalse(fo.theirs({"tier": "vetted", "url": fo.SELF[0], "path": "packs/x"}), "one kept in this repository moves by a branch here")
        self.assertFalse(fo.theirs({"tier": "aerie", "url": "https://github.com/other/x"}))
        self.assertTrue(fo.theirs(self.entry))
        fo.LOCAL = False
        self.assertEqual(fo.look(self.index(), {"tool"})[0][1], "none", "a run follows https alone")
        for bad in ({"url": "https://x.example/a/b; rm", "commit": self.one}, {"url": "https://github.com/a/b", "commit": "main"},
                    {"url": "https://github.com/a/b", "commit": self.one, "path": "../x"}):
            self.assertEqual(fo.weigh({**self.entry, **bad}, os.path.join(self.tmp, "never"))[0], "none", bad)

    def test_the_marks_are_mains_own_and_empty_until_a_maintainer_sets_one(self):
        self.assertEqual(fo.follows(), set())
        self.assertEqual(fo.main([]), 64)
        self.assertEqual(fo.main(["held", "--from", "--upload-pack=x"]), 64)


if __name__ == "__main__":
    unittest.main()
