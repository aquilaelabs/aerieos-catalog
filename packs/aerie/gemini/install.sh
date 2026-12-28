#!/bin/sh
# Gemini's program for AerieOS: Google's Antigravity CLI (agy), unpacked from
# the archive the manifest declares for this machine (install.fetch in
# bbtool.json). AerieOS fetched that archive from Google's own storage and
# held it to the sha256 the manifest carries before this ran, so nothing
# here downloads anything: the step runs with no network. A newer release
# is a moved pin in the manifest, vetted and signed in the catalog like any
# other, and never a change to this file.
set -eu

dir="$(cd "$(dirname "$0")" && pwd)"
# Google publishes no build for a musl system (Alpine), and its own installer
# refuses one: the glibc build cannot load there, so that is said here.
for musl in /lib/ld-musl-*.so.1; do
    [ ! -e "$musl" ] || { echo "Antigravity CLI needs a glibc system: Google publishes no build for musl (Alpine)" >&2; exit 1; }
done
archive="$dir/dl/cli.tar.gz"
[ -f "$archive" ] || { echo "the archive this pack declares for this machine is not at $archive" >&2; exit 1; }

mkdir -p "$dir/bin"
tar -xzf "$archive" -C "$dir/bin" antigravity
mv -f "$dir/bin/antigravity" "$dir/bin/agy"
chmod 0755 "$dir/bin/agy"
rm -f "$dir/dl/cli.tar.gz"
echo "Antigravity CLI is at $dir/bin/agy"
