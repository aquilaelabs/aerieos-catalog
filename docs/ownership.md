# Whose an entry is

An entry at tier `official` or `aerie` is this repository's own, which
these pages call Aerie's own. Any other is a third party's: its owner is
the account its repository is under, and nobody else's change moves it. The check (`tools/catalog-check.py`) says
whose each changed entry is, on every pull request, on every push to
`main` and before the index is signed, and refuses a change that crosses
owners:

- Aerie's own entries and a third party's are never moved by one change.
  Work on the shipped packs, by a maintainer, a coding session or
  AerieOS's `tools/packs-export.py` (which rewrites the `official` entries
  alone and keeps every other as it was), cannot carry a third party's
  entry along.
- One change moves one owner's entries.
- A third party's entry changes only with the commit it pins: a new
  `commit` and `sha256`, and what the manifest at that commit says. Its
  `url` and `kind` never change, and it is never handed to another owner:
  a pack that moved is a new entry.
- With no new pin, only `withdrawn` and `tier` change, the two things that
  are the maintainers' to say, and what their tools write from the
  manifest at the pin and the check verifies against it: `held`, `online`,
  `older`, `format` and `framework`. An entry found wanting is withdrawn,
  never removed.
- A change that moves a third party's entry touches `index.json` (and
  `index.sig`, which the maintainers' workflow commits; the pack's own
  folder, where it is kept here) and nothing else of this repository.

- A submission by the issue form comes from outside too: the job that
  reads it holds its entry to these rules as a change from the account
  that opened the issue ([Submitting a pack](submitting.md)).
- A pull request from a fork comes from outside. It adds its entry (as
  `vetted`), with its new pack's files in a new folder of that entry's own
  under `packs/` where the pack is kept here. It never moves one of Aerie's
  entries, changes a file that was here, or adds a file to a folder that
  was here: a folder pack's files are its archive at the next pin.
- From outside, an entry that was here is moved only from the fork of the
  account its repository is under. An address says whose a repository is,
  and nothing about who sends a change, so the workflow tells the check
  whose fork a pull request comes from. For anybody else a maintainer moves
  the entry on a branch of the catalog, after hearing from its owner: a
  member of an organization the repository is under, an owner whose
  repository is on another git host, and the owner of a pack kept in this
  repository, which no account outside owns.

**A pin is on a branch or a tag.** A git host answers a fetch by hash for
commits that are on no branch of the repository asked: a pull request
against it, a fork of it. So a commit that can be fetched under an address
is not, by that, the repository's. The check takes a pin only where its
commit is in the history of a branch or a tag of the repository the entry
names: it lists the heads and the tags, and fetches them, without their
files, as deep as it takes to answer. Any other pin is refused, with the
entry named. A pack kept here is pinned at a commit of the branch that
carries its entry, so a branch that moves such a pin is merged with a merge
commit: squashed or rebased, the commit the index pins would be on no
branch here. The pins a change moved are held to this on every pull request
and every push to `main`, and every pin before the index is signed.

A pull request cannot change the rules it is held to. They run in a
workflow of their own, `.github/workflows/whose.yml`, on
`pull_request_target`: the workflow that runs is `main`'s copy, the check
it runs is `main`'s copy, and the pull request's head is checked out beside
them and read as data, with no secret and a token that only reads. It is
binding once `main` requires it, which is a setting and not a file
([For the maintainers](maintainers.md)). `.github/CODEOWNERS` names
the maintainers for the signature, the key, the tools, the workflows, the
verified vendors and Aerie's own packs.
