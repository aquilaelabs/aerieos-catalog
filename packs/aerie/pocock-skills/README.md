# Matt Pocock's skills

Twelve agent skills from Matt Pocock's
[Skills for Real Engineers](https://github.com/mattpocock/skills), as he
wrote them. The skills are his, under the MIT license (Copyright (c) 2026
Matt Pocock); this pack is only how an AerieOS fetches them. It needs an
AerieOS that reads pack format 7.11.

- **What is fetched** is the archive of his repository at one commit
  (`install.fetch` in `bbtool.json`), held to the sha256 the manifest
  carries. The install step unpacks it with no network, keeps the folders
  of the skills the manifest lists, puts his `LICENSE` in each, and removes
  the rest. Nothing of a skill is edited in the pack.
- **The notes.** Most skills carry a `note` in the manifest: a few lines on
  how the skill is used on AerieOS (which `aerie` verb stands where it
  names an issue tracker, where its files go). AerieOS puts the note at the
  head of the copy a session reads, in a block that says it is the
  packager's; his text follows whole. The notes are AerieOS's words, not
  his.
- **A newer commit of his** is a moved pin in the manifest, read and signed
  in the catalog like any other.
- **Which skills, and why these.** `tdd`, `diagnosing-bugs`, `codebase-design`,
  `domain-modeling`, `prototype`, `grilling`, `grill-me`, `grill-with-docs`,
  `teach`, `to-questionnaire`, `wait-what` and `writing-for-agents`: the
  ones that need nothing outside this pack. A skill of his that asks for
  another (`grill-me` for `grilling`, `grill-with-docs` for `grilling` and
  `domain-modeling`, `tdd` for `codebase-design`) finds it here.
- **What is left out.** His setup skill and the skills that file work in an
  issue tracker it configures (`to-spec`, `to-tickets`, `triage`,
  `wayfinder`, `implement`, `implement-spec`, `ask-matt`): a space on
  AerieOS keeps its own roadmap and bugs. `handoff`, which
  leaves its document in the machine's temporary folder, where the next
  session on a node does not look: AerieOS's own handing-on skill puts the
  state on the space's record. `code-review`, `research`, `retro`,
  `improve-codebase-architecture`, `wizard` and `pr`, which lean on one
  coding agent's own features, a desktop, or work credited to others. His
  repository has them all.
- **What some of them write.** `domain-modeling` keeps a `GLOSSARY.md` and
  `docs/adr/` in the space's tree, and `teach` and `to-questionnaire` write
  their notes there. Where a skill and a house rule disagree, the rule
  holds.

Like any pack from the Library it is off for every space until the space
switches it on, under Toolchains and skills in its settings.
