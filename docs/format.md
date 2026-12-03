# The format and its versions

## The framework's version

The framework a manifest is written in has a version of its own, apart
from AerieOS's, and it moves whenever the framework changes: two numbers,
`X.Y`. X is the pack format, which moves when an older AerieOS could not
run an entry at all (it hides the entry and says what it needs). Y moves
when something is added that an older AerieOS simply leaves out. A
manifest says both, `"format": 2` and `"framework": "2.1"`, its index entry
repeats them, and the check holds what a manifest uses to the version it
says. AerieOS's docs/tool-packs.md lists what each version added and what
an AerieOS from before it does with such an entry.

## The format, and what it promises

A manifest is written in AerieOS's pack format, which has a number and only
grows: a manifest valid at one number is valid at every later one, so
nothing here is rewritten because something was added beside it. A manifest
says the number it needs (`format`, 1 when it says none), its entry repeats
it, and the index's `formats` says which AerieOS first reads each number
past the first. AerieOS's `docs/tool-packs.md` says what each number added.

`aerieos-releases` lists the AerieOS releases the catalog serves. The
check holds every entry to each of them that reads a pin of it, so an
entry is signed only when the oldest install that takes it does so as the
newest does; an entry no listed release reads is refused, since nobody
could install it. Adding something written in a format installs already
read needs no release of AerieOS: it is a signed commit here.

The first AerieOS that reads pack format 5 is the oldest release the
catalog serves. The releases before it are off the list, and nothing here
is kept for them.

### Every key is read by somebody

A key at the top of a pack's manifest that an AerieOS does not read is
passed over by it, never refused: that is how the second number adds a
key. So the check asks each release it is handed which keys of an entry's
newest manifest it left unread, from the first release that can say.

- A key **every** release asked leaves unread was checked by nobody. The
  entry fails until the key is put right (a slip of the hand), starts with
  `x-` (a maker's own, which nobody reads and no later format takes), or
  the AerieOS that reads it is named beside the releases
  (`tools/aerieos-checkouts.sh REF`).
- A key only **some** pass over is the second number at work, and is said
  once as a note.
- A key an AerieOS marks as **going** is said as a note with what replaces
  it. An entry is never touched for it: its pin stays as it is, and moves
  when its maker writes the newer form.

### The manifests each AerieOS keeps

Each AerieOS keeps manifests of every pack format it has read
(`scripts/dashboard/unit/packformat/N/`), and its own tests hold its
readers to them. The check has each release it is handed read the ones
every other keeps, as far as its own format goes. One that an AerieOS
keeps and reads, and another release that reads the same format refuses,
fails: what that manifest says belongs to a new format number. A kept
file that two releases carry and that differs between them fails too,
since a kept manifest is never rewritten. A release is held to this from
the day it is listed; to hold a branch of AerieOS to it before its release
is out, name the branch beside the releases.

### An entry's older pins

From that release on, a pack that moves to a newer pack format keeps
serving the installs that read only the one before. Its earlier manifest
is still in its repository at its earlier commit, so the entry keeps that
pin beside the new one, under `older`, newest first:

```json
{"name": "hexkit", "format": 6, "framework": "6.0", "commit": "89ab...", "sha256": "5e1f...", "held": "pinned",
 "older": [
   {"format": 5, "framework": "5.2", "commit": "0123...", "sha256": "9c4d...",
    "platforms": ["linux/amd64"], "held": "pinned"}
 ]}
```

Each install takes the newest pin whose format it reads. An older pin
says everything that moves with a pin (`format`, `framework`, `commit`,
`sha256`, `platforms`, `label`, `works_with`, `held`, `online`, a recipe's
rev) and nothing the entry says once. The tools write it: a pin in a
newer format than the entry's becomes the newest and the one that was
there moves under `older`.

The check holds this from both sides. Every pin is read at its own commit
by each listed release that reads its format. And nothing is taken away
from a listed release: an entry it could take before a change still
answers it a pin after, or is marked withdrawn. A change that would leave
a listed release with nothing is refused.

A pin goes only when no listed release needs it: once the last release
that read only its format is taken off `aerieos-releases`,
`tools/packs-export.py --catalog DIR --drop-older N` drops the pins
written in format N.

### What an entry is, in one word

From catalog framework 5.5 an entry's `kind` is one of five words (`agent`,
`toolchain`, `pack`, `service`, `app`) that every AerieOS page reads. The
releases listed before it read an entry's kind as a pack, an app or a
service, and a coding agent by `"agent": true`, and their own check holds
an entry to those words. So the index keeps saying it their way while one
of them is listed, and every later AerieOS reads both. Once the last
release from before 5.5 is taken off `aerieos-releases`,
`tools/packs-export.py --catalog DIR --index --kinds` (and `--entry FOLDER
--kinds` for an entry that is not official) writes the word, and every
later write of an entry keeps it.

### At an AerieOS release

Once a release is out, a maintainer lists it:

```sh
tools/aerieos-release.py v0.9.0
```

It adds the tag to `aerieos-releases` and writes into `index.json`'s
`formats` which AerieOS first reads each pack format that release
brought, read from AerieOS at that tag. `--only` takes every other
release off the list. It signs nothing: the index changed, so the sign
workflow is run for the branch, and the branch merged.

### The releases the catalog serves

Which releases stay on the list is a rule the tool applies as a release is
listed, never a maintainer's choice of the day:

- the **stable releases of the two newest minor lines**, every patch of
  each (all of 1.1.x and all of 1.0.x once 1.1.0 is listed);
- the **newest dev build** alone, and only while it is newer than every
  stable release.

So an install has the whole life of the next minor line to upgrade before
the catalog stops promising it anything, and a dev build is served until
the next one or the release it led to. Listing a release takes off what
the rule no longer serves and names each one; a pack format that was first
read by a release taken off is then said to be first read by the next
release still served, which is what a card on an older install names as
what it needs; and an entry's older pins that only those releases read are
dropped with `tools/packs-export.py --catalog DIR --drop-older N`. A tag
the rule would not serve (a patch of a line already off) is refused. Until
the first stable release is listed the rule holds nothing, and the dev
builds listed stay until `--only` takes them off.

### What an AerieOS release may do to the format

A **patch** release (1.0.x) moves neither number of the framework's
version. A **minor** release (1.x) may add keys that an older AerieOS
passes over (the second number) and may bring a new pack format (the
first), and it still reads every older one. A key that is marked as going
stops being read only at a **major** release (2.0), after at least one
minor release carried the mark. A manifest valid at one number is valid at
every later one, whatever the release.

While `aerieos-releases` lists no release, nothing passes for want of
one: the check fails when it is handed no AerieOS and says which command
lists the first, and the pins job says so and does nothing.
