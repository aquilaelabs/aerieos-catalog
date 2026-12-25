# AerieOS catalog

The vetted catalog behind the Library in [AerieOS](https://github.com/aquilaelabs/aerieos):
the toolchains, tool packs, coding agents, services and Docker apps a
person installs on their own machines from one page. Every entry is
pinned to an exact commit and checksum, never to latest, and the whole
index is signed by AerieOS's maintainers.

**[Submit a pack](docs/submitting.md)** ·
**[Docs](docs/README.md)** ·
**[AerieOS](https://github.com/aquilaelabs/aerieos)**

## What is in it

| Kind | Where | What it is |
|---|---|---|
| Toolchains | `packs/official` | What builds and tests need: JDK, Node, Python, Rust, Go, the Android tools and more. |
| Coding agents | `packs/agents`, `packs/aerie` | Claude Code, Codex, Copilot, Grok, OpenCode and Gemini, each with how it is installed, briefed, guarded and signed in. None comes with AerieOS: an install adds one from its Library. |
| Services | `packs/services` | What a machine runs for its spaces, like the model router. |
| Docker apps | `packs/apps` | Jellyfin, Plex, Immich, Nextcloud, Home Assistant and others, every image named by its digest. |

`index.json` lists them and `index.sig` is its signature. A pack lives in
a folder here or in its maker's own repository; either way the index pins
it. [What is in this repository](docs/repository.md) says each file's part.

## Why an install can trust it

- **The index is signed.** An install carries the maintainers' public key
  and refuses an index that was tampered with or is older than the one it
  holds.
- **Every entry is pinned.** A commit and the sha256 of its archive; an
  image by its digest. Nothing follows a moving tag.
- **Downloads are declared.** A pack lists what it fetches, AerieOS
  fetches and checks each file itself, and the install steps then run with
  no network, so nothing undeclared arrives.
- **An entry is proven before it is served.** A scripted walk installs it
  on a running AerieOS and uses it, and the result is kept beside the
  index. An ordinary install lists only what is proven.
- **An entry stays its owner's.** A change to somebody else's entry may
  move its pin and nothing else, and the check holds that on every pull
  request.

[What an entry downloads, and what holds it](docs/downloads.md) and
[Whose an entry is](docs/ownership.md) have the details.

## Add your own

1. Write a pack (a manifest and the scripts its install runs, in a git
   repository of your own) and try it on your own AerieOS first: the
   Library's **Add your own** reads it from the repository, shows what it
   would fetch and run, and keeps it as Sideloaded. Nothing has to be
   submitted to use it yourself.
   [Submitting to the catalog](https://github.com/aquilaelabs/aerieos/blob/main/docs/submitting.md),
   in AerieOS's docs, goes from an empty folder to a pack worth
   submitting, with a complete example of a tool pack, a coding agent and
   a Docker app.
2. To offer it to everyone, push it to a public repository on github.com,
   gitlab.com or codeberg.org and open an issue here with the form
   **Submit a pack**: a job reads your repository, writes the entry and
   opens the pull request for you ([Submitting a pack](docs/submitting.md)).
3. A maintainer reads it, walks it on a test install and signs it in.
   From then on every install lists it, and a new version is a commit to
   your own repository, which the catalog follows.

## Docs

- [What is in this repository](docs/repository.md)
- [An entry](docs/entries.md): each field of an index entry
- [What an entry downloads, and what holds it](docs/downloads.md)
- [Who stands behind an entry](docs/makers.md): the tiers and the maker
- [Whose an entry is](docs/ownership.md)
- [The format and its versions](docs/format.md): what the format promises, and how older AerieOS releases keep reading it
- [How a pin moves](docs/pins.md)
- [Submitting a pack](docs/submitting.md): the form, what its job answers, the review and its proof, later versions, and the manual way
- [For the maintainers](docs/maintainers.md): signing, the repository's settings, the day of a release
