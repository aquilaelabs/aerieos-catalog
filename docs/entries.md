# An entry

An entry pins one manifest and repeats what a card says of it before
anything is fetched:

```json
{"name": "hexkit", "url": "https://github.com/you/hexkit-pack",
 "commit": "89ab...", "sha256": "5e1f...", "tier": "vetted", "withdrawn": false,
 "about": "Looks inside binaries: dumps, strings, headers.",
 "platforms": ["linux/amd64", "linux/arm64"],
 "format": 5, "framework": "5.2", "maker": "Hexkit Project",
 "held": "pinned", "topics": ["devtools"], "added": "2026-11-20"}
```

| Key | What it is |
|---|---|
| `name`, `about`, `maker`, `kind`, `agent` | The entry's own, from its manifest: what it is and who its tool is by. `kind` is what the entry is in one word, `agent`, `toolchain`, `pack`, `service` or `app`, as AerieOS reads it off the manifest ([What an entry is](https://github.com/aquilaelabs/aerieos/blob/main/docs/tool-packs.md#what-an-entry-is)); a tool pack says none. An entry written before the word says `"kind": "app"` for a Docker app and `"agent": true` for a pack that brings a coding agent, which reads the same. |
| `url`, `path`, `commit`, `sha256` | Where the pack is kept, its folder there, the full commit, and the sha256 of the archive at that commit. |
| `tier`, `withdrawn`, `topics`, `added` | The maintainers' to say: who stands behind it, whether it was withdrawn, one to three of AerieOS's topics, the day it came. |
| `format`, `framework`, `platforms`, `label`, `works_with` | The pinned manifest's: the pack format it needs, the framework's version, where it runs. |
| `held`, `online` | What its downloads are held to: `pinned`, or `installer` with the manifest's sentence ([What an entry's downloads are held to](downloads.md#what-an-entrys-downloads-are-held-to)). |
| `install_rev`, `shipped_rev` | A shipped recipe's rev, so an install fetches the pack only for a newer one. |
| `adapter_rev` | The rev of a shipped coding agent's adapter (how it is launched, hooked and signed in), from pack format 6: an install takes the catalog's adapter in its own row's place only for a higher one that holds the agent to no less. It moves by a pull request a maintainer reads, never with a moved pin. |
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
and one real use of it runs in a shell on the node. For a Docker app it is
`tools/proof/app-walk.sh`: the Library keeps it at its pin, New container
makes a container from its panel as it stands, its Build brings it up, the
app answers on its port, and Remove takes it off again. For a service an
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
a service, a Docker app) is walked once, when it is first added or its
manifest is written for another pack format or edited by a person: a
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
them (catalog framework 7.9) then lists a pin without one only on an
install started with its dev switch, marked unproven; every other install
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
entry; `--index` does it for every shipped pack. A submission kept in a
repository of its own writes its entry as
[Submitting to the catalog](https://github.com/aquilaelabs/aerieos/blob/main/docs/submitting.md)
shows. Either way the check reads the entry back as an install does and
refuses whatever the folder does not say.
