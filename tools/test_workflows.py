"""The workflows, read as text: what each must and must not do, so that a
change to one cannot quietly hand a pull request, a branch or a third
party's pack more than it is given.

    python3 -m unittest discover -s tools -p 'test_*.py'

What only a run on the forge proves (that a pinned commit is the action it
says, that the runner cuts the network) is not here; what a file can say of
itself is.
"""
import glob
import os
import re
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")
NAMES = sorted(os.path.basename(p) for p in glob.glob(os.path.join(WORKFLOWS, "*.yml")))


def text(name):
    with open(os.path.join(WORKFLOWS, name), encoding="utf-8") as f:
        return f.read()


def code(name):
    """A workflow's lines that are not comments."""
    return "\n".join(ln for ln in text(name).splitlines() if not ln.lstrip().startswith("#"))


def jobs(name):
    """{job: its lines} of a workflow, comments left out: a job starts at a
    key two spaces in, under `jobs:`."""
    body = code(name).split("\njobs:\n", 1)[1]
    out, at = {}, None
    for ln in body.splitlines():
        m = re.fullmatch(r"  ([A-Za-z0-9_-]+):\s*", ln)
        if m:
            at = m.group(1)
            out[at] = []
        elif at:
            out[at].append(ln)
    return {k: "\n".join(v) for k, v in out.items()}


def scripts(name):
    """Every `run:` of a workflow, as the shell is handed it."""
    out, lines, i = [], code(name).splitlines(), 0
    while i < len(lines):
        m = re.match(r"^(\s*)(?:- )?run:\s*(.*)$", lines[i])
        i += 1
        if not m:
            continue
        if m.group(2) not in ("|", ">", "|-", ">-"):
            out.append(m.group(2))
            continue
        block = []
        while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > len(m.group(1))):
            block.append(lines[i])
            i += 1
        out.append("\n".join(block))
    return out


class Template(unittest.TestCase):
    def test_the_release_an_author_is_told_to_run_is_one_the_catalog_serves(self):
        # One no longer published has no tag to check out: every copy of the
        # workflow made since failed at its first step.
        with open(os.path.join(ROOT, "templates", "follow-pins.yml"), encoding="utf-8") as f:
            named = re.search(r"^\s+AERIEOS: (\S+)$", f.read(), re.M).group(1)
        with open(os.path.join(ROOT, "aerieos-releases"), encoding="utf-8") as f:
            self.assertIn(named, [ln.strip() for ln in f if not ln.startswith("#")])


class Every(unittest.TestCase):
    """What holds for every workflow."""

    def test_the_workflows_are_the_seven(self):
        self.assertEqual(NAMES, ["check.yml", "fresh.yml", "moves.yml", "pins.yml", "sign.yml", "submit.yml", "whose.yml"])

    def test_every_action_is_named_by_its_full_commit_with_its_version_beside_it(self):
        seen = 0
        for name in NAMES:
            for ln in code(name).splitlines():
                if not re.match(r"^\s*(- )?uses:", ln):
                    continue
                seen += 1
                self.assertRegex(ln, r"uses: [A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}\s+# v\d+(\.\d+){1,2}, pinned by commit$", f"{name}: {ln.strip()}")
        self.assertGreaterEqual(seen, 10)

    def test_one_action_is_one_commit_everywhere(self):
        at = {}
        for name in NAMES:
            for action, commit in re.findall(r"uses: (\S+)@([0-9a-f]{40})", code(name)):
                at.setdefault(action, set()).add(commit)
        self.assertEqual({a: len(c) for a, c in at.items() if len(c) != 1}, {})

    def test_everything_pip_installs_is_held_to_its_hash_from_a_list_in_this_repository(self):
        seen = 0
        for name in NAMES:
            for ln in code(name).splitlines():
                if not re.search(r"\bpip[\"']?\s+install\b", ln):
                    continue
                seen += 1
                self.assertIn("--require-hashes", ln, f"{name}: {ln.strip()}")
                self.assertIn("--no-deps", ln, f"{name}: {ln.strip()}")
                m = re.search(r"-r (?:held/)?(tools/[a-z-]+requirements\.txt)", ln)
                self.assertTrue(m, f"{name}: {ln.strip()}")
                with open(os.path.join(ROOT, m.group(1)), encoding="utf-8") as f:
                    listed = [r for r in re.split(r"\n(?=\S)", "\n".join(x for x in f.read().splitlines() if not x.startswith("#"))) if r.strip()]
                self.assertTrue(listed, m.group(1))
                for req in listed:
                    self.assertRegex(req, r"^[A-Za-z0-9_.-]+==[0-9][0-9A-Za-z.]*\s", req)
                    self.assertIn("--hash=sha256:", req)
        self.assertGreaterEqual(seen, 3)
        # No python but the runner's own: none is fetched by an action.
        self.assertFalse([n for n in NAMES if "setup-python" in code(n)])

    def test_no_script_is_written_from_a_value_of_the_event(self):
        # A value an outsider chooses (a branch's name, a title, an input)
        # reaches a script through env, never by being written into it.
        for name in NAMES:
            for script in scripts(name):
                self.assertNotIn("${{", script, f"{name}: {script[:200]}")
        self.assertGreaterEqual(sum(len(scripts(n)) for n in NAMES), 12)

    def test_a_token_that_can_write_is_given_to_seven_jobs_and_no_other(self):
        writers = {}
        for name in NAMES:
            # Every workflow starts from read alone.
            self.assertRegex(code(name), r"\npermissions:\n  contents: read\n(?!  )", name)
            for job, body in jobs(name).items():
                if re.search(r":\s*write\b", body):
                    writers[f"{name}:{job}"] = body
        self.assertEqual(sorted(writers), ["fresh.yml:fresh", "moves.yml:remember", "pins.yml:propose", "sign.yml:sign", "sign.yml:whose",
                                           "submit.yml:answer", "submit.yml:propose"])
        # The fifth writes a commit's status and nothing else: no contents,
        # no secret, no environment, and it keeps no token in a checkout.
        w = writers["sign.yml:whose"]
        self.assertRegex(w, r"permissions:\n\s+contents: read\n\s+statuses: write\n")
        self.assertEqual(len(re.findall(r":\s*write\b", w)), 1)
        self.assertNotRegex(w, r"secrets\.|environment:")
        self.assertEqual(w.count("persist-credentials: false"), w.count("actions/checkout@"))
        # Neither runs a program from a pull request, a branch or the
        # network: pins' proposer runs git and gh alone...
        self.assertNotRegex(writers["pins.yml:propose"], r"\b(python3?|pip|npm|uv|bash|sh) ")
        # ...and the signer runs main's copy of one tool, with its library.
        ran = [m.groups() for m in (re.match(r'^\s*(?:[A-Z_]+="[^"]*" )?("?[^\s"]*(?:python3?|pip)"?|"\$\{python\}") (.*)$', ln)
                                    for ln in writers["sign.yml:sign"].splitlines()) if m]
        self.assertEqual(len(ran), 4, ran)
        for prog, args in ran:
            if "pip" in prog:
                self.assertIn("-r held/tools/sign-requirements.txt", args)
            elif prog == "python3":
                self.assertEqual(args, '-m venv "${RUNNER_TEMP}/venv"')
            else:
                self.assertRegex(args, r"^-I held/tools/catalog-sign\.py (sign|verify) ", (prog, args))
        # ...and the one that says which index is current is held to its own
        # limits (Fresh, below), as the two a submission is given are (Submit).


class MovedPins(unittest.TestCase):
    """The one path that signs with nobody's approval: off until it is
    turned on, the key in one job, and that job handed only a change main's
    own tool said is pins moved and nothing else."""

    def test_it_is_off_until_a_maintainer_turns_it_on_and_never_runs_for_a_pull_request(self):
        whole, j = code("moves.yml"), jobs("moves.yml")
        self.assertEqual(sorted(j), ["hold", "installs", "look", "remember", "sign"])
        self.assertIn("if: vars.PINS_UNATTENDED == '1'", j["look"])
        self.assertIn("needs: look", j["hold"])
        self.assertIn("if: needs.look.outputs.moved == '1'", j["hold"])
        self.assertIn("needs: [look, hold, installs]", j["sign"])
        self.assertIn("if: needs.look.outputs.seen == '1'", j["remember"])
        on = whole.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertNotRegex(on, r"pull_request|push:|workflow_run")
        self.assertIn("schedule:", on)
        # With it on, the pins workflow proposes only what this one left for a person.
        pins = code("pins.yml")
        self.assertIn("UNATTENDED: ${{ vars.PINS_UNATTENDED }}", pins)
        self.assertIn("git show origin/seen:held.txt", pins)

    def test_the_key_is_in_one_job_behind_its_own_environment(self):
        j = jobs("moves.yml")
        with_key = [job for job, body in j.items() if "secrets." in body or "environment:" in body]
        self.assertEqual(with_key, ["sign"])
        self.assertIn("environment: sign-pins", j["sign"])
        self.assertEqual(re.findall(r"secrets\.([A-Z_]+)", code("moves.yml")), ["CATALOG_SIGNING_KEY", "CATALOG_PUSH_KEY"])
        self.assertIn('if [ "${RAN_FROM}" != refs/heads/main ]; then', j["sign"])
        self.assertIn('rm -f "${key}"', j["sign"])
        # The job's own token writes nothing and is left in no checkout.
        self.assertNotRegex(j["sign"], r":\s*write\b")
        self.assertEqual(j["sign"].count("persist-credentials: false"), j["sign"].count("actions/checkout@"))
        for job in ("look", "hold", "installs"):
            self.assertNotRegex(j[job], r":\s*write\b", job)
            self.assertIn("persist-credentials: false", j[job])

    def test_a_third_partys_pack_is_followed_only_as_mains_own_tool_allows(self):
        j = jobs("moves.yml")
        # The look pins a marked entry's newer commit once it has waited...
        self.assertIn('tools/follow.py look --write --seen "${SEEN}"', j["look"])
        # ...the hold asks its repository again, by main's copy...
        self.assertIn("python3 -I held/tools/follow.py held --from origin/main", j["hold"])
        # ...and it is installed in a sandbox, in a job of its own, on the commit that was held.
        self.assertIn("--whose-from origin/main --installs-only", j["installs"])
        self.assertIn('= "${HELD}" ] || { echo "not the commit that was held"; exit 1; }', j["installs"])
        self.assertNotIn("needs.installs.outputs", code("moves.yml"))
        # What is unmarked or more than a pin is the pins workflow's pull request, opened by itself.
        self.assertIn("tools/follow.py look --write --asks", jobs("pins.yml")["look"])

    def test_what_is_signed_was_held_to_moved_pins_by_mains_own_tool_twice(self):
        j = jobs("moves.yml")
        self.assertIn("python3 -I held/tools/moved-pins.py only --from origin/main", j["hold"])
        self.assertIn("held/tools/catalog-check.py", j["hold"])
        self.assertIn("--whose-from origin/main --every-pin", j["hold"])
        # The commit that was held is the commit that is signed...
        self.assertIn('if [ "${now}" != "${HELD}" ]; then', j["sign"])
        self.assertIn("HELD: ${{ needs.hold.outputs.commit }}", j["sign"])
        # ...and what is pushed is held again, signature and all, by main's copy.
        push = j["sign"].index('git push "git@github.com:${GITHUB_REPOSITORY}.git" "HEAD:refs/heads/main"')
        again = j["sign"].index("python3 -I ../held/tools/moved-pins.py only --from origin/main")
        self.assertLess(j["sign"].index("catalog-sign.py verify held/catalog.pub"), again)
        self.assertLess(again, push)
        self.assertNotRegex(j["sign"], r"push[^\n]*(--force|-f\b|\+HEAD)")

    def test_the_signed_index_lands_by_a_deploy_key_written_for_the_push_alone(self):
        """A ruleset's bypass list names deploy keys and never the token a
        workflow is handed."""
        s = jobs("moves.yml")["sign"]
        self.assertEqual(re.findall(r"git push[^\n]*", s), ['git push "git@github.com:${GITHUB_REPOSITORY}.git" "HEAD:refs/heads/main" || landed=$?'],
                         "main and no other branch, to this repository")
        # No key, nothing landed, and said.
        self.assertIn('if [ -z "${CATALOG_PUSH_KEY}" ]; then', s)
        # Written after the last program that reads the branch has run, and removed whatever the push answered.
        wrote = s.index('> "${push}"')
        self.assertLess(s.index("moved-pins.py only --from origin/main"), wrote)
        self.assertLess(wrote, s.index("git push "))
        self.assertLess(s.index("git push "), s.index('rm -f "${push}"'))
        self.assertIn('exit "${landed}"', s)
        # To GitHub's own host key and no other.
        self.assertIn("-o StrictHostKeyChecking=yes", s)
        self.assertIn("-o IdentitiesOnly=yes", s)
        self.assertRegex(s, r'"github\.com ssh-ed25519 AAAA[A-Za-z0-9+/]{60,}" > "\$\{hosts\}"')

    def test_the_job_with_the_key_runs_mains_tools_and_git_alone(self):
        ran = [m.groups() for m in (re.match(r'^\s*(?:[A-Z_]+="[^"]*" )?("?[^\s"]*(?:python3?|pip)"?|"\$\{python\}") (.*)$', ln)
                                    for ln in jobs("moves.yml")["sign"].splitlines()) if m]
        self.assertEqual(len(ran), 5, ran)
        for prog, args in ran:
            if "pip" in prog:
                self.assertIn("-r held/tools/sign-requirements.txt", args)
            elif args.startswith("-m venv"):
                self.assertEqual(args, '-m venv "${RUNNER_TEMP}/venv"')
            else:
                self.assertRegex(args, r"^-I (\.\./)?held/tools/(catalog-sign\.py (sign|verify) |moved-pins\.py only --from origin/main$)", (prog, args))
        # Nothing of the bundle's is run, and no image is pulled beside the key.
        self.assertNotRegex(jobs("moves.yml")["sign"], r"\b(npm|uv|bash|sh|docker|gh) ")

    def test_the_look_keeps_aeries_own_packs_and_what_passed_each_check(self):
        look = jobs("moves.yml")["look"]
        # A pack's manifest, an app's compose file, and the history beside either: nothing else of the tree.
        self.assertIn("grep -Ev '^packs/((official|agents|services|aerie)/[a-z0-9][a-z0-9-]*/(bbtool|history)\\.json|"
                      "apps/[a-z0-9][a-z0-9-]*/(compose\\.yml|history\\.json))$'", look)
        # A history goes back with a move that waits, and again with one held.
        self.assertEqual(look.count("python3 tools/moved-pins.py histories"), 2)
        self.assertLess(look.index("tools/pin-wait.py weigh"), look.index("tools/moved-pins.py histories"))
        self.assertLess(look.rindex("tools/moved-pins.py histories"), look.index("git add -- packs"))
        order = [look.index(x) for x in ('tools/pins.py" --catalog . move', "tools/pin-wait.py weigh", "tools/moved-pins.py one",
                                         "tools/image-scan.py worse", "gh attestation verify", "git bundle create")]
        self.assertEqual(order, sorted(order), "moved, waited, held to its shape, scanned, attested, and only then bundled")
        # The scanner is named by its digest, from a file of this repository.
        self.assertIn('trivy="$(cat tools/scan-image.txt)"', look)
        with open(os.path.join(ROOT, "tools", "scan-image.txt"), encoding="utf-8") as f:
            self.assertRegex(f.read().strip(), r"^aquasec/trivy:[0-9.]+@sha256:[0-9a-f]{64}$")
        # A scan that did not run is never a pass.
        self.assertIn('could not be scanned"', look)
        self.assertNotIn("git push", look)
        self.assertNotRegex(look, r"gh pr |gh api ")

    def test_a_moved_download_is_scanned_by_a_step_with_no_token_before_anything_is_committed(self):
        look = jobs("moves.yml")["look"]
        order = [look.index(x) for x in ("gh attestation verify", "tools/download-scan.py moved", "git add -- packs", "git bundle create")]
        self.assertEqual(order, sorted(order), "attested, its download scanned, and only then committed and bundled")
        # The step that runs a pack's install is handed no token, and has its own limit of time.
        step = look[look.index("- name: A moved download"):look.index("- name: What passed")]
        self.assertNotRegex(step, r"TOKEN|secrets\.|github\.token")
        self.assertIn("timeout-minutes: 200", step)
        self.assertIn("GH_TOKEN", look[:look.index("- name: A moved download")])
        self.assertNotIn("GH_TOKEN", look[look.index("- name: What passed"):])
        # The bounds are the tool's, and its whole time fits the step's.
        import importlib.util
        spec = importlib.util.spec_from_file_location("download_scan", os.path.join(HERE, "download-scan.py"))
        ds = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ds)
        self.assertLess(ds.BUDGET_SECONDS + 2 * (ds.INSTALL_SECONDS + ds.SCAN_SECONDS), 200 * 60)

    def scanned(self, verdicts):
        """The scan step run as the runner runs it, with stand-ins for the
        two tools: (exit, what it said, what was held)."""
        step = [s for s in scripts("moves.yml") if "download-scan.py scan" in s]
        self.assertEqual(len(step), 1)
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "tools"))
        with open(os.path.join(d, "tools", "download-scan.py"), "w", encoding="utf-8") as f:
            f.write("import sys\nV = %r\nif sys.argv[1] == 'moved':\n    print('\\n'.join(V))\n    sys.exit(0)\n"
                    "code, said = V[sys.argv[2]]\nprint('the installer said a lot', file=sys.stderr)\nif said:\n    print(said)\nsys.exit(code)\n" % (verdicts,))
        with open(os.path.join(d, "tools", "pin-wait.py"), "w", encoding="utf-8") as f:
            f.write("import sys\nopen('held', 'a').write('|'.join(sys.argv[1:]) + '\\n')\n")
        p = subprocess.run(["bash", "-c", step[0]], capture_output=True, text=True, check=False, cwd=d,
                           env={"PATH": os.environ["PATH"], "AERIEOS": "/aerieos", "RUNNER_TEMP": d, "SEEN": "/seen"})
        try:
            with open(os.path.join(d, "held"), encoding="utf-8") as f:
                held = f.read().splitlines()
        except OSError:
            held = []
        return p.returncode, p.stdout, held

    def test_a_download_that_scans_worse_or_was_not_scanned_is_held_and_the_others_go_on(self):
        code, said, held = self.scanned({"packs/agents/claude": (0, "scans no worse: high 1 -> 1"), "packs/official/pytorch": (1, "its download is declared at 3.5 GB"),
                                         "packs/official/go": (1, ""), "packs/official/zig": (0, "scans no worse: high 0 -> 0")})
        self.assertEqual(code, 0)
        self.assertEqual(held, ["hold|/seen|packs/official/pytorch|its download is declared at 3.5 GB",
                                "hold|/seen|packs/official/go|its download could not be scanned"], "a scan that ended badly with nothing said is never a pass")
        self.assertIn("packs/agents/claude: scans no worse: high 1 -> 1", said)
        self.assertIn("packs/official/zig: scans no worse", said)
        self.assertEqual(self.scanned({})[::2], (0, []))

    def test_what_was_seen_is_written_by_a_job_that_holds_no_key_and_runs_git_alone(self):
        r = jobs("moves.yml")["remember"]
        self.assertNotIn("secrets.", r)
        self.assertNotIn("environment:", r)
        self.assertNotRegex(r, r"\b(python3?|pip|npm|uv|docker|gh) ")
        self.assertIn('git push --force origin "HEAD:refs/heads/seen"', r)
        self.assertEqual(re.findall(r"git push[^\n]*", r), ['git push --force origin "HEAD:refs/heads/seen"'], "that branch and no other")
        self.assertIn("git add -- seen.json held.txt", r)


class Sign(unittest.TestCase):
    def test_the_signed_commit_is_answered_for_as_whose(self):
        # The push of the signed index starts no whose run, so the run
        # answers for that commit itself: after the signer, by main's tools
        # against main, and the status is set only on the commit it read.
        j = jobs("sign.yml")["whose"]
        self.assertRegex(j, r"needs: sign\n")
        self.assertIn('python3 -I held/tools/catalog-check.py --whose-from "${base}"', j)
        self.assertIn("ref: ${{ needs.sign.outputs.signed }}", j)
        self.assertIn('if [ "${got}" != "${SIGNED}" ]; then', j)
        self.assertIn('"repos/${GITHUB_REPOSITORY}/statuses/${SIGNED}"', j)
        self.assertIn("-f state=success -f context=whose", j)
        self.assertLess(j.index("catalog-check.py --whose-from"), j.index("statuses/${SIGNED}"))
        self.assertEqual(code("sign.yml").count('echo "signed=$(git rev-parse HEAD)"'), 2)

    def test_the_signing_run_holds_every_pin(self):
        ran = [ln for ln in code("sign.yml").splitlines() if "catalog-check.py" in ln and "grep" not in ln]
        self.assertTrue(ran, "the sign workflow runs the check")
        self.assertTrue(any(re.search(r"--every-pin\b", ln) for ln in ran), ran)

    def test_the_key_is_handed_to_mains_tools_alone(self):
        whole = code("sign.yml")
        # Nothing of the branch is ever run or installed from: no path into
        # its tools, and every program is main's copy.
        self.assertNotIn("branch/tools", whole)
        self.assertNotRegex(whole, r"tools=|req=")
        for ln in whole.splitlines():
            if re.search(r"\.(py|sh)\b", ln) and "grep" not in ln and "for f in" not in ln:
                self.assertRegex(ln, r"held/tools/[a-z-]+\.(py|sh)\b", ln.strip())
        # The secret is in one job, the one the environment guards.
        with_key = [job for job, body in jobs("sign.yml").items() if "secrets." in body or "environment:" in body]
        self.assertEqual(with_key, ["sign"])
        self.assertIn("environment: sign", jobs("sign.yml")["sign"])
        # ...and a main that lacks the tools ends the run: said, never worked round.
        self.assertIn("the key is handed to main's tools alone", jobs("sign.yml")["check"])
        self.assertIn('if [ "${RAN_FROM}" != refs/heads/main ]; then', jobs("sign.yml")["check"])

    def test_the_job_that_signs_runs_no_third_partys_code(self):
        j = jobs("sign.yml")
        self.assertEqual(sorted(j), ["check", "installs", "sign", "whose"])
        # The installs are a job of their own, which the signer waits for
        # and takes nothing from but that it ended well.
        self.assertIn("--installs-only", j["installs"])
        for job in ("check", "sign"):
            for ln in j[job].splitlines():
                if "python" in ln:
                    self.assertNotRegex(ln, r"--run-installs|--installs-only|offline-install\.py", job)
        self.assertNotIn("catalog-check.py", j["sign"])
        self.assertRegex(j["sign"], r"needs: \[check, installs\]")
        self.assertNotIn("needs.installs.outputs", code("sign.yml"))
        self.assertNotIn("outputs:", j["installs"])
        # No job but the signer keeps the token after its checkout.
        for job in ("check", "installs"):
            self.assertEqual(j[job].count("uses: actions/checkout@"), j[job].count("persist-credentials: false"), job)


class Pins(unittest.TestCase):
    """The scheduled look, its deciding step run as the runner runs it, with a
    stand-in for the pin tool: what it says and how it ends."""

    def decide(self, lines, code):
        step = [s for s in scripts("pins.yml") if "pins.py\" --catalog . check" in s]
        self.assertEqual(len(step), 1)
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "aerieos", "tools"))
        with open(os.path.join(d, "aerieos", "tools", "pins.py"), "w", encoding="utf-8") as f:
            f.write("import sys\nprint(%r)\nsys.exit(%d)\n" % ("\n".join(lines), code))
        out = os.path.join(d, "output")
        open(out, "w").close()
        p = subprocess.run(["bash", "-c", step[0]], capture_output=True, text=True, check=False, cwd=d,
                           env={"PATH": os.environ["PATH"], "AERIEOS": os.path.join(d, "aerieos"), "RUNNER_TEMP": d, "GITHUB_OUTPUT": out})
        with open(out, encoding="utf-8") as f:
            return p.returncode, f.read().strip(), p.stdout

    def test_nothing_to_move_proposes_nothing_and_something_proposes(self):
        self.assertEqual(self.decide(["nginx: nothing to move", "nothing would move"], 0)[:2], (0, "moves="))
        self.assertEqual(self.decide(["nginx: its image would move", "1 row(s) would move"], 3)[:2], (0, "moves=1"))

    def test_a_row_that_could_not_be_asked_does_not_hold_the_others(self):
        # The pin tool ends 1 when any row could not be asked, whatever else would move.
        code, said, out = self.decide(["office: could not be asked: it could not be reached: certificate has expired",
                                       "nginx: its image would move", "16 row(s) would move"], 1)
        self.assertEqual((code, said), (0, "moves=1"))
        self.assertIn("::warning::1 row(s) could not be asked and stay where they are: office", out)
        # ...and with nothing else to move, nothing is proposed and the run is not a failure.
        code, said, out = self.decide(["office: could not be asked: it could not be reached", "nothing would move"], 1)
        self.assertEqual((code, said), (0, "moves="))
        self.assertIn("::warning::1 row(s) could not be asked", out)

    def test_any_other_failure_of_the_tool_is_the_jobs(self):
        self.assertEqual(self.decide(["usage: pins.py check"], 1)[:2], (1, ""))
        self.assertEqual(self.decide(["Traceback (most recent call last):"], 2)[:2], (2, ""))


class Submit(unittest.TestCase):
    """A submission by the issue form: an outsider's text and an outsider's
    repository, read as data by main's tools, and a token that writes only
    in the two jobs that touch neither."""

    def test_it_runs_for_an_issue_from_mains_copy_and_never_for_a_pull_request(self):
        whole, j = code("submit.yml"), jobs("submit.yml")
        self.assertRegex(whole, r"\non:\n  issues:\n    types: \[opened, reopened, labeled\]\npermissions:\n  contents: read\nconcurrency:")
        self.assertNotRegex(whole, r"pull_request|workflow_run|push:|schedule:|issue_comment")
        self.assertEqual(sorted(j), ["answer", "look", "propose"])
        # Only an issue that carries the form's label, and a label put on it starts a run only when it is that one.
        self.assertIn("if: contains(github.event.issue.labels.*.name, 'submission') && (github.event.action != 'labeled' || github.event.label.name == 'submission')",
                      j["look"])
        # One run an issue at a time, the newer one's.
        self.assertRegex(whole, r"concurrency:\n  group: submit-\$\{\{ github\.event\.issue\.number \}\}\n  cancel-in-progress: true\n")
        # Every checkout is main's, and no action or script is taken from a tree.
        self.assertEqual(whole.count("uses: actions/checkout@"), whole.count("ref: main\n"))
        self.assertNotRegex(whole, r"uses: \./")
        self.assertNotIn("secrets.", whole)
        self.assertNotIn("environment:", whole)

    def test_the_issues_text_reaches_a_step_through_its_environment_alone(self):
        whole = code("submit.yml")
        # What an outsider writes: the body, and the account's name.
        for value in ("github.event.issue.body", "github.event.issue.user.login", "github.event.issue.title"):
            for ln in whole.splitlines():
                if value in ln:
                    self.assertRegex(ln, r"^\s+[A-Z_]+: \$\{\{ " + re.escape(value) + r" \}\}$", ln)
        self.assertNotIn("github.event.issue.title", whole)
        self.assertNotIn("github.event.comment", whole)
        for s in scripts("submit.yml"):
            self.assertNotIn("ISSUE_BODY", s.replace("export OPEN_SUBMISSIONS", ""), "the body is the tool's to read, never the shell's")
            self.assertNotRegex(s, r"\beval\b|\bsource\b|(^|\s)\. ")

    def test_the_job_that_reads_the_submitters_repository_holds_nothing_and_runs_nothing_of_it(self):
        look = jobs("submit.yml")["look"]
        self.assertRegex(look, r"permissions:\n\s+contents: read\n\s+issues: read\n")
        self.assertNotRegex(look, r":\s*write\b")
        self.assertEqual(look.count("persist-credentials: false"), look.count("actions/checkout@"))
        # The token is handed to the one step that lists the account's open submissions, before anything is fetched.
        self.assertEqual(look.count("github.token"), 1)
        self.assertLess(look.index("github.token"), look.index("tools/submission.py look"))
        self.assertIn('--label submission --author "${ISSUE_AUTHOR}"', look)
        # The programs it runs are main's tools, by the runner's python with no path of its own.
        ran = [ln.strip() for s in scripts("submit.yml")[:4] for ln in s.splitlines() if re.search(r"\b(python3?|pip|npm|npx|node|uv|bash|sh|make|docker)\b", ln)]
        self.assertEqual(ran, [
            'tools/aerieos-checkouts.sh > "${RUNNER_TEMP}/releases" || code=$?',
            'python3 -I tools/submission.py look --work "${work}" --aerieos "${AERIEOS:-/nonexistent}" || code=$?',
            'python3 -I tools/catalog-check.py "${releases[@]}" --changed-from origin/main --outside "${ISSUE_AUTHOR}" 2>&1 | tee "${work}/check.txt" || code=$?',
            'if python3 -I tools/submission.py checked --work "${work}" --log "${work}/check.txt" --code "${code}"; then'])
        # Nothing is installed here, and nothing of the pack is started.
        self.assertNotRegex(look, r"--run-installs|--installs-only|offline-install|download-scan")
        # The entry is held as a change from outside, and only a pass is handed on.
        self.assertLess(look.index("catalog-check.py"), look.index("git bundle create"))
        self.assertIn('git bundle create "${work}/submit.bundle" "origin/main..${branch}"', look)
        self.assertNotIn("git push", look)
        self.assertNotRegex(look, r"gh (pr|api|issue comment)")

    def looked(self, code):
        """The look step run as the runner runs it, with a stand-in for the
        tool that ends `code`: (exit, what it wrote to its outputs)."""
        step = [s for s in scripts("submit.yml") if "submission.py look" in s]
        self.assertEqual(len(step), 1)
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "tools"))
        with open(os.path.join(d, "tools", "submission.py"), "w", encoding="utf-8") as f:
            f.write("import os, sys\nassert os.environ['OPEN_SUBMISSIONS'] == '12\\n41'\nsys.exit(%d)\n" % code)
        with open(os.path.join(d, "open.txt"), "w", encoding="utf-8") as f:
            f.write("12\n41\n")
        out = os.path.join(d, "output")
        open(out, "w").close()
        p = subprocess.run(["bash", "-c", step[0]], capture_output=True, text=True, check=False, cwd=d,
                           env={"PATH": os.environ["PATH"], "RUNNER_TEMP": d, "GITHUB_OUTPUT": out, "ISSUE_BODY": "$(touch pwned) `touch pwned`", "AERIEOS": ""})
        self.assertFalse(os.path.exists(os.path.join(d, "pwned")))
        with open(out, encoding="utf-8") as f:
            return p.returncode, f.read().strip()

    def test_a_refusal_is_an_answer_and_any_other_ending_is_the_jobs_failure(self):
        self.assertEqual(self.looked(0), (0, "written=1"))
        self.assertEqual(self.looked(3), (0, "written="))
        self.assertEqual(self.looked(1), (1, ""))

    def test_the_pull_request_is_opened_by_a_job_of_its_own_only_where_the_check_passed(self):
        j = jobs("submit.yml")
        p = j["propose"]
        self.assertIn("needs: look", p)
        self.assertIn("if: needs.look.outputs.ok == '1'", p)
        self.assertRegex(p, r"permissions:\n\s+contents: write\n\s+pull-requests: write\n\s+outputs:")
        self.assertEqual(len(re.findall(r":\s*write\b", p)), 2)
        # The one program beside git and gh is main's own tool, over the bundle's commit as data, before anything is pushed.
        ran = [ln.strip() for ln in p.splitlines() if re.search(r"\b(python3?|pip|npm|npx|node|uv|bash|sh|make|docker)\b", ln)]
        self.assertEqual(ran, ['CATALOG_ROOT="${PWD}" python3 -I ../held/tools/submission.py held --from origin/main'])
        self.assertRegex(p, r"ref: main\n\s+path: held\n\s+persist-credentials: false\n")
        order = [p.index(x) for x in ("git bundle verify", "merge-base --is-ancestor origin/main", "submission.py held --from origin/main", "git push --force", "gh pr ")]
        self.assertEqual(order, sorted(order))
        # The branch is the issue's own and no other, whatever the bundle names.
        self.assertIn('grep -Eq \'^[1-9][0-9]{0,8}$\'', p)
        self.assertIn('branch="submit/${ISSUE_NUMBER}"', p)
        self.assertEqual(re.findall(r"git push[^\n]*", p), ['git push --force origin "refs/heads/${branch}:refs/heads/${branch}"', 'git push -q origin ":refs/heads/${branch}"'])
        self.assertIn('--base main --head "${branch}"', p)
        self.assertNotIn("gh pr merge", code("submit.yml"))
        self.assertNotIn("index.sig", code("submit.yml"))

    def answered(self, answer, ok, proposed, url):
        """The answer step run as the runner runs it, with a stand-in for
        gh: (exit, gh's words, the comment)."""
        step = [s for s in scripts("submit.yml") if "gh issue comment" in s]
        self.assertEqual(len(step), 1)
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "bin"))
        os.makedirs(os.path.join(d, "submission"))
        if answer is not None:
            with open(os.path.join(d, "submission", "answer.md"), "w", encoding="utf-8") as f:
                f.write(answer)
        with open(os.path.join(d, "bin", "gh"), "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nprintf "%s\\n" "$*" > "$RUNNER_TEMP/gh.txt"\n')
        os.chmod(os.path.join(d, "bin", "gh"), 0o755)
        p = subprocess.run(["bash", "-c", step[0]], capture_output=True, text=True, check=False, cwd=d,
                           env={"PATH": os.path.join(d, "bin") + os.pathsep + os.environ["PATH"], "RUNNER_TEMP": d, "GITHUB_REPOSITORY": "aquilaelabs/aerieos-catalog",
                                "ISSUE_NUMBER": "41", "OK": ok, "PROPOSED": proposed, "URL": url, "FROM": os.path.join(d, "submission")})
        said = {}
        for name in ("gh.txt", "comment.md"):
            try:
                with open(os.path.join(d, name), encoding="utf-8") as f:
                    said[name] = f.read()
            except OSError:
                said[name] = ""
        return p.returncode, said["gh.txt"].strip(), said["comment.md"]

    def test_the_answer_is_one_comment_by_a_job_that_can_do_nothing_else(self):
        a = jobs("submit.yml")["answer"]
        self.assertRegex(a, r"permissions:\n\s+issues: write\n\s+steps:")
        self.assertEqual(len(re.findall(r":\s*write\b", a)), 1)
        self.assertNotIn("actions/checkout@", a)
        self.assertNotRegex(a, r"\b(python3?|pip|npm|uv|bash|sh|docker) ")
        self.assertIn("if: always() && needs.look.result != 'skipped' && needs.look.result != 'cancelled'", a)
        pr = "https://github.com/aquilaelabs/aerieos-catalog/pull/77"
        code_, gh, said = self.answered("Your pack was read.\n", "1", "success", pr)
        self.assertEqual((code_, gh), (0, f"issue comment 41 --repo aquilaelabs/aerieos-catalog --body-file {gh.rsplit(' ', 1)[-1]}"))
        self.assertEqual(said, f"Your pack was read.\n\nThe pull request is {pr}.\n")
        # A refusal is said as the tool wrote it, with no pull request named.
        self.assertEqual(self.answered("This submission was not taken as it is.\n", "", "skipped", "")[2], "This submission was not taken as it is.\n")
        # A pass whose pull request did not open says how to run it again, and an address that is no pull request's is never repeated.
        for proposed, url in (("failure", ""), ("success", "https://evil.example/pull/1"), ("success", pr + " and more")):
            said = self.answered("Your pack was read.\n", "1", proposed, url)[2]
            self.assertIn("The pull request could not be opened this time", said)
            self.assertIn("Close this issue and reopen it", said)
            self.assertNotIn("evil", said)
        # A look that ended with no answer is said as the job's own fault.
        self.assertIn("the job's fault and not the pack's", self.answered(None, "", "skipped", "")[2])
        # ...and an answer is held to a size.
        self.assertEqual(len(self.answered("x" * 100000, "", "skipped", "")[2]), 30000)


class Fresh(unittest.TestCase):
    """The weekly statement of which signed index is current: main's tools
    alone, a key that can say nothing else, and the branch fresh the one
    place it writes."""

    def test_it_runs_from_main_and_never_for_a_pull_request(self):
        whole, j = code("fresh.yml"), jobs("fresh.yml")
        self.assertEqual(sorted(j), ["fresh"])
        self.assertNotRegex(whole, r"\n  pull_request(_target)?:")
        self.assertRegex(whole, r"\non:\n  schedule:\n    - cron: \"[^\"]+\"\n  push:\n    branches: \[main\]\n    paths: \[index\.json, index\.sig\]\n  workflow_dispatch:\n")
        # Started by hand from another branch, it does nothing: the job is main's.
        self.assertIn("if: github.ref == 'refs/heads/main'", j["fresh"])
        # One checkout, of main, whatever the run was started on.
        self.assertEqual(whole.count("uses: actions/checkout@"), 1)
        self.assertRegex(j["fresh"], r"uses: actions/checkout@[0-9a-f]{40}[^\n]*\n\s+with:\n\s+ref: main\n")
        self.assertNotRegex(whole, r"uses: \./")

    def test_its_key_is_the_freshness_key_and_no_other(self):
        whole, j = code("fresh.yml"), jobs("fresh.yml")
        self.assertIn("environment: fresh", j["fresh"])
        self.assertEqual(re.findall(r"secrets\.([A-Z_]+)", whole), ["CATALOG_FRESH_KEY"])
        # The maintainers' signing key is the sign workflow's alone.
        # The maintainers' signing key is the sign workflow's, and the
        # moved pins workflow's for the one shape of change it may sign.
        self.assertEqual([n for n in NAMES if "CATALOG_SIGNING_KEY" in code(n)], ["moves.yml", "sign.yml"])
        self.assertEqual([n for n in NAMES if "CATALOG_FRESH_KEY" in code(n)], ["fresh.yml"])
        # The key's file is taken away in the step that wrote it.
        self.assertIn('rm -f "${key}"', j["fresh"])

    def test_it_runs_mains_signing_tool_and_nothing_else(self):
        lines = [ln.strip() for s in scripts("fresh.yml") for ln in s.splitlines() if ln.strip()]
        # Every line that starts a python or a pip, however it is named...
        ran = [ln for ln in lines if re.match(r'"?[^\s"]*(python3?|pip|\$\{python\})"? ', ln)]
        self.assertEqual(ran, [
            'python3 -m venv "${RUNNER_TEMP}/venv"',
            '"${RUNNER_TEMP}/venv/bin/pip" install --require-hashes --no-deps --only-binary :all: -r tools/sign-requirements.txt',
            '"${python}" -I tools/catalog-sign.py verify catalog.pub',
            '"${python}" -I tools/catalog-sign.py fresh "${key}"'])
        # ...and no other interpreter, fetch or borrowed script is started.
        for ln in lines:
            self.assertNotRegex(ln, r"^(bash|sh|npm|npx|node|uv|make|curl|wget|eval|source|\.) ", ln)
        # Only an index the maintainers signed is said current: verified first.
        whole = code("fresh.yml")
        self.assertLess(whole.index("catalog-sign.py verify catalog.pub"), whole.index('catalog-sign.py fresh "${key}"'))

    def test_it_writes_the_branch_fresh_and_nothing_else(self):
        pushes = [ln.strip() for s in scripts("fresh.yml") for ln in s.splitlines() if re.search(r"\bgit push\b", ln)]
        self.assertEqual(pushes, ["git push --force origin HEAD:refs/heads/fresh"])
        # ...as one commit of the statement and its signature, on a branch with no history.
        whole = code("fresh.yml")
        self.assertIn("git checkout --orphan fresh-next", whole)
        self.assertEqual([ln.strip() for ln in whole.splitlines() if re.match(r"\s*git add\b", ln)], ["git add fresh.json fresh.sig"])
        self.assertNotRegex(whole, r"\bgh (pr|api|release)\b")


class Whose(unittest.TestCase):
    """The ownership rules run from main's copies, on a pull request read as data."""

    def test_the_rules_a_pull_request_is_held_to_are_mains(self):
        whole, j = code("whose.yml"), jobs("whose.yml")
        self.assertRegex(whole, r"\non:\n  pull_request_target:\n")
        self.assertNotRegex(whole, r"\n  pull_request:\n")
        self.assertEqual(sorted(j), ["whose"])
        # A token that reads, and no secret.
        self.assertRegex(whole, r"\npermissions:\n  contents: read\nconcurrency:")
        self.assertNotIn("secrets.", whole)
        self.assertNotRegex(whole, r":\s*write\b")
        # Two checkouts: main's tools, and the pull request's head beside
        # them, neither keeping the token.
        self.assertEqual(whole.count("uses: actions/checkout@"), 2)
        self.assertEqual(whole.count("persist-credentials: false"), 2)
        self.assertRegex(whole, r"ref: main\n\s+path: held\n")
        self.assertRegex(whole, r"ref: refs/pull/\$\{\{ github\.event\.pull_request\.number \}\}/head\n\s+path: pr\n")
        # Nothing of the pull request is run: the one program is main's
        # check, by the runner's python started with no path of its own,
        # reading the pull request's tree as data.
        ran = [ln.strip() for s in scripts("whose.yml") for ln in s.splitlines() if re.search(r"\b(python3?|pip|npm|bash|sh|make)\b", ln)]
        self.assertEqual(len(ran), 1, ran)
        self.assertRegex(ran[0], r'^CATALOG_ROOT="\$\{PWD\}/pr" python3 -I held/tools/catalog-check\.py --whose-from "\$\{base\}" "\$\{outside\[@\]\}"$')
        # ...against main as the tools were taken from it.
        self.assertIn('base="$(git -C held rev-parse HEAD)"', whole)
        for s in scripts("whose.yml"):
            self.assertNotRegex(s, r"(^|[\s\"'=])\.?/?pr/\S*\.(py|sh)|\bsource\b|(^|\s)\. |\beval\b", s)
        self.assertNotRegex(whole, r"uses: \./")
        # The fork's owner is told to the check, from the event.
        self.assertIn('outside=(--outside "${HEAD_OWNER}")', whole)
        self.assertIn("HEAD_OWNER: ${{ github.event.pull_request.head.repo.owner.login }}", whole)
        # ...and the commit read is the one the run was started for.
        self.assertIn('if [ "${got}" != "${HEAD_SHA}" ]; then', whole)

    def test_the_check_workflow_decides_no_ownership_and_holds_nothing(self):
        whole, j = code("check.yml"), jobs("check.yml")
        self.assertNotIn("pull_request_target", whole)
        self.assertNotIn("secrets.", whole)
        self.assertNotIn("--outside", whole)
        self.assertEqual(whole.count("uses: actions/checkout@"), whole.count("persist-credentials: false"))
        # Three verdicts: the one that reads the entries runs no third
        # party's code, the installs are a job of their own, and a pull
        # request's merge is held to the signature apart from both: red
        # from the day the index moves until the sign workflow has run.
        self.assertEqual(sorted(j), ["index", "installs", "signed"])
        self.assertIn("if: github.event_name == 'pull_request'", j["signed"])
        self.assertIn("tools/catalog-sign.py verify catalog.pub", j["signed"])
        self.assertNotIn("catalog-check.py", j["signed"])
        self.assertNotIn("needs:", j["signed"])
        self.assertNotRegex(j["index"], r"--run-installs|--installs-only")
        ran = [ln for ln in j["installs"].splitlines() if "catalog-check.py" in ln]
        self.assertTrue(len(ran) == 1 and "--installs-only" in ran[0], ran)
        self.assertNotIn("needs:", j["index"])


if __name__ == "__main__":
    unittest.main()
