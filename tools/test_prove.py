"""A walk's result stamps a pin only when it passed and walked that pin's
own pack: python3 -m unittest tools/test_prove.py"""
import datetime
import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prove  # noqa: E402

URL = "https://github.com/aquilaelabs/aerieos-catalog"
FILES = {"bbtool.json": b'{"name": "harrier"}\n', "install.sh": b"true\n", "history.json": b"[]\n"}


def entry(**more):
    return {"name": "harrier", "url": URL, "commit": "a" * 40, "path": "packs/agents/harrier", "sha256": "b" * 64,
            "format": 7, "framework": "7.8", "platforms": ["linux/amd64"], "label": "Harrier", "held": "pinned", "tier": "official", **more}


def result(**more):
    out = {"walk": "agent-walk", "rev": 2, "agent": "harrier", "space": "hello", "at": "2026-12-14T20:00:00.000Z", "aerieos": "0.9.0-dev.7410",
           "ok": True, "steps": [{"name": "start", "ok": True}, {"name": "tree", "ok": True}],
           "pack": {"installed": True, "program": "1.2.3", "url": URL, "commit": "a" * 40, "path": "packs/agents/harrier", "bundled": ""}}
    out.update(more)
    return out


def files(commit, path):
    return dict(FILES)


class Refused(unittest.TestCase):
    def why(self, r, e=None):
        return prove.refused(e or entry(), r, files)

    def test_a_walk_of_the_pin_s_own_commit_proves_it(self):
        self.assertEqual(self.why(result()), "")
        # ...under the name this repository had before, too.
        r = result()
        r["pack"]["url"] = "https://github.com/aquilaelabs/builderbot-catalog"
        self.assertEqual(self.why(r), "")

    def test_a_walk_that_missed_a_step_proves_nothing(self):
        self.assertIn("tree", self.why(result(ok=False, steps=[{"name": "start", "ok": True}, {"name": "tree", "ok": False}])))
        # The verdict alone is not taken: every step is read.
        self.assertIn("did not pass", self.why(result(steps=[{"name": "start", "ok": True}, {"name": "tree", "ok": False}])))
        self.assertIn("did not pass", self.why(result(steps=[])))

    def test_a_walk_of_another_commit_or_another_entry_is_refused(self):
        r = result()
        r["pack"]["commit"] = "c" * 40
        self.assertIn("install the pin on the node", self.why(r))
        self.assertIn("not of harrier", self.why(result(agent="linnet")))
        r = result()
        r["pack"]["installed"] = False
        self.assertIn("installed", self.why(r))

    def test_the_copy_a_release_carries_is_held_to_the_pin_s_folder(self):
        r = result()
        # A release's copy carries no history, and is the pin's folder without it.
        carried = {k: v for k, v in FILES.items() if k != "history.json"}
        r["pack"].update(commit="", url="", path="", bundled=prove.folder_digest(carried))
        self.assertEqual(self.why(r), "")
        r["pack"]["bundled"] = prove.folder_digest({**FILES, "bbtool.json": b'{"name": "harrier", "more": 1}\n'})
        self.assertIn("the two differ", self.why(r))
        self.assertIn("not kept in this repository", self.why(r, entry(url="https://github.com/someone/else")))

    def test_an_older_walk_s_result_names_no_pack_and_is_refused(self):
        self.assertIn("walk it again", self.why(result(rev=1)))
        self.assertIn("names no walk", self.why(result(walk="by-hand")))

    def test_the_folder_s_digest_is_the_one_aerieos_keeps(self):
        # toolpacks.keep_bundled: files in path order, name, NUL, bytes, NUL.
        seen = hashlib.sha256()
        for rel in ("bbtool.json", "history.json", "install.sh"):
            seen.update(rel.encode() + b"\0" + FILES[rel] + b"\0")
        self.assertEqual(prove.folder_digest(FILES), seen.hexdigest())
        nested = {"b.txt": b"1", "a/z.txt": b"2", "a.txt": b"3"}
        self.assertEqual([*sorted(nested, key=prove.pathlib.PurePosixPath)], ["a/z.txt", "a.txt", "b.txt"])


class Packs(unittest.TestCase):
    """A toolchain's walk is held to its pin by what the copy on the node
    was installed from."""
    MANIFEST = json.dumps({"name": "kite", "install": {"fetch": [{"platform": "linux/amd64", "sha256": "5" * 64, "version": "3.2.1"}]}}).encode()

    def files(self, commit, path):
        return {"bbtool.json": self.MANIFEST, "history.json": b"[]\n"}

    def walked(self, **pack):
        return {"walk": "pack-walk", "rev": 1, "agent": "kite", "at": "2026-12-14T23:00:00.000Z", "aerieos": "0.9.0-dev.7414", "ok": True,
                "steps": [{"name": "installed", "ok": True}, {"name": "use", "ok": True}],
                "pack": {"kind": "toolchain", "installed": True, "program": "3.2.1", "url": "", "commit": "5" * 64, "path": "", **pack}}

    def why(self, r, **more):
        return prove.refused(entry(name="kite", path="packs/official/kite", **more), r, self.files)

    def test_a_copy_installed_from_the_download_the_pin_holds_proves_it(self):
        self.assertEqual(self.why(self.walked()), "")
        self.assertEqual(self.why(self.walked(commit="a" * 40)), "", "or fetched at the pin's own commit")

    def test_a_download_named_for_each_platform_is_the_pin_s(self):
        each = json.dumps({"name": "kite", "shipped": {"source": {"checksum": {"sha256": {"linux/amd64": "7" * 64, "linux/arm64": "8" * 64}}}}}).encode()
        files = lambda commit, path: {"bbtool.json": each}  # noqa: E731
        e = entry(name="kite", path="packs/official/kite")
        self.assertEqual(prove.refused(e, self.walked(commit="8" * 64), files), "")
        self.assertIn("another download", prove.refused(e, self.walked(commit="5" * 64), files))

    def test_a_digest_read_from_a_signed_file_is_held_by_the_version(self):
        signed = json.dumps({"name": "kite", "shipped": {"source": {"checksum": {"from": "file", "signed": {"keys": "kite.asc"}, "version": "3.2.1"}}}}).encode()
        files = lambda commit, path: {"bbtool.json": signed}  # noqa: E731
        e = entry(name="kite", path="packs/official/kite")
        self.assertEqual(prove.refused(e, self.walked(commit="9" * 64), files), "")
        self.assertIn("another download", prove.refused(e, self.walked(commit="9" * 64, program="3.2.0"), files))

    def test_a_copy_from_another_download_is_refused(self):
        self.assertIn("another download than this pin holds", self.why(self.walked(commit="6" * 64)))

    def test_one_its_maker_s_installer_fetches_is_held_to_the_manifest_s_version(self):
        self.assertEqual(self.why(self.walked(commit=""), held="installer"), "")
        self.assertIn("is not one this pin's manifest names", self.why(self.walked(commit="", program="9.9"), held="installer"))
        self.assertEqual(self.why(self.walked(commit="")), "", "as one held by a signature is: the version its manifest names")
        self.assertIn("does not say what the copy", self.why(self.walked(commit="", program="9.9")), "and no other version")

    def test_a_kit_s_part_is_walked_under_its_name_on_a_node(self):
        r = self.walked()
        r["agent"] = "kite:tail"
        self.assertEqual(prove.refused(entry(name="kite-tail", path="packs/official/kite-tail"), r, self.files), "")

    def test_a_docker_app_is_held_to_the_commit_it_was_kept_at(self):
        r = {"walk": "app-walk", "rev": 1, "agent": "kite", "at": "2026-12-15T01:00:00.000Z", "aerieos": "0.9.0-dev.7420", "ok": True,
             "steps": [{"name": n, "ok": True} for n in ("listed", "kept", "created", "built", "answers", "removed")],
             "pack": {"kind": "app", "installed": True, "url": prove.SELF[0], "commit": "a" * 40, "path": "packs/apps/kite"}}
        e = entry(name="kite", path="packs/apps/kite", kind="app")
        self.assertEqual(prove.refused(e, r, self.files), "")
        r["pack"]["commit"] = "b" * 40
        self.assertIn("install the pin on the node and walk that", prove.refused(e, r, self.files))

    def test_a_walk_whose_use_failed_proves_nothing(self):
        r = self.walked()
        r["steps"][1]["ok"] = False
        self.assertIn("use", self.why(r))


class Stamped(unittest.TestCase):
    def test_a_stamp_writes_the_proof_the_proven_pin_and_the_index_s_word(self):
        text = prove.kept_text(result())
        index = {"version": 1, "packs": [entry(older=[{"format": 6, "commit": "d" * 40}]), {"name": "linnet"}]}
        new, proof, why = prove.stamp(index, "harrier", result(), today=datetime.date(2026, 12, 14), files=files)
        self.assertEqual(why, "")
        self.assertEqual(proof, {"walk": "agent-walk/2", "aerieos": "0.9.0-dev.7410", "at": "2026-12-14", "result": hashlib.sha256(text).hexdigest()})
        e = new["packs"][0]
        self.assertEqual(e["proof"], proof)
        self.assertEqual(e["proven"], {"format": 7, "framework": "7.8", "commit": "a" * 40, "sha256": "b" * 64,
                                       "platforms": ["linux/amd64"], "label": "Harrier", "held": "pinned", "proof": proof})
        self.assertIs(new["proofs"], True)
        self.assertNotIn("proof", new["packs"][1])

    def test_a_kept_proof_holds_the_verdicts_and_nothing_the_walk_saw(self):
        raw = result(space="hello", ended=[[1, {"ok": True}]])
        raw["steps"][1]["saw"] = {"said": "/workspace/.worktrees/hello/u_0a1b2c3d-harrier-2", "tail": ["ann@example.org"]}
        raw["pack"]["node"] = "somebody's-machine"
        text = prove.kept_text(raw).decode()
        for private in ("u_0a1b2c3d", "ann@example.org", "somebody's-machine", "hello"):
            self.assertNotIn(private, text)
        self.assertEqual(prove.refused(entry(), json.loads(text), files), "", "it proves what the whole result proved")

    def test_a_refused_result_stamps_nothing(self):
        index = {"packs": [entry()]}
        new, proof, why = prove.stamp(index, "harrier", result(ok=False), files=files)
        self.assertIsNone(new)
        self.assertIn("harrier: the walk did not pass", why)
        self.assertNotIn("proofs", index)
        self.assertIn("lists no kestrel", prove.stamp(index, "kestrel", result(), files=files)[2])


class Held(unittest.TestCase):
    def setUp(self):
        self.text = prove.kept_text(result())
        self.index, self.proof, why = prove.stamp({"packs": [entry()]}, "harrier", result(), files=files)
        self.assertEqual(why, "")

    def held(self, index=None, before=None, kept=None):
        kept = {("harrier", "a" * 40): self.text} if kept is None else kept
        return prove.held(index or self.index, before, read=lambda n, c: kept.get((n, c)), files=files)

    def test_a_stamped_index_holds(self):
        self.assertEqual(self.held(), [])
        self.assertEqual(self.held({"packs": [entry()]}), [], "an index with no proof says nothing of them")

    def test_a_proof_without_its_result_or_with_another_is_refused(self):
        self.assertTrue(any("is not kept" in e for e in self.held(kept={})))
        self.assertTrue(any("not the one its proof names" in e for e in self.held(kept={("harrier", "a" * 40): b"{}"})))

    def test_a_moved_pin_of_anything_but_an_agent_holds_by_the_walk_it_names(self):
        moved = json.loads(json.dumps(self.index))
        was = dict(moved["packs"][0])
        moved["packs"][0] = prove.carry(dict(was, commit="c" * 40, sha256="d" * 64), was)
        self.assertEqual(moved["packs"][0]["proof"]["of"], "a" * 40)
        self.assertEqual(self.held(moved, before=self.index), [])
        # A coding agent's never does: a proof of another commit on it is refused.
        moved["packs"][0]["agent"] = True
        self.assertTrue(any("proven by a walk of itself" in e for e in self.held(moved)))
        self.assertNotIn("proof", prove.carry(dict(was, agent=True, commit="c" * 40), dict(was, agent=True)))

    def test_a_pin_that_moved_keeps_its_proven_pin_and_no_proof(self):
        moved = json.loads(json.dumps(self.index))
        moved["packs"][0].update(commit="c" * 40, sha256="d" * 64)
        self.assertTrue(any("unproven until it is walked" in e for e in self.held(moved)), "the proof left on the moved pin")
        del moved["packs"][0]["proof"]
        self.assertEqual(self.held(moved), [], "the proven pin stays, held to its own result")
        # ...and the proven pin may not be dropped.
        del moved["packs"][0]["proven"]
        self.assertTrue(any("names no proven pin now" in e for e in self.held(moved, before=self.index)))

    def test_proofs_are_said_on_the_index(self):
        quiet = json.loads(json.dumps(self.index))
        del quiet["proofs"]
        self.assertTrue(any("does not say so" in e for e in self.held(quiet)))

    def test_a_kept_result_that_did_not_pass_proves_nothing(self):
        text = prove.kept_text(result(ok=False))
        index = json.loads(json.dumps(self.index))
        for pin in (index["packs"][0], index["packs"][0]["proven"]):
            pin["proof"]["result"] = prove.hashlib.sha256(text).hexdigest()
        self.assertTrue(any("does not prove it" in e for e in self.held(index, kept={("harrier", "a" * 40): text})))


class Pointed(unittest.TestCase):
    def test_the_catalog_read_is_the_one_named_and_this_one_otherwise(self):
        # The sign workflow runs main's copy over the branch it signs: the
        # pins' folders and the kept results are that branch's.
        import subprocess
        tools = os.path.dirname(os.path.abspath(__file__))
        ask = "import prove; print(prove.ROOT); print(prove.PROOFS)"
        env = {k: v for k, v in os.environ.items() if k != "CATALOG_ROOT"}
        own = subprocess.run([sys.executable, "-c", ask], cwd=tools, env=env, capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(own, [os.path.dirname(tools), os.path.join(os.path.dirname(tools), "proofs")])
        named = subprocess.run([sys.executable, "-c", ask], cwd=tools, env={**env, "CATALOG_ROOT": "/somewhere/else"},
                               capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(named, ["/somewhere/else", "/somewhere/else/proofs"])


if __name__ == "__main__":
    unittest.main()
