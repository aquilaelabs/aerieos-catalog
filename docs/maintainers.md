# For the maintainers

## What the repository's settings hold

Six things no file here can say. Each is set once, in the repository's
settings:

- **A ruleset on `main`** (or a branch protection rule) that takes changes
  by pull request only, requires review from Code Owners, and requires
  these status checks: `whose`, and beside it `index` and `installs`.
  `whose` is the one setting that makes the ownership rules binding. Its
  workflow runs from `main`'s copies whatever a pull request brings, but
  until `main` requires it, a pull request that fails it can still be
  merged. `index` and `installs` are the jobs of `check.yml`, which runs
  the pull request's own copy of the workflow and the tools: on a pull
  request that changes either they say what that copy says, and such a
  pull request is a maintainer's to review under CODEOWNERS.
- **An Actions policy that allows `pull_request_target`** for
  `.github/workflows/whose.yml` (Settings, Actions, Policies: target the
  workflow by its path, restrict events, and allow `pull_request_target`),
  with no restriction on who triggers it. GitHub blocks that event on a
  public repository unless a policy allows it, and `whose` then ends in a
  startup failure with no jobs, so the ruleset waits on a check that never
  reports. It must run for a fork's pull request: that is the change it
  holds to its owner. It runs nothing the pull request brings.
- **The environment `sign`**: limited to the branch `main`, a maintainer
  as its required reviewer, and the secret `CATALOG_SIGNING_KEY` in it and
  nowhere else.
- **The environment `fresh`**: limited to the branch `main`, no required
  reviewer, and the secret `CATALOG_FRESH_KEY` in it, the private line
  `tools/catalog-sign.py keygen KEYFILE --fresh` writes. Its public line goes
  to AerieOS's `config/catalog-fresh.pub`. The key says only which signed
  index is current, weekly and by itself (`fresh.yml`, to the branch
  `fresh`), so an install can tell an index a mirror keeps answering after
  it was replaced; it can never say what an index holds. Until it is set the
  workflow says so and stops, and an AerieOS that ships no freshness key
  asks for none.
- **Pins moved by themselves**, which is off until all of these are set:
  the repository variable `PINS_UNATTENDED` with the value `1`; an
  environment `sign-pins`, limited to the branch `main`, with no required
  reviewer and two secrets in it: `CATALOG_SIGNING_KEY` (the same key the
  environment `sign` holds) and `CATALOG_PUSH_KEY`, the private half of an
  SSH key made for this alone (`ssh-keygen -t ed25519 -N "" -f push`),
  whose public half is a deploy key of this repository with write access;
  **Deploy keys** in the bypass list of `main`'s ruleset, since the job
  lands a signed index there with no pull request and a ruleset lets a
  deploy key past it, never the token a workflow is handed; and the branch
  `seen` left writable by GitHub Actions, which keeps there what the job
  saw. The bypass is every write deploy key's, so this repository keeps no
  other. This is the one place the signing key is used with nobody's
  approval: `moves.yml` hands both to one job, from `main` alone, for a
  change `main`'s own `tools/moved-pins.py` has said is pins moved and
  nothing else, and the push key is written for the push and removed after
  it. Taking the variable away turns it off, and every pin is proposed by
  the pins job again.
- **A branch that moves a pin of a pack kept here is merged with a merge
  commit.** Squashed or rebased, the commit the index pins is on no
  branch, and the check on `main` refuses the pin.

## The first time: the tools before the index

The sign workflow hands the key to `main`'s tools and to nothing else, and
the ownership check runs `main`'s copies. There is no way round either, so
the tools and the workflows are on `main` before the first index is signed
with them:

1. Open a pull request that brings `tools/`, `.github/`, `README.md`,
   `CHANGELOG.md` and `aerieos-releases` to `main`, and changes none of
   `index.json`, `index.sig`, `packs/`, `catalog.pub` and
   `verified-vendors.json`.
2. Its own check is red, and that is the check saying what is so:
   `aerieos-releases` lists no release yet, so both jobs of `check` end at
   "no AerieOS release is listed yet", since there is nothing to hold an
   entry to. `whose` does not run on it at all: `main` has no such workflow
   until this pull request is merged. A maintainer reads that it touches
   none of the five files above and merges it over the red check, this
   once. Where the ruleset on `main` is set already, it refuses that merge
   until its enforcement status is Disabled; it goes back to Active once
   the pull request is merged. The check on `main` after the merge is red
   in the same words until the index lands. No install is touched: an
   install reads `index.json` and `index.sig`, which did not change.
3. Set the ruleset and the environment above, where they are not set yet.

A later change to the tools or the workflows goes the same way round: by a
pull request of its own to `main`, before an index is signed with it.

## Proving a change before it merges

A pin that moves is unproven until it is walked, and what `main` serves is
what installs take, so a branch is walked before it merges and the pull
request the sign workflow signs already carries its proofs
([Its proof](entries.md#its-proof)). The walk needs the branch's pins on a
running AerieOS, which reads only a signed index: a dev instance (a build
from a branch, with dev features on) reads one more key, a test key named
in its Controller settings, and no release ever does.

1. Make a throwaway key outside the repository: `tools/catalog-sign.py
   keygen KEYFILE` prints its public half.
2. On a side branch of the one being proven (its name with `-proof`), sign
   the index with it, `tools/catalog-sign.py sign KEYFILE`, commit
   `index.json` and `index.sig`, and push that side branch. It is never
   merged: its signature is one no install trusts.
3. Point the dev instance at it, from a checkout of AerieOS:
   `tools/proof/catalog-point.mjs` sets the catalog's address to the side
   branch's raw files and the test key to the public half, and says what
   the index then is (a test catalog, and each agent's pin).
4. Put each moved pin on the dev node (`tools/proof/catalog-take.mjs`, the
   Library's own Update) and walk it: `tools/proof/agent-walk.sh` for a
   coding agent, `tools/proof/pack-walk.sh` for a toolchain or a tool pack,
   `tools/proof/app-walk.sh` for a Docker app, `tools/proof/service-walk.sh`
   for a service.
5. Stamp each result on the branch being proven, `tools/prove.py NAME
   RESULT.json`, commit `proofs/` and `index.json`, and push.
6. Point the dev instance back at the vetted catalog with the test key
   cleared, delete the side branch, and throw the key away.

Then the sign workflow is run for the branch as for any change to the
index.

## When the daily job holds a move

What the moved pins job did not sign it names, a line a pack with why, in
`held.txt` on the branch `seen`, and the pins job proposes those packs as
its pull request. The sentence says which check held it. For a download
(a coding agent, a toolchain) the scan's sentences are these, and what
each asks of you:

- **scans worse than what the pin main serves does**, with the counts
  (`critical 0 -> 1, high 2 -> 3`): the newer version brings findings a
  fix exists for. Read the run's log for the report, decide whether the
  maker's next release is worth waiting for, and sign the pins pull
  request only if you take the finding on.
- **could not be installed, did not install within 1200 s, could not be
  scanned**: nothing was read. The run's log has the installer's or the
  scanner's own words. A pin whose old version its maker has pulled
  cannot be installed for the comparison, and lands here every time.
- **installs nothing on this job's machine**: the pack is for another
  system (a macOS tool on a Linux runner). It was never scanned by this
  job and never will be; read its downloads yourself.
- **is declared at N GB, installs N GB, the time was spent before its
  turn**: over the job's bounds, not skipped. Scan it by hand.

By hand, from a checkout of this repository on the pins pull request's
branch, with Docker and a checkout of the newest AerieOS release listed
(`tools/aerieos-checkouts.sh` prints where). Once for `main`'s index and
once for the branch's:

```sh
entry() { git show "$1:index.json" | python3 -c 'import json, sys; print(json.dumps(next(p for p in json.load(sys.stdin)["packs"] if p["name"] == sys.argv[1])))' "$2"; }
entry origin/main NAME > old.entry.json
entry HEAD NAME > new.entry.json
for side in old new; do
  python3 tools/offline-install.py --aerieos CHECKOUT --entry "$side.entry.json" --store "/tmp/scan/$side"
  docker run --rm -v "/tmp/scan/$side:/scan:ro" "$(cat tools/scan-image.txt)" \
    rootfs --scanners vuln --severity CRITICAL,HIGH --ignore-unfixed --format json /scan > "$side.json"
done
python3 tools/image-scan.py worse old.json new.json
```

`--store` keeps what the install left, and the last line ends 1 with the
counts when the newer pin is worse. The bounds are constants at the head
of `tools/download-scan.py`; a change to them is a change to the tools,
by a pull request of its own.

## On the day of an AerieOS release

4. The release is out: its tag is on AerieOS's repository.
5. On the branch that holds the new index, with `main` merged into it,
   list the release (`tools/aerieos-release.py TAG`,
   [At an AerieOS release](format.md#at-an-aerieos-release)), commit, push, and open the pull
   request to `main`.
6. Its checks run: `whose` by `main`'s rules, `index` (every entry the
   branch changes, read as the release reads it, and the tools' own tests,
   which fail on a runner that cannot cut the network) and `installs`.
7. Run the sign workflow from `main`, naming the branch. Its own two jobs
   read every entry again with `main`'s tools, every pin held to a branch
   or a tag, and install what a third party moved; approve the environment
   `sign` when it asks; it commits the stamped `index.json` and `index.sig`
   to the branch.
8. That commit starts no run of `whose`, since the workflow's own token
   pushed it, so the sign workflow answers for it: its last job reads the
   signed commit with `main`'s tools, as `whose` does, and sets the status
   `whose` on that commit when it passes. `index` and `installs` run on it
   by themselves. Where the ruleset names the app a required check must
   come from, `whose` is left to any source or to GitHub Actions, which
   both the workflow's run and this status are.
9. Merge it, with a merge commit.
10. The check on `main` reads every entry and the signature. Green, the
    catalog serves the release.

Any later change to the index is steps 5 to 10 with no release to list.
