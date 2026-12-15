# An entry

An entry is one thing the catalog lists: a line of `index.json` that pins
one pack (a manifest and the files beside it) at one commit, and repeats
what a card says of it before anything is fetched. The words used here are
defined in AerieOS's
[Words these pages use](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md#words-these-pages-use).

```json
{"name": "hexkit", "url": "https://github.com/you/hexkit-pack",
 "commit": "89ab...", "sha256": "5e1f...", "tier": "vetted", "withdrawn": false,
 "about": "Looks inside binaries: dumps, strings, headers.",
 "platforms": ["linux/amd64", "linux/arm64"],
 "format": 5, "framework": "7.10", "maker": "Hexkit Project",
 "held": "pinned", "topics": ["devtools"], "added": "2026-11-20"}
```

| Key | What it is |
|---|---|
| `name`, `about`, `maker` | The entry's own, from its manifest: what it is and who its tool is by. |
| `kind`, `agent` | What the entry is, as the index says it today: `"kind": "app"` for a Docker app, `"kind": "service"` for one of AerieOS's own services, `"agent": true` for a pack that brings a coding agent, and neither for a toolchain or a tool pack. AerieOS reads the five kinds off these ([What an entry is](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md#what-an-entry-is)). The check that reads the index before it is signed takes no other `kind`. |
| `url`, `path`, `commit`, `sha256` | Where the pack is kept, its folder there, the full commit, and the sha256 of the archive at that commit. |
| `tier`, `withdrawn`, `topics`, `added` | The maintainers' to say: who stands behind it, whether it was withdrawn, one to three of AerieOS's topics, the day it came. |
| `format`, `framework`, `platforms`, `label`, `works_with` | The pinned manifest's: the pack format it needs, the framework's version, where it runs. |
| `held`, `online` | What its downloads are held to: `pinned`, or `installer` with the manifest's sentence ([What an entry's downloads are held to](downloads.md#what-an-entrys-downloads-are-held-to)). |
| `shipped_rev` | A shipped toolchain's recipe's rev, so an install fetches the pack only for a newer one. |
| `install_rev`, `adapter_rev` | Only in the older pins of AerieOS's own coding agents, written in pack format 5 or 6, when such an agent carried an install recipe and an adapter of its own, each with a rev. From pack format 7 every coding agent is a whole pack, installed like any other, and its pin says neither. |
| `older` | The pins it keeps for releases that read only an earlier pack format ([An entry's older pins](format.md#an-entrys-older-pins)). |
| `proof`, `proven` | That this pin was walked on a running AerieOS, and the last pin that was ([Its proof](#its-proof)). |

## Its proof

Nothing reaches an ordinary install from here until it is proven. A pin is
proven when a scripted walk of it on a running AerieOS passed and its
result is kept: `proofs/NAME/COMMIT.json` holds the walk, the build it ran
on, the pack it walked and each step's verdict (what the walk saw on the
way, a terminal's rows or an account's name, stays with whoever walked
it), and the pin says `proof`: the walk and its revision, the AerieOS
build, the day, and the sha256 of the kept result, so the index's
signature covers it. For a coding agent the walk is AerieOS's
`tools/proof/agent-walk.sh`: a session starts, the agent's hooks are heard
during a turn, the conversation is resumed beside a running session and
the resumed agent says the directory it is in, and each session ends.
For a toolchain or a tool pack it is `tools/proof/pack-walk.sh`: the
Library's own job installs it, its row says how its download was checked,
and each `use` its own manifest carries runs in an empty folder of a
session on the node (for one of AerieOS's own that carries none, the one
use AerieOS's `config/proofs/uses.json` names). For a Docker app it is
`tools/proof/app-walk.sh`: the Library keeps it at its pin, New container
makes a container from its panel as it stands, its Build brings it up, the
app is asked as its own `check` says, and Remove takes it off again. For a service an
AerieOS release carries it is `tools/proof/service-walk.sh`: its Install
deploys it, its container runs, and one real use of it passes.

`tools/prove.py NAME RESULT.json` stamps a pin, and stamps only what the
walk walked: the pack installed on the node at the pin's own commit, or,
for a pack an AerieOS release carries itself, a folder whose digest is the
pin's folder's. A walk of one manifest never stamps another, and a result
that missed a step stamps nothing.

The entry keeps its last proven pin under `proven`, written as an older
pin is. What a moved pin says of its proof depends on what the entry is. A
coding agent is walked at every pin: when its pin moves, by hand or by the
scheduled job, the moved pin carries no proof until it is walked itself,
and `proven` stays where it was. Anything else (a toolchain, a tool pack,
a service, a Docker app) is walked once, when it is first added, and again
only when its manifest is edited by a person or written for another pack
format or framework version: a
later pin the scheduled job moves (a newer version and what it is held
to, nothing else) is held by what that move is held to (its publisher's
checksum or signature, the waiting period, the scan of a moved image or
download), so
its proof goes with it, with `of` naming the commit that was walked, and
the moved pin is the proven one. The entry writer carries a proof only
when it is told the entries are moved pins (`--moved`, the scheduled
job's word).
The check holds a proof with `of` to that commit's kept result, and
refuses one on a coding agent. An index that carries proofs says `proofs`, and an AerieOS that reads
them (framework 7.9) then lists a pin without one only on an install with
dev features on, marked unproven; every other install
takes the entry at its proven pin, and an entry with none is not listed
there. An earlier AerieOS reads every pin as it did.

The check holds each proof to its kept result, the result to the pin, and
the proven pin to the proof that made it; it refuses a proof left on a pin
that moved, and an entry that was proven and names no proven pin.

## Its history

Beside its manifest a folder may keep `history.json`: what each version
the entry has served changed, the newest first, with the maker's notes for
exactly that version and where they came from
([What an update changed](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md#what-an-update-changed)).
An install reads it at the pin the index names when a person presses
Update, and shows the entries between the version installed and the one
served. It is the folder's own file, so the entry's `sha256` covers it.

The tool that moves a pin writes its entry ([How a pin moves](pins.md)), so
nobody types it for a pack kept here. It is only ever added to: the check
holds every pull request's history to the one the pin before it had, and
refuses one that rewrites or drops what an earlier version said.

## Writing an entry

Nobody types the entry of a pack kept here. `tools/packs-export.py
--catalog DIR --entry FOLDER`, from a checkout of AerieOS, reads the
folder's own manifest at the commit as an install reads it and writes the
entry; `--index` does it for every shipped pack. It writes the entry of a
folder under this repository's `packs/` and of nothing else. The entry of
a pack kept in a repository of its own is written by the submit job, with
the same writer ([Submitting a pack](submitting.md)); typed by hand, it is
held to [The manual way](submitting.md#the-manual-way). Either way the
check reads the entry back as an install does and refuses whatever the
folder does not say.

A new entry of a third party's (any tier but `official` and `aerie`)
is asked for more than an install asks, by the rule the newest AerieOS
release listed carries: a toolchain or a tool pack carries `install.verify`
and `use`, a Docker app carries `check`, and each names what it is under
with an `https` link. An entry the index already held is not asked.
