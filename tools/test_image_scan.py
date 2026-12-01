"""What the moved pins workflow asks of an image before it signs its new
digest (image-scan.py): which images moved, whether the newer one is worse
by the scanner's own report, and whose attestation it must carry.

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
spec = importlib.util.spec_from_file_location("image_scan", os.path.join(HERE, "image-scan.py"))
assert spec and spec.loader
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

H1, H2, H3 = "1" * 64, "2" * 64, "3" * 64


def report(*found):
    """A Trivy report: (severity, id, package, fixed version) each."""
    return {"Results": [{"Target": "image", "Vulnerabilities": [
        {"Severity": s, "VulnerabilityID": i, "PkgName": p, "FixedVersion": fix} for s, i, p, fix in found]}]}


class Worse(unittest.TestCase):
    OLD = report(("CRITICAL", "CVE-1", "openssl", "3.1"), ("HIGH", "CVE-2", "zlib", "1.3"), ("HIGH", "CVE-3", "curl", ""),
                 ("MEDIUM", "CVE-4", "bash", "5.3"))

    def test_only_serious_findings_a_fix_exists_for_are_counted_each_once(self):
        twice = {"Results": self.OLD["Results"] * 2}
        self.assertEqual(sc.serious(twice), {"CRITICAL": 1, "HIGH": 1})
        for nothing in ({}, {"Results": None}, {"Results": [{"Vulnerabilities": None}]}, [], None):
            self.assertEqual(sc.serious(nothing), {"CRITICAL": 0, "HIGH": 0})

    def test_the_same_or_fewer_is_not_worse_and_more_is(self):
        self.assertEqual(sc.worse(self.OLD, self.OLD)[0], False)
        self.assertEqual(sc.worse(self.OLD, report())[0], False)
        self.assertEqual(sc.worse(self.OLD, report(("HIGH", "CVE-9", "zlib", "1.4"), ("HIGH", "CVE-8", "zlib", "1.4")))[0], False,
                         "a critical one fixed and a high one more is no worse in all")
        bad, said = sc.worse(self.OLD, report(("CRITICAL", "CVE-1", "openssl", "3.1"), ("CRITICAL", "CVE-7", "glibc", "2.40")))
        self.assertTrue(bad)
        self.assertIn("critical 1 -> 2", said)
        self.assertTrue(sc.worse(self.OLD, report(("CRITICAL", "CVE-1", "openssl", "3.1"), ("HIGH", "CVE-2", "zlib", "1.3"),
                                                  ("HIGH", "CVE-5", "tar", "1.36")))[0], "one more in all")

    def test_a_report_that_cannot_be_read_is_never_judged_better(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        good, broken = os.path.join(d, "a.json"), os.path.join(d, "b.json")
        with open(good, "w") as f:
            json.dump(report(), f)
        with open(broken, "w") as f:
            f.write("the scanner said nothing")
        self.assertEqual(sc.main(["worse", good, good]), 0)
        self.assertEqual(sc.main(["worse", good, broken]), 1)
        self.assertEqual(sc.main(["worse", good, os.path.join(d, "none.json")]), 1)
        self.assertEqual(sc.main(["worse", good]), 64)


class Moved(unittest.TestCase):
    def test_an_images_two_digests_are_read_from_a_manifest_and_a_compose_file(self):
        old = {"images": {"nginx": f"nginx:1.31-alpine@sha256:{H1}", "db": f"postgres:16@sha256:{H2}"}, "shipped": {"images": {"x": "not an image"}}}
        new = {"images": {"nginx": f"nginx:1.31-alpine@sha256:{H3}", "db": f"postgres:16@sha256:{H2}"}, "shipped": {"images": {"x": "not an image"}}}
        self.assertEqual(sc.pairs(old, new, False), [(f"nginx:1.31-alpine@sha256:{H1}", f"nginx:1.31-alpine@sha256:{H3}")])
        a = f"services:\n  db:\n    image: mariadb:11.4@sha256:{H1}\n  app:\n    image: nextcloud:30@sha256:{H2}\n"
        self.assertEqual(sc.pairs(a, a.replace(H1, H3), True), [(f"mariadb:11.4@sha256:{H1}", f"mariadb:11.4@sha256:{H3}")])
        self.assertEqual(sc.pairs(a, a, True), [])
        self.assertEqual(sc.pairs(None, None, False), [])

    def test_the_tree_against_head_and_head_against_a_commit(self):
        repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, repo, True)
        was = sc.ROOT
        sc.ROOT = repo
        self.addCleanup(setattr, sc, "ROOT", was)
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
        git = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, check=True, env=env)

        def write(path, what):
            os.makedirs(os.path.dirname(os.path.join(repo, path)), exist_ok=True)
            with open(os.path.join(repo, path), "w") as f:
                f.write(what if isinstance(what, str) else json.dumps(what))
        git("init", "-q", "-b", "main")
        write("packs/services/nginx/bbtool.json", {"images": {"nginx": f"nginx:1.31@sha256:{H1}"}})
        write("packs/apps/nextcloud/compose.yml", f"services:\n  db:\n    image: mariadb:11.4@sha256:{H1}\n")
        write("packs/vendor/x/bbtool.json", {"images": {"x": f"x:1@sha256:{H1}"}})
        git("add", "-A")
        git("commit", "-q", "-m", "one")
        write("packs/services/nginx/bbtool.json", {"images": {"nginx": f"nginx:1.31@sha256:{H3}"}})
        write("packs/apps/nextcloud/compose.yml", f"services:\n  db:\n    image: mariadb:11.4@sha256:{H2}\n")
        write("packs/vendor/x/bbtool.json", {"images": {"x": f"x:1@sha256:{H3}"}})
        want = [("packs/apps/nextcloud", f"mariadb:11.4@sha256:{H1}", f"mariadb:11.4@sha256:{H2}"),
                ("packs/services/nginx", f"nginx:1.31@sha256:{H1}", f"nginx:1.31@sha256:{H3}")]
        self.assertEqual(sc.moved(), want, "a third party's pack is not this job's")
        git("add", "-A")
        git("commit", "-q", "-m", "two")
        self.assertEqual(sc.moved(), [])
        self.assertEqual(sc.moved("HEAD~1"), want)


class Makers(unittest.TestCase):
    def test_an_images_repository_is_its_name_without_tag_or_digest(self):
        for ref, repo in ((f"nginx:1.31-alpine@sha256:{H1}", "nginx"), (f"ghcr.io/berriai/litellm:main-stable@sha256:{H1}", "ghcr.io/berriai/litellm"),
                          (f"localhost:5000/team/app:1@sha256:{H1}", "localhost:5000/team/app"), (f"lscr.io/linuxserver/sonarr@sha256:{H1}", "lscr.io/linuxserver/sonarr")):
            self.assertEqual(sc.repository(ref), repo)

    def test_the_table_is_mains_own_and_names_an_owner_or_nothing(self):
        self.assertEqual(sc.makers(), {}, "no maker is named until one is known to attest its builds")
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.mkdir(os.path.join(d, "tools"))
        was = sc.HERE
        sc.HERE = os.path.join(d, "tools")
        self.addCleanup(setattr, sc, "HERE", was)
        with open(os.path.join(d, "makers.json"), "w") as f:
            json.dump({"images": {"GHCR.io/Owner/App": {"attested_by": "Owner"}, "x": {"attested_by": "a b; rm"}, "y": "Owner", "z": {}}}, f)
        self.assertEqual(sc.makers(), {"ghcr.io/owner/app": "Owner"})


if __name__ == "__main__":
    unittest.main()
