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
