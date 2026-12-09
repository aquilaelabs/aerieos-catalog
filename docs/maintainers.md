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
