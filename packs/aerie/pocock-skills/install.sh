#!/bin/sh
# Matt Pocock's skills for AerieOS: the skills this pack lists, taken out of
# the archive of his repository the manifest declares (install.fetch in
# bbtool.json), unchanged. AerieOS fetched that archive at one commit and
# held it to the sha256 the manifest carries before this ran, so nothing
# here downloads anything: the step runs with no network. A newer commit of
# his is a moved pin in the manifest, read and signed in the catalog like
# any other, and never a change to this file. His license goes with every
# skill, as it asks.
set -eu

dir="$(cd "$(dirname "$0")" && pwd)"
archive="$dir/dl/skills.tar.gz"
[ -f "$archive" ] || { echo "the archive this pack declares is not at $archive" >&2; exit 1; }

rm -rf "$dir/src" "$dir/skills"
mkdir -p "$dir/src" "$dir/skills"
tar -xzf "$archive" -C "$dir/src" --strip-components=1
[ -f "$dir/src/LICENSE" ] || { echo "the archive holds no LICENSE" >&2; exit 1; }
cp "$dir/src/LICENSE" "$dir/LICENSE"

# One skill: its folder as he keeps it, under its own name, with his license.
take() {
    [ -f "$dir/src/skills/$1/$2/SKILL.md" ] || { echo "the archive holds no skill $1/$2" >&2; exit 1; }
    mv "$dir/src/skills/$1/$2" "$dir/skills/$2"
    cp "$dir/LICENSE" "$dir/skills/$2/LICENSE"
}
take engineering tdd
take engineering diagnosing-bugs
take engineering codebase-design
take engineering domain-modeling
take engineering prototype
take productivity grilling
take productivity grill-me
take engineering grill-with-docs
take productivity teach
take productivity to-questionnaire
take productivity wait-what
take productivity writing-for-agents

rm -rf "$dir/src" "$archive"
echo "Matt Pocock's skills are at $dir/skills"
