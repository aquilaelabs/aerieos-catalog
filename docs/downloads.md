# What an entry downloads, and what holds it

## What an entry's downloads are held to

Whatever an entry fetches from somewhere else is held to something the
entry itself carries: the sha256 of the exact file, its publisher's
signature under a key the entry carries, a git commit, or for a container
image its digest. The entry is held in turn by the commit the index pins
and by the index's signature, so nothing rests on what a vendor serves on
the day of an install. One word says where an entry stands:

| `held` | What it means |
|---|---|
| `pinned` | Every download it makes is held that way, and its install steps run with no network. |
| `installer` | The same for everything it declares, and its pinned installer downloads the rest by itself. The entry says what, in one sentence (`online`). |
| `open` | Anything else: a download checked only against its own origin, a tag with no digest, steps that run with the network and say nothing. |

**The catalog holds no `open` entry.** The check works the word out from
the manifest with AerieOS's own reading (`packformat.held`), holds the
entry's `held` to it, and refuses one that reads `open` or says no word,
naming the part that is held to nothing. It is one mechanism for a
toolchain AerieOS ships and for anybody's pack: nothing in the check or
the tools knows a vendor. AerieOS's docs/tool-packs.md,
[Declared downloads](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md#declared-downloads),
has every shape a manifest can write.

### Images by digest

A Docker app names every image in its `compose.yml` by the digest of what
is pulled: `name:tag@sha256:` and the digest's 64 hex digits. A node pulls
and runs that manifest whatever the registry serves under the tag later,
and the tag beside it is what a person reads. For an image built for
several platforms the digest is the manifest list's, so one line serves
amd64 and arm64. AerieOS's own services name their images the same way in
their pack's `images`. `tools/pins.py --catalog DIR pin NAME` gives an
image written with its tag alone its digest.

## What an install downloads

An entry pins a pack's own files. What the pack's install then takes from
somewhere else is declared in its manifest (`install.fetch`): each
download's `https` address, the file inside the pack it is kept as, and
what holds it, the sha256 of what the address answers or its publisher's
signature under a key the manifest carries. One may be named for a
platform. AerieOS fetches each and holds it, and the install steps then
run with no network, so a pinned commit pins everything the install
brings. A pack whose installer must download the rest by itself says so
in one sentence (`install.online`), which is the one way its steps keep
the network, and reads `installer`.

The check holds a third party's pack to that before a maintainer reads it,
with the installer of each AerieOS release the catalog serves, driven from
a checkout of it by `tools/offline-install.py`. That release's own code
fetches the pack at its pin and holds it to the entry's sha256, validates
its manifest, fetches what it declares and holds each download, cuts the
network, and runs the install steps and the verify command, on the check's
own runner. Nothing of the mechanism is written here a second time, so a
pack passes exactly when an install of that release would install it. A
step that reaches for anything the manifest did not declare fails there,
with what to declare. A coding agent's pack is held to one thing more: every
option and verb its manifest names (its launch words, its resume and
respawn verbs) is looked for in the installed program's own `--help`, so a
pin cannot move to a version that dropped one while the install still
answers `--version`. An option a program takes and its help leaves out is
vouched for by a maintainer in `options-unlisted.json`, with where its maker
documents it. A pack whose install needs nothing from outside
declares nothing and passes the same way.

No step keeps a way to root. A hosted runner's account has sudo without a
password, so the install is started with `no_new_privs` set wherever the
runner can cut the network that way, and always for a pack whose steps
keep the network; where only root can make the network namespace, the
release's own `nodes/bb-netcut` makes it and sets `no_new_privs` before it
runs the step as the account. The installs run in a job of their own, with
no secret and no token that can write, and the job that reads the entries
runs no third party's code: a pack that deceives the process installing it
changes nothing of what is said of its entry.

To run it before submitting, with a checkout of AerieOS at a release the
catalog serves (`tools/aerieos-checkouts.sh` makes one of each):

```sh
tools/offline-install.py --aerieos CHECKOUT FOLDER
```
