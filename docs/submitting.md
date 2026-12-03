# Submitting a pack

The whole of it, with a worked example of a tool pack, a coding agent and
a Docker app, is [Submitting to the catalog](https://github.com/aquilaelabs/aerieos/blob/main/docs/submitting.md).
In short:

1. Write the pack in the framework (AerieOS's docs/tool-packs.md) and try
   it on an install of your own: the Library's **Add your own** reads it,
   shows what it would fetch and run, and keeps it as Sideloaded.
2. Open a pull request that adds one entry to `index.json`: the pack's
   repository, the commit to pin, and the sha256 of `git archive
   --format=tar COMMIT | sha256sum` at that commit (of the pack's folder,
   with a `path`), with what the manifest says repeated: its `maker`, its
   `format` and `framework`, and `held`, the word **Look** shows for your
   pack. It must read `pinned` or `installer`: declare what your install
   downloads. Never change `index.sig`: it is the maintainers'.
   Your entry and nothing else: a pull request that also touches another
   owner's entry, Aerie's own, or any other file here is refused by the
   check ([Whose an entry is](ownership.md)). A later pin needs no
   pull request of yours: the catalog looks at your repository's default
   branch every day and takes it from there
   ([How a pin moves](pins.md)).
3. The vetting check (`.github/workflows/check.yml`,
   `tools/catalog-check.py`) fetches each entry the pull request changes
   at its pin, checks the commit and the sha256, and reads its manifest
   with AerieOS's own readers, so it passes exactly when an install would
   take it; `whose.yml` says whose the entry is, by `main`'s rules. Run it
   first (python and git are all it needs):

   ```sh
   tools/aerieos-checkouts.sh > /tmp/releases
   mapfile -t releases < /tmp/releases
   python3 tools/catalog-check.py "${releases[@]}" --changed-from origin/main
   ```

4. A maintainer reads what it runs, installs it on every system it names,
   runs AerieOS's scanners over it, marks it vetted, signs the index and
   merges. A push to main checks every entry and the signature.

A pack found wanting later is marked `withdrawn: true` in the next signed
index, and every install that holds it says so on its bell.
