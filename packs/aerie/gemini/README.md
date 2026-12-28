# Gemini

Google's coding agent is Antigravity CLI (`agy`), which is where a personal
Google account's Gemini runs since June 2026. Like every coding agent,
it comes from the catalog: this pack brings its program and its adapter (AerieOS's
docs/tool-packs.md, "A coding agent of your own"). Installed from the
Library on a node, Start offers Gemini there like any other agent. It needs
an AerieOS that reads pack framework 8.12; an earlier one installs the pin
before it. Google publishes it for glibc systems, so a node on musl (Alpine)
cannot run it.

- **The program** is a declared download (`install.fetch` in `bbtool.json`):
  the archive of one release for each platform, from Google's own storage,
  each held to the sha256 the manifest carries. AerieOS fetches and checks
  it before the install step, which then only unpacks it, with no network.
  A newer release is a moved pin in the manifest, vetted and signed in the
  catalog: the manifest says where Google states the newest release and its
  sha512 (`track`, `found`), which the tool that proposes a pin reads and
  no install does. The copy a session runs is the node's, which a session
  cannot write, and its own background updater is switched off
  (`AGY_CLI_DISABLE_AUTO_UPDATE`).
- **Its folders**: a session is given its own tree alone, since the program
  runs a command in the first of its folders by name. In a space of several
  repositories its own setting lets it read and edit the others
  (`allowNonWorkspaceAccess`), for that session only. Each session runs its
  own server (`--no-server`), never one shared with another, whose hooks
  would answer for the wrong session.
- **Skills** a space's packs carry are placed in `~/.gemini/config/skills`,
  where it reads them.
- **The briefing** is put into the conversation as a system message by its
  own hook when a conversation starts, and again on the first prompt after
  a restart changed it. Antigravity CLI has no option for one, and its
  rules file (`~/.gemini/GEMINI.md`) is the person's own, which AerieOS
  leaves alone.
- **The guards** hold through its hooks, in `~/.gemini/config/hooks.json`
  under the key `aerieos`, beside any a person keeps there: before every
  tool, on a prompt and at the stop. It has no hook after a summary and
  none for its permission prompt, so the house rules are not said again
  after one and its dot is never asking.
- **Signing in** is with a Google account. The pack says how its sign-in
  goes (the menu it opens on, how Google's link starts, where the code is
  pasted, the file the sign-in is kept in), so an AerieOS that reads that
  runs it from Gemini's page on the Installed page: Sign in shows the link
  and a field for the code, which a phone can use. On an earlier AerieOS,
  and always if you prefer, the first session shows the link in its
  terminal and the code is pasted back there. The sign-in is kept in
  `~/.gemini/antigravity-cli/antigravity-oauth-token-unified` in your home on that
  node, and the copy the program writes beside it is removed once that one
  is sealed. From 1.6.4 the program reads that file only where the marker of
  its unified sign-in stands beside it (`antigravity-oauth-token-unified-session`,
  empty), and looks for the earlier name otherwise: an account signed in
  before the program wrote the marker read as signed out after the update.
  The pack names the marker, and an AerieOS that reads that (the framework's
  8.14) makes it before the program is asked or run. Sign out ends it with Google (`agy logout`) and removes both. A `GEMINI_API_KEY` in the session's environment, with
  `"modelProvider": "gemini"` in `~/.gemini/antigravity-cli/settings.json`,
  runs it on a key instead.

The adapter was written from Antigravity CLI 1.5.6's documentation, its
install script and its release notes, and its tests hold it to the
payloads those document.
