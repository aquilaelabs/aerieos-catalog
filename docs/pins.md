# How a pin moves

An install never asks a vendor what is newest. It takes the pin: the
commit and sha256 its entry names. So a newer version arrives as a change
here. If you are a pack's author, the part about your repository is
[A third party's pack](#a-third-partys-pack), below. For Aerie's own packs
it takes three steps:

1. **A job proposes.** `.github/workflows/pins.yml` runs once a day and by
   hand. AerieOS's `tools/pins.py --catalog . check`, at the newest release
   listed, asks each pack how its own entry says a newer pin is found (a
   download's `track` and `found`, a recipe's resolver, the registry for an
   image's tag). Where something would move, it moves it, adds what moved
   to the folder's `history.json` with the maker's notes for the version
   now pinned ([Its history](entries.md#its-history)), writes the entries
   of the folders that changed, and opens a pull request that says what
   moved from what to what. It moves Aerie's own packs only. A pack
   that could not be asked (its vendor's page down, a certificate out of
   date) stays where it is and is named in a warning on the run; the
   others still move.
2. **A person reviews.** A maintainer reads what moved.
3. **The sign workflow publishes.** The job holds no key and signs
   nothing. A maintainer runs the sign workflow for the pull request's
   branch, which checks every entry again and commits the signed index,
   and then merges.

**A pin of Aerie's own packs moves by itself.** A maker ships when it
ships, a coding agent's every few days, and a pin that waits for a person
is days behind it. Where a maintainer has turned it on
([What the repository's settings hold](maintainers.md#what-the-repositorys-settings-hold)),
`.github/workflows/moves.yml` runs once a day before the pins job: it
moves the pins of the toolchains, the coding agents, the services and the
Docker apps, signs the index and lands it on `main`. A toolchain's moved
pin carries the proof its recipe was walked with, and a coding agent's
stays unproven until the next AerieOS build walks it
([Its proof](entries.md#its-proof)). A pin moves that way
only when all of this holds, and a pack that fails any of it is left out,
named with why (`held.txt` on the branch `seen`), and comes as the pins
job's pull request for a maintainer:

- **It has waited.** The job notes the day it first saw each newer pin
  (`seen.json` on the branch `seen`, the catalog's own count and never a
  date a maker states), and a pin moves once that is a day old for a
  coding agent and three for the rest (`pin-waits.json`). A newer one seen
  meanwhile starts the wait again; one that never settles in two weeks is
  left for a person (`tools/pin-wait.py`).
- **It is a moved pin and nothing else**, held by `main`'s own
  `tools/moved-pins.py` before the job with the key is handed anything and
  again over exactly what is pushed: a version, a digest, a lock's files,
  an image's digest under the name and tag it had, a download from a host
  the pack already downloaded from into a folder it already wrote to (and,
  for a download the pack names by its address, from the same place on
  that host: the address moves only where a version or a digest stands in
  it, so another repository, package or bucket is more than a pin), and
  the index's entry pinning the new commit; and beside it one entry more
  at the top of the pack's history, in the shape the tool writes, its
  address the one the pack's own manifest gives for that version's notes.
  A step, a new host, another place on a host, what an agent may do, another tag, a tool, a
  workflow, or a history rewritten is more than that.
- **Its image scans no worse.** Trivy, the scanner AerieOS ships, named by
  its digest (`tools/scan-image.txt`), reads the image at the new digest
  and the one pinned now; a move that brings more serious findings a fix
  exists for, or that could not be scanned, is not signed
  (`tools/image-scan.py`). A scanner finds what is known, not a maker's
  own bad release: that is what the wait and the attestation are for.
- **Its download scans no worse.** A coding agent's or a toolchain's moved
  pin is a download, and the job looks inside it the same way
  (`tools/download-scan.py`). The pin `main` serves and the moved pin are
  each installed into a scratch store by the newest release's own
  installer: every download held to its checksum or its publisher's
  signature, the steps behind the network cut and with no way to root.
  The same Trivy then reads each store as a directory of files (`rootfs`,
  the findings rated critical or high that a fix exists for) and the two
  reports are compared as two images' are. A move that scans worse is not
  signed, and neither is one that was not scanned, whatever the reason:
  a pin that did not install, a pack for another system than the job's
  machine (it installs nothing there to read), a scanner that did not
  end. The largest packs are over the job's bounds and say so: a download
  its manifest declares at more than 2 GB is not installed at all, a
  store over 4 GB is not scanned, an install is given 20 minutes and a
  scan 15, and a run's scans share two hours. Each is held with the
  sentence that says which bound it was, and a maintainer scans it by
  hand ([When the daily job holds a move](maintainers.md#when-the-daily-job-holds-a-move)).
  Not seen by this scan: the system packages a pack names, which are the
  distribution's own.
- **It is its maker's, where the maker says so.** `makers.json` names, for
  an image's repository, the GitHub owner whose workflows build it and
  attest to the build; an image named there moves only when its new digest
  carries that attestation. A maker who attests nothing is not named, and
  its images are not asked.

Turned off, every pin is proposed by the pins job as before. A pins pull
request that `main` has moved under
is closed by the next pins run, which opens its replacement on top of
`main`.

The same by hand, from a checkout of AerieOS:

```sh
tools/pins.py --catalog DIR check          # what would move; writes nothing
tools/pins.py --catalog DIR move NAME      # the new version and digests, into the pack
tools/pins.py --catalog DIR verify         # each pinned file fetched and held to its pin
```

then commit the pack, write its entry at that commit
(`tools/packs-export.py --catalog DIR --entry FOLDER`), and commit the
index.

An entry whose manifest says the AerieOS release lines it works with
(`works_with`, e.g. `["0.9", "0.10"]`) repeats the list, and the check holds
the two equal: an install on another line does not show the entry at all,
and one that upgrades past the lines a kept pack names switches that pack
off until a pin that names the new line is kept. A manifest that names none
works with every line, and its entry says nothing.

An entry may name a `path`: the folder of its repository the pack lives
in, for a repository that holds several. Its sha256 is then of that
folder's archive at the commit, and an install keeps the folder's files
and nothing else.

## A third party's pack

**A third party's pack is followed in its own repository.** Its author
opens no pull request for a new version of the tool it installs. The daily
jobs look at the default branch of each such pack's repository
(`tools/follow.py`), and what a newer commit there becomes depends on two
things:

- **Whether the pack changed by a moved pin and nothing else** since the
  commit pinned. A moved pin is a change to the manifest alone
  (`bbtool.json`, or a Docker app's `compose.yml`), held to the same shape
  as above: a download's `version` and `sha256`, an image's digest under
  the name and tag it had, every other word as it was. Any other file of
  the pack's folder that changed (a script, the guidance) makes it more
  than a moved pin, and so does a new step or a download from a host the
  pack did not use before.
- **Whether a maintainer marked the entry to be followed** (`follows.json`,
  changed only by a maintainer's merge).

Both, and the moved pins job pins the newer commit once it has waited its
days (`pin-waits.json`, `third-party`: three, counted from the day the job
first saw that commit), installs the pack in a sandbox with each release's
own installer, asks the repository again in the job that holds the change,
and signs it. Either missing (an unmarked entry, a changed step, a new
file), and the pins job opens the pull request itself, saying what
changed, for a maintainer to read and sign. A default branch that no
longer holds the pinned commit is never followed: a person looks at it.

**What the author does.** To release a new version: change the version
and its sha256 in the manifest, commit that alone, push to the default
branch. To change the recipe: commit and push that too, and expect a
maintainer to read it and walk the pack again before it is signed
([A new version, and a changed recipe](submitting.md#a-new-version-and-a-changed-recipe)).
An author who wants their pack's own versions to move without them adds
one workflow file to their repository (`templates/follow-pins.yml`), which
runs AerieOS's pin tool there once a day and commits what moved.

**What the moved pin says of its proof.** A toolchain's, a tool pack's or
a Docker app's proof goes with a moved pin, naming the commit that was
walked. A coding agent's does not: its moved pin is unproven until that
pin is walked, and ordinary installs stay on its proven pin
([Its proof](entries.md#its-proof)).
