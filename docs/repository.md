# What is in this repository

- `index.json`: the entries. `{version: 1, generated, formats, packs:
  [{name, url, commit, path, sha256, tier, withdrawn, about, platforms,
  format, framework, maker, held, online, topics, added, older, proof,
  proven}]}`, and `proofs` once any pin is proven. The
  entry of a folder kept here is never typed: AerieOS's
  `tools/packs-export.py --catalog` writes it from the folder it pins
  ([An entry](entries.md)).
- `proofs/NAME/COMMIT.json`: the result of the walk that proved an
  entry's pin, kept as the walk wrote it; the pin's `proof` names it by
  its sha256, and `tools/prove.py NAME RESULT.json` is what stamps one
  ([Its proof](entries.md#its-proof)).
- `index.sig`: an Ed25519 signature over `index.json`'s bytes by the
  maintainers' key. The public half (`catalog.pub`) ships with AerieOS
  (its `config/catalog.pub`), so an index tampered with on the way is
  refused by every install.
- `tools/catalog-sign.py`: `keygen`, `sign` and `verify`. Signing stamps
  the index's `generated` with the moment first, forward only: a signature
  says who made an index and never that it is the newest, so an install
  refuses one made before the one it holds, and two signed indexes never
  carry one date. The private half is a maintainer's own and is never in
  this repository's files: it is kept in the secret `CATALOG_SIGNING_KEY`
  of this repository's environment `sign`, and the `sign` workflow, run by
  hand from `main` with the branch that holds a changed index named,
  checks every entry, stamps and signs the index and commits `index.json`
  and `index.sig` to that branch; until it has, the check's job `signed`
  is red on that branch's pull request, which holds the index as the merge
  would leave it to its signature. What is handed the key is `main`'s: the
  workflow, the tools it runs and the library it installs
  (`tools/sign-requirements.txt`, each file held to its sha256) are the
  copies `main` has, the branch is read as data, and the job that holds
  the key runs nothing of a third party's. A `main` that lacks one of them
  signs nothing: the run says what is missing and ends, and never uses the
  branch's copy in its place ([For the maintainers](maintainers.md)).
  The environment `sign` is limited to `main` and needs a maintainer's
  approval, in the repository's settings, so a run started from any other
  branch is given no key.
  `catalog.pub` may name a spare key on a second line: its private half is
  kept apart from that secret, an install reads an index signed by either,
  and so the first key can be lost or replaced with no install cut off.
- `tools/catalog-check.py`: the vetting check, which reads every entry as
  each listed AerieOS release reads it and says whose each changed entry
  is ([Run the check yourself](submitting.md#run-the-check-yourself)). It
  needs `git` and Python 3; only `--signed`, which checks `index.sig`,
  needs Python's `cryptography` package, as `tools/catalog-sign.py` does.
- `tools/image-scan.py`, `tools/download-scan.py` and
  `tools/scan-image.txt`: what the daily job asks of a moved pin of
  Aerie's own packs before it signs it with nobody's approval. The first compares the scanner's
  reports of an image at its old and its new digest; the second installs
  a coding agent's or a toolchain's old and new pin into two scratch
  stores with a release's own installer (`tools/offline-install.py
  --entry --store`) and has the same scanner read both; the third names
  the scanner, Trivy, by its digest. Worse, not scanned, or over the
  bounds `download-scan.py` states at its head: the move is held for a
  person, with the sentence, on the branch `seen`
  ([How a pin moves](pins.md)).
- `.github/ISSUE_TEMPLATE/submit-a-pack.yml`, `.github/workflows/submit.yml`
  and `tools/submission.py`: how a pack is submitted. The form asks for a
  repository, a folder, what the pack is and who makes the tool, with the
  builder's pointer file as an optional attachment; the workflow hands the
  issue to the tool as data, which fetches the repository without running
  anything of it, writes the entry with AerieOS's entry writer, and writes
  the answer for the issue and the description for the pull request. One
  job reads, a second opens the pull request where the check passed, a
  third comments ([Submitting a pack](submitting.md)).
- `packs/official/NAME`, `packs/agents/NAME` and `packs/services/NAME`:
  every toolchain and service AerieOS ships, and every coding agent its
  maintainers keep, as a pack in bbtool.json's format. The toolchains' and
  the services' folders are written by AerieOS's `tools/packs-export.py
  --catalog` from its own tables so the two cannot drift; a coding agent's
  is a whole pack kept by hand here (`packs/agents/NAME`: its manifest
  with its install and verify scripts), since no AerieOS release carries
  one: an install adds it from its Library. Each has an entry in
  the index at tier `official`, pinned to this repository's commit with
  its folder as `path` and the sha256 of `git archive --format=tar COMMIT
  PATH`. An install lists them on its Library as packaged by Aerie,
  and the index says which commit of the catalog vetted them. A
  coding agent is installed as every pack is, by the declared downloads
  and the steps at the top of its manifest, and its `agent` block says how
  it is launched, hooked and signed in. So a vendor's changed download, a
  renamed option or an added model is answered by a commit and a signature
  here, with no new release of AerieOS. A manifest from before pack format
  7 that carries an install recipe of its own under `agent.install` is
  refused by name by an AerieOS that reads format 7; the older pins of
  these entries keep such manifests for the releases that read only them
  ([An entry's older pins](format.md#an-entrys-older-pins)).
- `packs/aerie/NAME`: a pack Aerie's maintainers wrote that no AerieOS
  release carries, at tier `aerie` (a card says Packaged by Aerie): today
  `packs/aerie/gemini`, Google's coding agent. It is moved by the same
  daily jobs as the folders above.
- `packs/apps/NAME`: a Docker app, `bbapp.json` (name, label, about, port,
  maker, platforms, license, and from framework 7.10 its `check`) with its
  `compose.yml` beside it, every image named by its digest
  ([Images by digest](downloads.md#images-by-digest)). From pack
  format 4 an app declares its own `fields`, each
  the variable it fills, its label, its kind (a folder, a port, a line of
  text, a secret made for it, a choice, a switch), a default and a line of
  help, which New container draws as the app's panel; `${PUID}`, `${PGID}`,
  `${TZ}` and `${PORT}` stay AerieOS's own, asked for in the same words for
  every app. One on the machine's own network says `"network": "host"`. One
  written before format 4 has `${PORT}`, `${DATA}`, `${MEDIA}`, `${PUID}`,
  `${PGID}` and `${TZ}` as its only blanks. Its index entry carries `"kind":
  "app"`. Aerie's own are tier `aerie`: Jellyfin, Plex, Sonarr, Radarr,
  Prowlarr, Seerr, qBittorrent, Immich, Nextcloud, Home Assistant,
  Syncthing and Paperclip, and `packs/apps/whoami` (traefik/whoami, MIT),
  the one to prove a deploy with.
- A third party's pack is not kept here by default: it stays in its
  author's own repository, and the index pins a commit of that
  ([Submitting a pack](submitting.md)). One proposed by hand as a folder
  here is a new folder of its entry's own under `packs/`, outside the
  folders above that are Aerie's
  ([The manual way](submitting.md#the-manual-way)).
- `follows.json`, `pin-waits.json`, `makers.json`,
  `verified-vendors.json` and `aerieos-releases`: which third party's
  entries move by themselves, how many days a moved pin waits by its kind,
  whose build attestation an image carries, which vendors are verified,
  and which AerieOS releases every entry is held to
  ([How a pin moves](pins.md), [Who stands behind an entry](makers.md)).
- `templates/follow-pins.yml`: a workflow a pack's author may add to
  their own repository, which moves the versions in their manifest once a
  day.
