# Submitting a pack

Your pack stays in your own public repository. You fill in a form, a job
reads your repository and answers on the issue within a few minutes, and
where everything holds it opens the pull request for you. Writing the pack
itself, with a complete example of a tool pack, a coding agent and a
Docker app, is AerieOS's
[Submitting to the catalog](https://github.com/aquilaelabs/aerieos/blob/main/docs/submitting.md).
The words used here (entry, pack, pin, held, proven) are defined in
AerieOS's
[Words these pages use](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md#words-these-pages-use).

## Before you submit

1. Write the pack in the framework
   ([tool-packs.md](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md))
   and try it on an install of your own: the Library's **Add your own**
   reads it from a git repository, shows what it would fetch and run, and
   keeps it as Sideloaded. What **Look** says there is what the catalog
   will say: its downloads must read `pinned` or `installer`, never
   `open`.
2. Give it what the catalog asks of every new entry of a third party's,
   beyond what an install asks:

   | What it is | It carries |
   |---|---|
   | A toolchain or a tool pack | `install.verify`, one command that says the tool is there, and `use`, one to four real uses of it. |
   | A Docker app | `check`, how to tell the app is working. |
   | A coding agent | Nothing more: every coding agent is proven by the same walk. |
   | All of them | `maker`, and what the tool is under with an `https` link to the license or the agreement itself: `terms` in a `bbtool.json`, `license` in a `bbapp.json`. |

   `use` and `check` are framework 7.10's, so a manifest that carries one
   says `"framework": "7.10"`. They are what a maintainer's walk runs to
   prove your entry, which is why an entry without them is refused.
3. Push it to the default branch of a public repository on github.com,
   gitlab.com or codeberg.org. The manifest (`bbtool.json`, or `bbapp.json`
   with its `compose.yml` for a Docker app) is at the repository's root or
   at the top of one folder. The folder holds the manifest and the scripts
   its install runs and nothing large: the tool itself is a download the
   manifest declares, fetched from its maker at install.

## The form

Open an issue here with the form **Submit a pack**. It asks five things:

| Field | What to give |
|---|---|
| The pack's repository | Its address and nothing after it: `https://github.com/you/hexkit-pack`. No branch, no folder. |
| The folder it is in | The folder that holds the manifest, as it reads from the root: `packs/hexkit`. Empty for a pack at the root. |
| What it is | A tool pack, a coding agent or a Docker app. A toolchain (a manifest that says `"kind": "toolchain"`) is submitted as a tool pack. |
| Who makes the tool | The organization or the person the tool itself is by, as your manifest's `maker` says it. |
| The file from the builder | Optional: the one small file the Library's pack builder gave you ([The builder's file](#the-builders-file)). |

You compute nothing and edit no file of the catalog: no commit to look up,
no sha256, no entry to type.

## What the job does

It runs from this repository's `main` (`.github/workflows/submit.yml`,
`tools/submission.py`), and everything you wrote is read as data:

1. It reads the form and holds each answer to its shape.
2. It fetches your repository at its default branch, over https, with no
   credential. It reads the newest commit there, or the commit the
   builder's file names. Nothing is checked out and **nothing of your pack
   is run**: no step, no verify, no verb, no image.
3. It writes the catalog's entry from your manifest at that commit, with
   the entry writer of the newest AerieOS release the catalog serves: the
   commit, the sha256 of its archive, and what the manifest says. The
   entry starts at tier `vetted` with no proof, which means no ordinary
   install lists it yet.
4. It runs the catalog's check on that entry, for every AerieOS release
   the catalog serves, and says whose the entry is
   ([Whose an entry is](ownership.md)).
5. It answers on the issue. Where the check passed, a second job opens a
   pull request that holds your entry and nothing else, and the answer
   links it. Merging it closes your issue.

To have it read again after you changed something, **close the issue and
reopen it**. Editing the issue alone starts nothing.

## When it says no

Every refusal is a sentence on the issue. The ones you can meet, and what
each asks of you:

| It says | What to do |
|---|---|
| is not an address this job fetches | Give `https://HOST/ACCOUNT/REPOSITORY` on one of the three git hosts and nothing more. A pack on another git host goes the manual way below. |
| is not a plain path inside a repository | Name the folder as it reads from the root, with no `..` and no spaces. |
| could not be fetched at its default branch | The repository must be public, exist under exactly that address, hold a commit, and be under 64 MB. |
| has no folder, or holds no bbtool.json and no bbapp.json | Name the folder the manifest is at the top of, and push the manifest to the default branch. |
| The form says it is a Docker app (or a coding agent, or a tool pack), and the folder holds something else | Pick what it is in the third field. |
| comes to N MB, or holds N files | A pack is held to 8 MB and 500 files. Keep the tool out of it: declare it as a download. |
| AerieOS does not take the pack as it is, with the validator's own sentence | The same sentence **Add your own** shows on your install. Put the manifest right there first. |
| Its install reads open | Declare each download (`install.fetch`, its address and sha256), or say in a sentence what the maker's installer downloads (`install.online`). |
| The form says the tool is by one and your manifest says another | Correct whichever is wrong. The entry says what the manifest says. |
| The catalog already has an entry named the same | An entry's name is its manifest's `name`. Give yours a name of its own. |
| This pack is in the catalog already | Nothing to do: a newer commit is taken from your repository by itself ([How a pin moves](pins.md)). |
| You have another submission open | One at a time for an account. Close that one or wait for it. |
| The builder's file names commit X, which is not on your default branch or under any tag | Push that commit to the default branch or tag it, or make the file again, or take the file out of the issue. |
| your manifest says KEY, which no AerieOS named here reads | Your manifest uses something newer than every release the catalog serves (`aerieos-releases`). The entry waits for the release that reads it to be listed; a misspelled key is put right. |
| The catalog's check does not pass, with its lines | Its own words follow. The four below are the ones a new entry meets most; run the check yourself, further down, to see the whole of it. |
| use is missing | Add `use` to the manifest: at least one real use of the tool, with `"framework": "7.10"`. |
| install.verify is missing | Add the one command that must succeed for the install to count. |
| check is missing | Add `check` to the `bbapp.json`: the port, the path and the statuses a working app answers, with `"framework": "7.10"`. |
| terms (or license) names nothing with an https link | Name what the tool is under as `{"label", "url"}`, the `url` an `https` address of the license or the agreement itself. |

A sentence that is no refusal starts **Note**: the form and the builder's
file named different repositories or folders (the file's was read), or the
builder's copy of the manifest is not your repository's (the repository's
is pinned).

## The builder's file

The Library's pack builder can hand you one small JSON file to attach
(AerieOS's
[The builder and its pointer file](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md#the-builder-and-its-pointer-file)).
It is a pointer, never the pack: it says where the pack is and at which
commit, and carries a copy of the builder's own fields so the builder can
open it again. Format 1, the whole of it:

```json
{"aeriepack": 1,
 "repository": "https://github.com/you/hexkit-pack",
 "path": "hexkit",
 "commit": "0123456789abcdef0123456789abcdef01234567",
 "manifest": {"name": "hexkit", "label": "Hex kit", "format": 5}}
```

| Key | What it is |
|---|---|
| `aeriepack` | The format's number: `1`. A file that says anything else is not read. |
| `repository` | The pack's public repository, held to the same shape as the form's field. |
| `path` | The folder the manifest is in; `""` or left out for the root. |
| `commit` | The full 40-character commit the builder wrote the file at. |
| `manifest` | The builder's copy of the manifest, as typed. Left out, nothing is compared. |

Any other key is passed over, so the builder may keep more of its own
state in the file. The file is up to 256 KB, its name ends `.json`, and it
is attached to the issue itself (dragged into the field).

What the job does with it, and nothing else:

- The repository, the folder and the commit are read from the file, and
  that commit is the one pinned, where it is on the repository's default
  branch or under one of its tags. Anywhere else it is refused, with where
  the default branch is.
- The file's `manifest` is compared with the repository's manifest at that
  commit, top-level key by key. A difference is said on the issue with the
  keys named, and **the repository's is what is pinned**. The copy is used
  for nothing else.
- Nothing in the file is installed, unpacked or run.

## After the pull request is open

A maintainer reads what the pack fetches and runs, installs it in a
sandbox, walks it on a test install, scans what it installs, stamps the
walk as the entry's proof, and only then signs the index and merges
([Reviewing a submission](maintainers.md#reviewing-a-submission)). The
walk runs what your own manifest says: each `use` of a toolchain or a tool
pack in a session, a Docker app's `check` against a container made from
it, and for a coding agent a session, a turn and a resumed conversation
([Its proof](entries.md#its-proof)).

**An entry is listed only once it is proven.** Until the walk is stamped
and the pull request is merged, no ordinary install lists the entry. Never
change `index.sig`: it is the maintainers'.

A pack found wanting later is marked `withdrawn: true` in the next signed
index, and every install that holds it says so on its bell.

## A new version, and a changed recipe

Later pins need no submission and no pull request of yours. The catalog
looks at your repository's default branch every day
([How a pin moves](pins.md)):

- **To release a new version of the tool**, change the download's
  `version` and its `sha256` in the manifest (an image's digest, in a
  Docker app's `compose.yml`), commit that alone, and push it to the
  default branch. Where the maintainers marked your entry to be followed
  (`follows.json`), that commit is pinned and signed by itself once it has
  waited its days (`pin-waits.json`, three for a third party's pack) and
  has installed in a sandbox with every release's installer. Where they
  did not, the catalog's job opens the pull request and a maintainer signs
  it.
- **A version alone keeps the proof** of a toolchain, a tool pack or a
  Docker app: it was walked when it was added, and the moved pin is held
  by the checksum or the signature your manifest carries and by the wait.
- **A coding agent's every pin is walked.** Its newer pin is listed only
  on an install with dev features on, marked unproven, until a walk of
  that exact pin is stamped; every other install stays on the last proven
  pin.
- **A changed recipe is read and walked again.** Anything more than a
  moved pin (a step, a download from a host the pack did not use before,
  a script, the guidance, any file of the pack's folder but the manifest)
  becomes a pull request the catalog's job opens, saying what changed. A
  maintainer reads it and walks the pack again, and installs stay on the
  pin they have until it is signed. Keep a new version and a changed
  recipe in separate commits when you can.
- **Never rewrite the default branch.** A branch that no longer holds the
  pinned commit is not followed, and an install could no longer fetch the
  pin.

To have the versions in your manifest move without you, add
[`templates/follow-pins.yml`](../templates/follow-pins.yml) to your
repository: once a day it runs AerieOS's pin tool there, by what each
download's `track` and `found` say, and commits what moved.

## The manual way

A fork and a pull request still work, and are the way for a pack on a
git host the form does not fetch from. One entry a pull request, and your
entry and nothing else: a pull request that also touches another owner's
entry, Aerie's own, or any other file here is refused by the check
([Whose an entry is](ownership.md)). There are two ways to write the
entry, and only the first needs anything typed.

**A pack kept in your own repository.** No tool of this repository writes
this entry outside the form's job, so you type it: one object added at the
end of `packs` in `index.json`.

```json
{"name": "hexkit", "url": "https://git.example.org/you/hexkit-pack",
 "commit": "0123456789abcdef0123456789abcdef01234567",
 "sha256": "5e1f0c3a9b7d2e4f6a8c0b1d3f5e7a9c2b4d6f8e0a1c3b5d7f9e1a2c4b6d8f0e",
 "tier": "vetted", "withdrawn": false,
 "about": "Looks inside binaries: dumps, strings, headers.",
 "platforms": ["linux/amd64", "linux/arm64"],
 "format": 5, "label": "Hex kit", "maker": "Hexkit Project",
 "framework": "7.10", "held": "pinned"}
```

| Key | What to write, exactly |
|---|---|
| `name`, `about`, `label`, `maker`, `platforms`, `format`, `framework`, `works_with` | The manifest's own values at the pinned commit, copied. `format` is left out when the manifest says none, and `works_with` when it names none. The check compares each with the manifest and names the one that differs, with both values. |
| `url` | The repository's `https` address, with no `.git` and nothing after it. It never changes afterwards. |
| `path` | The pack's folder, when the manifest is not at the root. |
| `commit` | The full 40-character hash. It has to be in the history of a branch or a tag of that repository: a commit that is only in a pull request or a fork of it is refused, though the git host answers for it. |
| `sha256` | Of the archive at that commit, as an install makes it again (see below). |
| `tier`, `withdrawn` | `"vetted"` and `false`. |
| `held` | `"pinned"` or `"installer"`: the word **Look** shows for the pack. With `installer`, add `online`, the manifest's `install.online` sentence. |
| `agent` | `true`, for a pack whose manifest carries an `agent` block; otherwise left out. |
| `kind` | `"app"` for a Docker app; otherwise left out. |

Leave `topics`, `added`, `proof` and `proven` out: they are the
maintainers'.

The sha256 is the one hand step that goes wrong, since the check says only
that it differs. An install makes the archive in an empty repository it
fetched the one commit into, and so should you:

```sh
git init -q /tmp/pin && cd /tmp/pin
git fetch -q --depth 1 https://git.example.org/you/hexkit-pack COMMIT
git archive --format=tar FETCH_HEAD | sha256sum          # a pack at the root
git archive --format=tar FETCH_HEAD hexkit | sha256sum   # a pack in the folder hexkit
```

Three things change those bytes, and each gives a sha256 no install
agrees with:

- **`tar.umask` in your git configuration.** The archive records each
  file's mode through it. Leave it unset (`git config --get tar.umask`
  prints nothing), as it is on an install.
- **`export-subst` in the pack's `.gitattributes`.** It writes the
  commit's own description into the files as the archive is made, and
  what it writes can differ between two clones. Do not use it in a pack.
- **`export-ignore` in the pack's `.gitattributes`.** A file it marks is
  left out of the archive, so it is not part of the pin and no install
  receives it. Mark nothing the pack needs.

**A pack kept in this repository.** A Docker app's two files, or a small
pack, can be proposed as a folder here, and then AerieOS's entry writer
writes the entry and you compute nothing. In a clone of this repository
whose `origin` is this repository's `https` address (the writer writes
`origin`'s address into the entry, so add your fork as a second remote and
push the branch there), with a checkout of AerieOS beside it:

```sh
git switch -c add-whoami
mkdir -p packs/apps/whoami && cp ~/whoami/bbapp.json ~/whoami/compose.yml packs/apps/whoami/
git add packs/apps/whoami && git commit -m "whoami, a Docker app"
python3 ../aerieos/tools/packs-export.py --catalog . --entry packs/apps/whoami --tier vetted
git add index.json && git commit -m "The index pins whoami"
```

Two commits, in that order, since an index cannot pin the commit that
holds it: the folder first, then the entry that pins that commit. The
folder is a new one of the entry's own, under `packs/` and outside
`packs/official`, `packs/agents` and `packs/services`, which are Aerie's.
The pull request has to be merged with a merge commit, which is the
maintainers' to do: squashed or rebased, the commit the entry pins would
be on no branch here. A pack kept here has no repository of yours to
follow, so each later version is a pull request too.

## Run the check yourself

The vetting check (`tools/catalog-check.py`) fetches each entry a change
adds at its pin, checks the commit and the sha256, and reads its manifest
with AerieOS's own readers, so it passes exactly when an install would
take it. From a clone of this repository with your entry committed on a
branch:

```sh
mapfile -t releases < <(tools/aerieos-checkouts.sh)
python3 tools/catalog-check.py "${releases[@]}" --changed-from origin/main --outside YOUR-ACCOUNT
```

The first line makes a shallow checkout of AerieOS at every release the
catalog serves (`aerieos-releases` lists them), under your account's
cache folder; the second holds your entry to each of them that reads its
pack format, as a change from outside. It prints each problem in a
sentence and ends `0 problem(s)` when there are none.

It needs `git`, `bash` and Python 3 and nothing else. The one part that
needs more is `--signed`, which checks `index.sig` and takes Python's
`cryptography` package: that is the maintainers' run, on a signed index,
and never yours.

An entry that uses something the newest listed release does not read yet
(a key of a framework version no release carries) is refused as a key
nobody checked. Name the branch of AerieOS that reads it beside the
releases, `tools/aerieos-checkouts.sh main`, and the check holds the entry
to that too.
