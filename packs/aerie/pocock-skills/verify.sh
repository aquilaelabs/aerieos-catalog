#!/bin/sh
# The install counts when every skill the manifest lists is there with its
# SKILL.md and his license beside it.
set -eu
dir="$(cd "$(dirname "$0")" && pwd)"
for n in tdd diagnosing-bugs codebase-design domain-modeling prototype grilling grill-me grill-with-docs teach to-questionnaire wait-what writing-for-agents; do
    [ -f "$dir/skills/$n/SKILL.md" ] || { echo "no skill $n at $dir/skills" >&2; exit 1; }
    [ -f "$dir/skills/$n/LICENSE" ] || { echo "skill $n is without its license" >&2; exit 1; }
done
echo "12 skills, each with its license"
