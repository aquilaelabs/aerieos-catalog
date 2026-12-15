# Submitting a pack

Your pack stays in your own public repository. You fill in a form, a job
reads your repository and answers on the issue within a few minutes, and
where everything holds it opens the pull request for you. Writing the pack
itself, with a worked example of a tool pack, a coding agent and a Docker
app, is AerieOS's
[Submitting to the catalog](https://github.com/aquilaelabs/aerieos/blob/main/docs/submitting.md).

## Before you submit

1. Write the pack in the framework (AerieOS's docs/tool-packs.md) and try
   it on an install of your own: the Library's **Add your own** reads it,
   shows what it would fetch and run, and keeps it as Sideloaded. What
   **Look** says there is what the catalog will say: its downloads must
   read `pinned` or `installer`, never `open`.
2. Push it to the default branch of a public repository on github.com,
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
| What it is | A tool pack, a coding agent or a Docker app. |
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
   AerieOS's own entry writer: the commit, the sha256 of its archive, and
   what the manifest says. The entry starts at tier `vetted` with no
   proof, which means no install is offered it yet.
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
| is not an address this job fetches | Give `https://HOST/ACCOUNT/REPOSITORY` on one of the three forges and nothing more. A pack on another forge goes the manual way below. |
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
| The catalog's check does not pass, with its lines | Its own words follow. Run it yourself, below, to see the whole of it. |

A sentence that is no refusal starts **Note**: the form and the builder's
file named different repositories or folders (the file's was read), or the
builder's copy of the manifest is not your repository's (the repository's
is pinned).

## The builder's file

The Library's pack builder can hand you one small JSON file to attach. It
is a pointer, never the pack: it says where the pack is and at which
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

A maintainer reads what the pack fetches and runs, installs and walks it
on a test install, scans what it installs, and only then signs the index
and merges ([Reviewing a submission](maintainers.md#reviewing-a-submission)).
Until that walk is stamped, no ordinary install lists the entry. Never
change `index.sig`: it is the maintainers'.

A later pin needs nothing of yours: the catalog looks at your repository's
default branch every day and takes a newer commit from there
([How a pin moves](pins.md)). A change that is more than a moved version
(a step, an address, a file) is read and walked again by a maintainer.

A pack found wanting later is marked `withdrawn: true` in the next signed
index, and every install that holds it says so on its bell.

## The manual way

A fork and a pull request still work, and are the way for a pack on a
forge the form does not fetch from:

1. Fork this repository and add one entry at the end of `packs` in
   `index.json`: the pack's repository, the commit to pin, and the sha256
   of `git archive --format=tar COMMIT | sha256sum` at that commit (of the
   pack's folder, with a `path`), with what the manifest says repeated:
   its `maker`, its `format` and `framework`, and `held`, the word **Look**
   shows for your pack ([An entry](entries.md)). Tier `vetted`.
2. Your entry and nothing else: a pull request that also touches another
   owner's entry, Aerie's own, or any other file here is refused by the
   check ([Whose an entry is](ownership.md)).

## Run the check yourself

The vetting check (`tools/catalog-check.py`) fetches each entry a change
adds at its pin, checks the commit and the sha256, and reads its manifest
with AerieOS's own readers, so it passes exactly when an install would
take it. From a clone of this repository with your entry in `index.json`
(python and git are all it needs):

```sh
tools/aerieos-checkouts.sh > /tmp/releases
mapfile -t releases < /tmp/releases
python3 tools/catalog-check.py "${releases[@]}" --changed-from origin/main
```
