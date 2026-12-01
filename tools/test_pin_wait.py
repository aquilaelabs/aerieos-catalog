"""The waiting period (pin-wait.py): a newer pin moves by itself only once it
has been the newest for its kind's days by the catalog's own count, a newer
one meanwhile starts the wait again, one that never settles is left for a
person, and what is not moved is put back as it was.

    python3 -m unittest discover -s tools -p 'test_*.py'
"""
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pin_wait", os.path.join(HERE, "pin-wait.py"))
assert spec and spec.loader
pw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pw)

WAIT = {"agents": 1, "apps": 3, "official": 3, "services": 3, "aerie": 3, "longest": 14}
A, T = "packs/agents/claude/bbtool.json", "packs/official/jdk/bbtool.json"


class Weighed(unittest.TestCase):
    def test_mains_own_waits_are_read_and_a_coding_agent_waits_least(self):
        w = pw.waits()
        self.assertEqual(sorted(w), ["aerie", "agents", "apps", "longest", "official", "services", "third-party"])
        self.assertLess(w["agents"], w["apps"])
        self.assertGreater(w["longest"], max(v for k, v in w.items() if k != "longest"))

    def test_a_pin_moves_once_it_has_waited_its_kinds_days(self):
        seen, said = pw.weigh({}, "2026-12-01", [A, T], lambda f: "one", WAIT)
        self.assertEqual({f: v for f, (v, _) in said.items()}, {A: "wait", T: "wait"})
        self.assertIn("1 more day(s)", said[A][1])
        self.assertIn("3 more day(s)", said[T][1])
        seen, said = pw.weigh(seen, "2026-12-02", [A, T], lambda f: "one", WAIT)
        self.assertEqual({f: v for f, (v, _) in said.items()}, {A: "move", T: "wait"})
        seen, said = pw.weigh(seen, "2026-12-04", [T], lambda f: "one", WAIT)
        self.assertEqual(said[T][0], "move")
        self.assertNotIn(A, seen, "what no longer moves is forgotten")

    def test_a_newer_one_meanwhile_starts_the_wait_again(self):
        seen, _ = pw.weigh({}, "2026-12-01", [T], lambda f: "one", WAIT)
        seen, said = pw.weigh(seen, "2026-12-03", [T], lambda f: "two", WAIT)
        self.assertEqual((said[T][0], seen[T]["since"], seen[T]["first"]), ("wait", "2026-12-03", "2026-12-01"))
        seen, said = pw.weigh(seen, "2026-12-06", [T], lambda f: "two", WAIT)
        self.assertEqual(said[T][0], "move")

    def test_one_that_never_settles_is_left_for_a_person(self):
        seen = {}
        for day in range(1, 17):
            seen, said = pw.weigh(seen, f"2026-12-{day:02d}", [T], lambda f, d=day: f"digest {d}", WAIT)
        self.assertEqual(said[T][0], "hold")
        self.assertIn("kept changing since 2026-12-01", said[T][1])

    def test_what_is_recorded_of_a_third_partys_entry_is_kept_through_a_weighing(self):
        seen = {"entry:tool": {"sha256": "c" * 40, "since": "2026-12-01", "first": "2026-12-01"}}
        now, _ = pw.weigh(seen, "2026-12-02", [T], lambda f: "one", WAIT)
        self.assertEqual(now["entry:tool"], seen["entry:tool"])
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        self.assertEqual(pw.entry(d, "2026-12-01", "tool", "c" * 40)[0], "wait")
        self.assertEqual(pw.entry(d, "2026-12-04", "tool", "c" * 40)[0], "move")
        self.assertEqual(pw.entry(d, "2026-12-05", "tool", "d" * 40)[0], "wait", "a newer commit starts again")
        self.assertEqual(pw.entry(d, "2026-12-05", "../x", "d" * 40)[0], "hold")
        self.assertEqual(pw.entry(d, "2026-12-06", "tool", ""), ("none", ""))
        self.assertEqual(pw._load(d), {})

    def test_a_record_that_is_not_one_is_read_as_none(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        for text in ("not json", "[]", json.dumps({"../../etc/passwd": {"since": "2026-12-01", "first": "2026-12-01", "sha256": "x"},
                                                   T: {"since": "yesterday", "first": "2026-12-01"}})):
            with open(os.path.join(d, "seen.json"), "w") as f:
                f.write(text)
            self.assertEqual(pw._load(d), {})


def git(repo, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True, env=env).stdout


class InATree(unittest.TestCase):
    def setUp(self):
        self.repo, self.seen = tempfile.mkdtemp(), tempfile.mkdtemp()
        for d in (self.repo, self.seen):
            self.addCleanup(shutil.rmtree, d, True)
        was = pw.ROOT
        pw.ROOT = self.repo
        self.addCleanup(setattr, pw, "ROOT", was)
        git(self.repo, "init", "-q", "-b", "main")
        for f in (A, T, "packs/vendor/tool/bbtool.json", "tools/x.py"):
            self.write(f, "as it was\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "the catalog")

    def write(self, path, text):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)

    def read(self, path):
        with open(os.path.join(self.repo, path)) as f:
            return f.read()

    def test_what_has_not_waited_is_put_back_and_what_has_stays_moved(self):
        for f in (A, T, "packs/vendor/tool/bbtool.json"):
            self.write(f, "moved\n")
        self.assertEqual(pw.moved_files(), [A, T], "a third party's pack is not this job's")
        self.assertEqual(pw.main(["weigh", self.seen, "2026-12-01"]), 0)
        self.assertEqual((self.read(A), self.read(T)), ("as it was\n", "as it was\n"))
        for f in (A, T):
            self.write(f, "moved\n")
        self.assertEqual(pw.main(["weigh", self.seen, "2026-12-02"]), 0)
        self.assertEqual((self.read(A), self.read(T)), ("moved\n", "as it was\n"))
        with open(os.path.join(self.seen, "held.txt")) as f:
            self.assertEqual(f.read(), "", "waiting is not a person's to answer")

    def test_a_pack_left_for_a_person_is_put_back_and_named_with_why(self):
        self.write(A, "moved\n")
        self.assertEqual(pw.main(["hold", self.seen, "packs/agents/claude", "its", "image", "has more serious findings\x1b[2J"]), 0)
        self.assertEqual(self.read(A), "as it was\n")
        with open(os.path.join(self.seen, "held.txt")) as f:
            self.assertEqual(f.read(), "packs/agents/claude its image has more serious findings?[2J\n")
        for bad in (["hold", self.seen, "../etc", "x"], ["hold", self.seen, "packs/agents/claude"], ["weigh", self.seen, "today"], []):
            self.assertEqual(pw.main(bad), 64, bad)


if __name__ == "__main__":
    unittest.main()
