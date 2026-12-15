#!/usr/bin/env python3
"""A submission made with the issue form Submit a pack, read as data: what
the submit workflow runs to turn an issue into an index entry on a branch,
and what it says back.

    tools/submission.py look --work DIR --aerieos CHECKOUT   the issue (ISSUE_BODY, ISSUE_NUMBER, ISSUE_AUTHOR,
                                                             OPEN_SUBMISSIONS in the environment) read and held
                                                             to its shape, the repository fetched at its default
                                                             branch (or at the commit the builder's file
                                                             names), and the entry written into
                                                             this catalog's index.json by AerieOS's own entry
                                                             writer. Exit 0 with the entry written; 3 with the
                                                             reason, in sentences, in DIR/answer.md
    tools/submission.py checked --work DIR --log FILE --code N
                                                             what the catalog's check said of the entry, added
                                                             to DIR/answer.md and DIR/review.md: exit 0 when it
                                                             passed, 3 when it did not
    tools/submission.py held --from REF                      the tree's HEAD against REF: exit 0 when the change
                                                             is one third party's entry added at the end of the
                                                             index, as a submission starts, and nothing else

Everything in an issue is somebody's text. None of it reaches a shell: the
workflow hands it over in the environment, and here each field is held to
a pattern before it is used for anything. An address is https, on one of
FORGES, and names an account and a repository and nothing more; a folder
is a plain relative path; a maker is one printable line; an attachment is
one of GitHub's own attachment addresses. What is fetched is bounded
(FETCH_MOST, PACK_MOST, POINTER_MOST and the counts beside them), and
nothing fetched is run: the repository is read from git's objects and
never checked out.

The builder's file. The Library's pack builder writes one small JSON file
a submitter may attach, a pointer and never the pack's files (POINTER is
its format's number, and docs/submitting.md says the format):

    {"aeriepack": 1, "repository": "https://github.com/you/hexkit-pack",
     "path": "hexkit", "commit": "<40 hex>", "manifest": {...}}

Where one is attached, the repository, the folder and the commit are read
from it, each held to the same pattern a typed field is, and that commit
is the one pinned, provided it is on the repository's default branch or
under one of its tags. `manifest` is the builder's copy of what was typed,
kept so the builder can open it again: it is compared with the
repository's manifest at that commit, a difference is said on the issue
key by key, and the repository's is what is pinned. A key this does not
know is passed over. Nothing in the file is installed or run.

The entry is not typed here. AerieOS's entry writer (its
scripts/dashboard/catalogentry.py: said_at reads the folder at its commit
as an install fetches it, entry_with places the pin) writes it from the
manifest, at tier vetted, which is how a submission starts, with no proof:
no ordinary install lists it until a maintainer has walked it and stamped
the walk (prove.py).

DIR/answer.md is what the submitter reads on the issue: each refusal a
sentence that says what to change. DIR/review.md is what a maintainer
reads on the pull request: what was fetched and from where, what the pack
fetches and runs in the words Look uses, what its downloads are held to,
whose it is, and what this job did not do. What a manifest says is shown
there as code, so nothing in it is a link, a mention or a heading.
"""
import argparse
import hashlib
import io
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tarfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CATALOG_ROOT") or os.path.dirname(HERE)
SELF = ("https://github.com/aquilaelabs/aerieos-catalog", "https://github.com/aquilaelabs/builderbot-catalog")
# The forges a submission's repository may be on: public ones whose
# addresses read https://HOST/ACCOUNT/REPOSITORY.
FORGES = ("github.com", "gitlab.com", "codeberg.org")
REPOSITORY = re.compile(r"https://(" + "|".join(re.escape(h) for h in FORGES) + r")/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9][A-Za-z0-9._-]{0,99})")
FOLDER = re.compile(r"[a-z0-9][A-Za-z0-9._-]{0,79}(/[a-z0-9][A-Za-z0-9._-]{0,79}){0,3}")
ACCOUNT = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
ATTACHED = re.compile(r"https://github\.com/user-attachments/files/[0-9]{1,12}/[A-Za-z0-9][A-Za-z0-9._-]{0,99}\.(?:json|txt)")
# The builder's file's format, the number its `aeriepack` key says.
POINTER = 1
COMMIT = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
LABEL = "submission"
# The form's fields, by the heading GitHub writes above each answer
# (.github/ISSUE_TEMPLATE/submit-a-pack.yml, held to these by the tests).
FIELDS = {"repository": "The pack's repository", "folder": "The folder it is in", "kind": "What it is", "maker": "Who makes the tool",
          "package": "The file from the builder"}
KINDS = {"A tool pack": "pack", "A coding agent": "agent", "A Docker app": "app"}
# The bounds. An issue's text, the repository as fetched, the pack's own
# archive and its files, and the builder's file.
BODY_MOST = 20_000
FETCH_MOST = 64 * 2**20
FETCH_SECONDS = 120
PACK_MOST = 8 * 2**20
PACK_FILES = 500
POINTER_MOST = 256 * 2**10
# What a new entry may say: the keys the entry writer writes for one.
ENTRY_KEYS = {"name", "kind", "agent", "url", "commit", "path", "sha256", "tier", "withdrawn", "about", "platforms", "format", "label", "maker",
              "framework", "works_with", "held", "online", "added"}
AGAIN = "When that is done, close this issue and reopen it: the job reads it again from the start."


class Refused(Exception):
    """A submission that is not taken: the sentences its submitter reads."""

    def __init__(self, *sentences):
        super().__init__(" ".join(sentences))
        self.sentences = list(sentences)


# ---- what is shown ----------------------------------------------------------
def shown(text, most=200):
    """Somebody's text as code on one line: nothing in it is a link, a
    mention, a heading or the end of the code it is shown as."""
    s = "".join(c if c.isprintable() else " " for c in str(text)).replace("`", "'")
    s = " ".join(s.split())
    return "`" + (s[:most] + ("..." if len(s) > most else "") or " ") + "`"


def words(run):
    """A step's words, as one line of code."""
    return shown(" ".join(str(w) for w in run) if isinstance(run, list) else run, 300)


# ---- the issue --------------------------------------------------------------
def answers(body):
    """{heading: answer} of an issue the form wrote: each `### Heading`
    with the text under it, an answer left empty read as none."""
    out, at = {}, None
    for ln in str(body).replace("\r\n", "\n").split("\n"):
        m = re.fullmatch(r"### (.{1,80})", ln.rstrip())
        if m:
            at = m.group(1).strip()
            out[at] = []
        elif at is not None:
            out[at].append(ln)
    done = {}
    for k, v in out.items():
        text = "\n".join(v).strip()
        done[k] = "" if text in ("_No response_", "None") else text
    return done


def repository_of(text, what):
    """(address, host, account) of a repository somebody named, in the
    issue or in the builder's file: held to one pattern, wherever it was
    said."""
    url = str(text).strip().removesuffix("/").removesuffix(".git")
    m = REPOSITORY.fullmatch(url)
    if not m or m.group(3) in (".", "..") or url.lower() in SELF:
        raise Refused(f"{what} is {shown(url, 120)}, which is not an address this job fetches.",
                      f"Give your pack's own public repository as https://HOST/ACCOUNT/REPOSITORY and nothing after it, on one of {', '.join(FORGES)}: "
                      "no branch, no folder (that has a field of its own), no address with a name and password in it.",
                      "A pack on another forge is submitted the manual way (docs/submitting.md).")
    return url, m.group(1), m.group(2)


def folder_of(text, what):
    """A pack's folder somebody named, "" for the repository's root."""
    folder = str(text).strip().strip("/")
    if folder in (".", "(the root)"):
        folder = ""
    if folder and (not FOLDER.fullmatch(folder) or ".." in folder.split("/")):
        raise Refused(f"{what} is {shown(folder, 120)}, which is not a plain path inside a repository.",
                      "Name the folder that holds the manifest, as it reads from the repository's root (for example packs/hexkit), "
                      "or leave it empty for a pack at the root.")
    return folder


def read(body, number, author, others=()):
    """The submission an issue makes: {number, author, url, host, account,
    folder, kind, maker, package}, each held to its pattern. `others` are
    the numbers of the open submissions of the same account."""
    if not re.fullmatch(r"[1-9][0-9]{0,8}", str(number)):
        raise Refused("This run was not started for an issue.")
    if not ACCOUNT.fullmatch(str(author)):
        raise Refused("The account that opened this issue has a name this job does not read.")
    earlier = sorted(int(n) for n in others if re.fullmatch(r"[1-9][0-9]{0,8}", str(n)) and int(n) < int(number))
    if earlier:
        raise Refused(f"You have another submission open, #{earlier[0]}: one at a time for an account.",
                      "Close that one, or wait until it is merged, then close this issue and reopen it.")
    if len(str(body).encode("utf-8", "replace")) > BODY_MOST:
        raise Refused(f"The issue's text is over {BODY_MOST // 1000} KB, which is more than the form's five answers come to.",
                      "Keep the answers to what the form asks: the pack itself stays in your repository.")
    said = answers(body)
    missing = [h for k, h in FIELDS.items() if h not in said]
    if missing:
        raise Refused(f"This issue does not have the form's headings ({', '.join(missing)} missing), so it was not read.",
                      "Open a new issue with the form Submit a pack and leave its headings as they are.")
    url, host, account = repository_of(said[FIELDS["repository"]], "The repository")
    folder = folder_of(said[FIELDS["folder"]], "The folder")
    kind = KINDS.get(said[FIELDS["kind"]].strip())
    if not kind:
        raise Refused(f"What it is reads {shown(said[FIELDS['kind']], 60)}.", f"Pick one of the form's own: {', '.join(KINDS)}.")
    maker = said[FIELDS["maker"]]
    if not (maker and len(maker) <= 60 and maker.isprintable() and maker == " ".join(maker.split())):
        raise Refused("Who makes the tool is one line of up to 60 characters: the organization or the person the tool itself is by, "
                      "as your manifest's maker says it.")
    package = ""
    if said[FIELDS["package"]]:
        found = [u for u in re.findall(r"https://[^\s)\]>\"']+", said[FIELDS["package"]])]
        if len(found) != 1 or not ATTACHED.fullmatch(found[0]):
            raise Refused("The builder's file field holds something other than one file attached to this issue.",
                          "Drag the one file the Library's pack builder gave you into that field (its name ends .json) and let GitHub upload it, "
                          "or leave the field empty: the file is optional, and it is never the pack's own files, which stay in your repository.")
        package = found[0]
    return {"number": int(number), "author": str(author), "url": url, "host": host, "account": account, "folder": folder, "kind": kind,
            "maker": maker, "package": package}


# ---- the repository ---------------------------------------------------------
def _limits():
    resource.setrlimit(resource.RLIMIT_FSIZE, (FETCH_MOST, FETCH_MOST))


def _git(repo, *args, binary=False, timeout=60):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=not binary, check=False, timeout=timeout,
                          env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
                               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ASKPASS": "true", "HOME": repo})


def fetch(url, repo, local=False, commit=""):
    """The repository at `url`, fetched into the bare repository `repo`
    and never checked out: the commit to pin. With no `commit`, its default
    branch's newest commit alone. With one (the builder's file's), the
    default branch and the tags with their history, and that commit where
    it is on the default branch or under a tag; anywhere else it is
    refused, since a forge answers for commits that are no branch's. Over
    https and nothing else (`local`, a test's word, reads a repository on
    disk), with no credential to offer, no file written past FETCH_MOST and
    FETCH_SECONDS to answer in."""
    os.makedirs(repo, exist_ok=True)
    if _git(repo, "init", "-q", "--bare", ".").returncode != 0:
        raise Refused("This job could not make room to fetch your repository. A maintainer will look at the run.")
    allow = ["-c", "protocol.allow=never", "-c", f"protocol.{'file' if local else 'https'}.allow=always", "-c", "core.hooksPath=/dev/null",
             "-c", "credential.helper="]
    what = ["--no-tags", url, "+HEAD:refs/heads/default", "+refs/tags/*:refs/tags/*"] if commit else ["--depth", "1", "--no-tags", url, "+HEAD:refs/heads/default"]
    try:
        r = subprocess.run(["git", "-C", repo, *allow, "fetch", "-q", *what], capture_output=True, text=True,
                           check=False, timeout=FETCH_SECONDS, preexec_fn=_limits,
                           env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
                                "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ASKPASS": "true", "GIT_LFS_SKIP_SMUDGE": "1", "HOME": repo})
    except subprocess.TimeoutExpired:
        raise Refused(f"{shown(url, 120)} did not answer within {FETCH_SECONDS} seconds.",
                      "A pack's repository is small (a manifest and the scripts its install runs); " + AGAIN) from None
    if r.returncode != 0:
        raise Refused(f"{shown(url, 120)} could not be fetched at its default branch.",
                      "It has to be public, to exist under exactly that address, to have at least one commit, and to be under "
                      f"{FETCH_MOST // 2**20} MB as fetched: the tool itself is downloaded from its maker at install, and is not kept in the pack's repository.",
                      AGAIN)
    head = _git(repo, "rev-parse", "refs/heads/default").stdout.strip()
    if not COMMIT.fullmatch(head):
        raise Refused(f"{shown(url, 120)} answered no commit at its default branch.", AGAIN)
    if not commit:
        return head
    there = _git(repo, "cat-file", "-e", f"{commit}^{{commit}}").returncode == 0
    if there and (_git(repo, "merge-base", "--is-ancestor", commit, "refs/heads/default").returncode == 0
                  or _git(repo, "tag", "--contains", commit).stdout.strip()):
        return commit
    raise Refused(f"The builder's file names commit {commit[:12]}, which is not on your repository's default branch (now at {head[:12]}) or under any tag of it.",
                  "A pin is taken only from a branch or a tag, so push that commit to the default branch or tag it; or make the file again from what the "
                  "default branch holds; or take the file out of the issue, and the default branch's newest commit is read.", AGAIN)


def files_at(repo, commit, folder):
    """(archive's sha256, {path inside the folder: sha256 of its bytes}):
    the pack's folder at the commit, as `git archive --format=tar COMMIT
    [FOLDER]` gives it, read in memory. The sha256 is the one an entry
    pins."""
    if folder and _git(repo, "cat-file", "-e", f"{commit}:{folder}").returncode != 0:
        raise Refused(f"Your repository has no folder {shown(folder, 120)} at its default branch (commit {commit[:12]}).",
                      "Name the folder that holds the manifest as it reads from the repository's root, or leave the field empty for a pack at the root.",
                      AGAIN)
    r = _git(repo, "archive", "--format=tar", commit, *([folder] if folder else []), binary=True, timeout=120)
    if r.returncode != 0:
        raise Refused("The pack's folder could not be read at the commit that was fetched. A maintainer will look at the run.")
    if len(r.stdout) > PACK_MOST:
        raise Refused(f"The pack's folder comes to {len(r.stdout) / 2**20:.1f} MB at commit {commit[:12]}, over the {PACK_MOST // 2**20} MB a pack is held to.",
                      "A pack is a manifest and the scripts its install runs: the program itself is a download the manifest declares "
                      "(install.fetch, each with its address and sha256), fetched from its maker at install.", AGAIN)
    files, at = {}, (folder + "/") if folder else ""
    with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r:") as tar:
        for member in tar:
            if not member.isfile():
                continue
            f = tar.extractfile(member)
            files[member.name[len(at):] if member.name.startswith(at) else member.name] = hashlib.sha256(f.read() if f else b"").hexdigest()
    if len(files) > PACK_FILES:
        raise Refused(f"The pack's folder holds {len(files)} files, over the {PACK_FILES} a pack is held to.",
                      "Keep the pack in a folder of its own, with its manifest and its scripts and nothing else, and name that folder.", AGAIN)
    return hashlib.sha256(r.stdout).hexdigest(), files


def manifest_of(files, kind):
    """The manifest's file a folder holds, held to what the form said the
    pack is: bbapp.json for a Docker app, bbtool.json for anything else."""
    has_app, has_tool = "bbapp.json" in files, "bbtool.json" in files
    if not (has_app or has_tool):
        raise Refused("The folder holds no bbtool.json and no bbapp.json at the commit that was fetched.",
                      "A pack's folder is the one its manifest is at the top of: name that folder (or leave the field empty when the manifest "
                      "is at the repository's root), and push the manifest to the default branch if it is on another.", AGAIN)
    if kind == "app" and not has_app:
        raise Refused("The form says it is a Docker app, and the folder holds a bbtool.json, which is a tool pack's or a coding agent's manifest.",
                      "Pick what it is in the form's third field, or name the folder that holds bbapp.json and compose.yml.", AGAIN)
    if kind != "app" and not has_tool:
        raise Refused("The folder holds a bbapp.json, a Docker app's manifest, and the form says it is something else.",
                      "Pick A Docker app in the form's third field.", AGAIN)
    return "bbapp.json" if kind == "app" else "bbtool.json"


# ---- the builder's file -----------------------------------------------------
def download(url, most=POINTER_MOST, opener=urllib.request.urlopen):
    """The bytes an attachment's address answers, POINTER_MOST at most."""
    if not ATTACHED.fullmatch(url):
        raise Refused("The attached file is not one of GitHub's own attachments, so it was not fetched.")
    try:
        with opener(urllib.request.Request(url, headers={"User-Agent": "aerieos-catalog-submission"}), timeout=60) as r:
            data = r.read(most + 1)
    except (OSError, ValueError):
        raise Refused("The builder's file could not be downloaded from the issue.",
                      "Attach it again (drag the file into its field and wait for the upload to finish), or leave the field empty.",
                      AGAIN) from None
    if len(data) > most:
        raise Refused(f"The attached file is over {most // 2**10} KB, and the builder's file is a pointer of a few KB: an address, a folder, a commit "
                      "and a copy of the manifest.",
                      "The pack's own files are never attached: they stay in your repository. Attach the builder's .json file, or leave the field empty.", AGAIN)
    return data


def _no_constant(word):
    raise ValueError(word)


def pointed(data):
    """What the builder's file says: {url, host, account, folder, commit,
    manifest}, each held as a typed field is. `manifest` is its copy of the
    manifest, or None where it carries none. Keys it does not know are
    passed over."""
    try:
        doc = json.loads(data.decode("utf-8"), parse_constant=_no_constant)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise Refused("The attached file is not JSON, so it is not the builder's file.",
                      "Attach the .json file the Library's pack builder gave you as it is, or leave the field empty.", AGAIN) from None
    if not isinstance(doc, dict) or doc.get("aeriepack") != POINTER or isinstance(doc.get("aeriepack"), bool):
        raise Refused(f'The attached file does not say "aeriepack": {POINTER}, so it is not a builder\'s file this job reads.',
                      "Attach the .json file the Library's pack builder gave you (docs/submitting.md, The builder's file, says what is in it), "
                      "or leave the field empty.", AGAIN)
    url, host, account = repository_of(doc.get("repository") if isinstance(doc.get("repository"), str) else "", "The repository in the builder's file")
    folder = folder_of(doc.get("path") if isinstance(doc.get("path"), str) else "", "The folder in the builder's file")
    commit = doc.get("commit")
    if not (isinstance(commit, str) and COMMIT.fullmatch(commit)):
        raise Refused("The builder's file names no commit: a full one, 40 characters of 0-9 and a-f.",
                      "Push the pack to your repository, make the file again in the builder so it names the commit, or leave the field empty.", AGAIN)
    manifest = doc.get("manifest")
    if manifest is not None and not isinstance(manifest, dict):
        raise Refused("The builder's file carries a manifest that is no JSON object.", "Make the file again in the builder, or leave the field empty.", AGAIN)
    return {"url": url, "host": host, "account": account, "folder": folder, "commit": commit, "manifest": manifest}


def manifest_differs(copy, repo, commit, folder, name):
    """The top-level keys in which the builder's copy of a manifest is not
    the repository's at the commit, sorted; None where the repository's
    could not be read as JSON (which the entry writer then says)."""
    r = _git(repo, "show", f"{commit}:{folder + '/' if folder else ''}{name}")
    try:
        theirs = json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        theirs = None
    if not isinstance(theirs, dict):
        return None
    return sorted(k for k in set(copy) | set(theirs) if copy.get(k) != theirs.get(k))


# ---- the entry --------------------------------------------------------------
class Writer:
    """AerieOS's entry writer and its reading of a pack, loaded from a
    checkout of a release: one checkout to a process."""

    def __init__(self, checkout):
        dash = os.path.join(os.path.abspath(checkout), "scripts", "dashboard")
        if not os.path.isfile(os.path.join(dash, "catalogentry.py")):
            raise Refused("This job found no AerieOS with an entry writer to write your entry with. A maintainer will look at the run.")
        if dash not in sys.path:
            sys.path.insert(0, dash)
        import catalogentry  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        import packformat  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        import toolpacks  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        self.catalogentry, self.packformat, self.toolpacks = catalogentry, packformat, toolpacks
        try:
            with open(os.path.join(checkout, "VERSION"), encoding="utf-8") as f:
                self.version = f.read().strip()
        except OSError:
            self.version = ""

    def __call__(self, source, url, commit, sha256, folder, kind):
        """(entry, read, why): the entry of the pack fetched from `source`
        (its address; a test's is a repository on disk) and said to be at
        `url`, and what Look reads of it ({manifest, held, downloads})."""
        pin, own, why = self.catalogentry.said_at(source, commit, sha256, folder, "app" if kind == "app" else "pack")
        if why:
            return None, None, why
        entry, _said = self.catalogentry.entry_with(None, pin, own, "vetted", url, folder)
        if not folder:
            entry.pop("path", None)
        look = {}
        if kind != "app":
            got = self.toolpacks.fetch(source, commit, (), sha256, folder)
            if got.get("error"):
                return None, None, got["error"]
            look = {"manifest": got.get("manifest") or {}, "held": got.get("held") or {}, "downloads": got.get("downloads")}
        return entry, look, ""


def entry_refused(entry, sub, index):
    """Why an entry the writer wrote is not proposed, as sentences, or
    None: held to what a submission starts as and to the index it joins."""
    name = str(entry.get("name") or "")
    for p in index.get("packs") or []:
        if not isinstance(p, dict):
            continue
        if str(p.get("url") or "").rstrip("/").lower() == sub["url"].lower() and str(p.get("path") or "").strip("/") == sub["folder"]:
            return [f"This pack is in the catalog already, as {shown(p.get('name'), 60)}.",
                    "A newer commit needs no submission: the catalog looks at your repository's default branch every day and takes it from there (docs/pins.md)."]
        if p.get("name") == name:
            return [f"The catalog already has an entry named {shown(name, 60)}, from another repository.",
                    "An entry's name is its manifest's name, and each is one pack's: give yours a name of its own in the manifest.", AGAIN]
    if entry.get("held") not in ("pinned", "installer"):
        return ["Its install reads open: something it downloads is held to nothing the manifest carries, and the catalog holds no open entry.",
                "Declare each download in the manifest (install.fetch, with its address and sha256), so the steps run with no network; or, where the "
                "maker's own installer downloads the rest, say so in a sentence (install.online). AerieOS's docs/tool-packs.md, Declared downloads, "
                "shows both, and the Library's Look on your own install shows the same word.", AGAIN]
    said, form = " ".join(str(entry.get("maker") or "").split()), sub["maker"]
    if not said:
        return ["Your manifest names no maker, and an entry says who its tool is by.", 'Add "maker" to the manifest: the organization or the person '
                "the tool itself is by.", AGAIN]
    if said.casefold() != form.casefold():
        return [f"The form says the tool is by {shown(form, 60)} and your manifest says {shown(said, 60)}.",
                "The entry says what the manifest says. Correct whichever is wrong: the manifest in your repository, or the field in this issue.", AGAIN]
    agent = entry.get("agent") is True or entry.get("kind") == "agent"
    if (sub["kind"] == "agent") != agent and sub["kind"] != "app":
        return [("The form says it is a coding agent, and its manifest brings none (no agent block)." if sub["kind"] == "agent" else
                 "Its manifest brings a coding agent, and the form says it is a tool pack."),
                "Pick what it is in the form's third field, so the maintainers walk it as what it is.", AGAIN]
    return None


def index_with(root, entry):
    """index.json of the catalog at `root` with `entry` added at its end,
    every other byte as it was written: the index before."""
    path = os.path.join(root, "index.json")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    idx = json.loads(text)
    if json.dumps(idx, indent=1) + "\n" != text:
        raise Refused("The catalog's index is not written as its tools write it, so nothing was added to it. A maintainer will look at the run.")
    idx["packs"].append(entry)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(idx, f, indent=1)
        f.write("\n")
    return idx


# ---- what a maintainer reads ------------------------------------------------
def review(sub, commit, sha256, files, entry, look, package, version, app=None):
    """The pull request's words: what was fetched, the entry, what the pack
    fetches and runs, what holds its downloads, whose it is, and what this
    job did not do."""
    folder, url = sub["folder"], sub["url"]
    at = f" {folder}" if folder else ""
    out = [f"A pack submitted with the form in #{sub['number']}. Closes #{sub['number']}.", "",
           "## What was fetched", "",
           f"- The repository {shown(url, 120)}: commit `{commit}`" + (f", folder {shown(folder, 120)}." if folder else ", the pack at its root."),
           f"- The entry pins that commit and the sha256 of its archive there, `{sha256}`. To check it: "
           f"`git clone {url} pack && git -C pack archive --format=tar {commit}{at} | sha256sum`.",
           f"- {len(files)} files at the pin: " + ", ".join(shown(n, 60) for n in sorted(files)[:40]) + (f" and {len(files) - 40} more." if len(files) > 40 else "."),
           "- The builder's file: " + (package or "none was attached, so the default branch's newest commit was read."), "",
           "## The entry", "",
           f"Written by AerieOS {version or 'at the newest release listed'}'s own entry writer from the manifest at that commit, and added at the end of "
           "`index.json`: nothing else of the index is touched. Tier `vetted`, which is how a submission starts; no proof, so no ordinary install lists it "
           "until it is walked and stamped; no topics, which are a maintainer's to add.", "",
           "```json", json.dumps(entry, indent=1).replace("`", "'"), "```", ""]
    if app is not None:
        out += ["## What it runs", "", "A Docker app: nothing is installed on a node, and what runs is the images its compose file names."]
        out += [f"- image {shown(i, 200)}" for i in app] or ["- its compose file names no image this job could read."]
    else:
        m, held = look.get("manifest") or {}, look.get("held") or {}
        touches = m.get("touches") if isinstance(m.get("touches"), dict) else {}
        out += ["## What it fetches and runs", "", "The manifest at the pin, as the Library's Look reads it. Nothing here was run by this job.", "",
                f"- Its downloads are held to: `{entry.get('held')}`. {shown(held.get('why') or entry.get('online') or '', 400)}"]
        rows = look.get("downloads") if isinstance(look.get("downloads"), list) else m.get("fetch") or []
        out.append(f"- It declares {len(rows)} download(s)" + (":" if rows else ": its steps fetch nothing AerieOS holds for them."))
        for d in rows[:30]:
            if isinstance(d, dict):
                how = f"sha256 `{str(d.get('sha256'))[:64]}`" if SHA256.fullmatch(str(d.get("sha256") or "")) else f"its publisher's signature ({shown(d.get('keys') or d.get('held') or 'no key named', 60)})"
                out.append(f"  - {shown(d.get('url'), 300)} to {shown(d.get('to'), 80)}, held to {how}" + (f", for {shown(d.get('platform'), 30)}" if d.get("platform") else ""))
        if len(rows) > 30:
            out.append(f"  - and {len(rows) - 30} more, in the manifest.")
        steps = m.get("steps") if isinstance(m.get("steps"), list) else []
        out.append(f"- Its install runs {len(steps)} step(s)" + (", behind the network cut" if entry.get("held") == "pinned" else ", with the network, as its manifest says") + (":" if steps else "."))
        out += [f"  - {words(s)}" for s in steps[:20]]
        if m.get("verify"):
            out.append(f"- Its verify: {words(m['verify'])}")
        verbs = m.get("verbs") if isinstance(m.get("verbs"), dict) else {}
        out.append(f"- It gives sessions {len(verbs)} verb(s)" + (":" if verbs else "."))
        out += [f"  - {shown(k, 40)}: {words((v or {}).get('run') if isinstance(v, dict) else v)}" for k, v in sorted(verbs.items())[:20]]
        hosts = touches.get("hosts") if isinstance(touches.get("hosts"), list) else []
        out.append("- The hosts it says it reaches: " + (", ".join(shown(h, 80) for h in hosts[:20]) if hosts else "none named") + ".")
        out.append("- Root: " + ("it says a step needs root (`touches.root`). Read which, and why." if touches.get("root") else "it asks for none."))
        if m.get("system"):
            out.append(f"- System packages it names: {shown(json.dumps(m.get('system')), 300)}")
        if entry.get("agent") is True or entry.get("kind") == "agent":
            out.append("- It brings a coding agent: its adapter (how it is launched, hooked and signed in) is in the manifest's `agent` block, and is read whole before it is walked.")
    same = sub["host"] == "github.com" and sub["account"].lower() == sub["author"].lower()
    out += ["", "## Whose it is", "",
            f"- The repository is under {shown('https://' + sub['host'] + '/' + sub['account'] + '/', 120)}, and that account is the entry's owner from here on: "
            "nobody else's change moves it.",
            f"- The issue was opened by the GitHub account {shown(sub['author'], 40)}: " +
            ("the same account." if same else "not the account the repository is under (another account, an organization, or another forge). "
             "Hear from the repository's owner before it is taken."),
            f"- Who the tool is by, in the manifest and in the form: {shown(entry.get('maker'), 60)}. That the pack fetches the tool from that maker's own "
            "addresses is read off the downloads above.", "",
            "## What this job did and did not do", "",
            "- It ran nothing of the pack: no step, no verify, no verb, no image. The repository was read from git's objects and never checked out.",
            "- Nothing was installed, so nothing was scanned. Its install in a sandbox is the check workflow's job `installs`, and the scan of what it "
            "installs is a maintainer's, on a dev instance (docs/maintainers.md, Reviewing a submission).",
            "- It signed nothing: `index.sig` here is the earlier index's, and the check's job `signed` is red until the sign workflow has run for this branch.",
            "- The check workflow and `whose` do not start by themselves on a pull request this job opens. Close and reopen it to run them here."]
    return "\n".join(out) + "\n"


def images_of(repo, commit, folder):
    """The images a Docker app's compose file names at the pin."""
    r = _git(repo, "show", f"{commit}:{folder + '/' if folder else ''}compose.yml")
    return re.findall(r"^\s*image:\s*(\S+)\s*$", r.stdout, re.M)[:40] if r.returncode == 0 else []


# ---- the commands -----------------------------------------------------------
def _write(work, name, text):
    os.makedirs(work, exist_ok=True)
    with open(os.path.join(work, name), "w", encoding="utf-8") as f:
        f.write(text)


def refusal(sentences):
    return ("This submission was not taken as it is. Nothing of it was added to the catalog.\n\n" + "\n".join(f"- {s}" for s in sentences) +
            "\n\nHow a submission is read, and what each of these sentences means: docs/submitting.md in this repository.\n")


def look(work, env, writer, catalog=None, local=False, opener=urllib.request.urlopen):
    """The whole look at one issue: the entry written into the catalog's
    index, with DIR/review.md and DIR/submission.json beside it, or
    Refused."""
    catalog = catalog or ROOT
    sub = read(env.get("ISSUE_BODY", ""), env.get("ISSUE_NUMBER", ""), env.get("ISSUE_AUTHOR", ""), (env.get("OPEN_SUBMISSIONS") or "").split())
    notes, pointer, package = [], None, ""
    if sub["package"]:
        pointer = pointed(download(sub["package"], opener=opener))
        for key, what in (("url", "repository"), ("folder", "folder")):
            if pointer[key].lower() != sub[key].lower():
                notes.append(f"The form names the {what} {shown(sub[key] or '(the root)', 120)} and the builder's file names {shown(pointer[key] or '(the root)', 120)}: "
                             "the file's is the one that was read.")
        sub.update({k: pointer[k] for k in ("url", "host", "account", "folder")})
    try:
        repo = os.path.join(work, "repository")
        shutil.rmtree(repo, ignore_errors=True)
        source = env.get("SUBMISSION_SOURCE") if local else sub["url"]
        commit = fetch(source, repo, local, pointer["commit"] if pointer else "")
        sha256, files = files_at(repo, commit, sub["folder"])
        name = manifest_of(files, sub["kind"])
        if pointer:
            package = "attached. The repository, the folder and the commit are the ones it names, and the commit is on the default branch or under a tag."
            package += "".join(" " + n for n in notes)
            differs = manifest_differs(pointer["manifest"], repo, commit, sub["folder"], name) if pointer["manifest"] is not None else None
            if differs:
                few = ", ".join(shown(k, 60) for k in differs[:12]) + (f" and {len(differs) - 12} more" if len(differs) > 12 else "")
                notes.append(f"The builder's file carries a copy of the manifest that is not your repository's {name} at commit {commit[:12]}: they differ in {few}. "
                             "The repository's is the one that is pinned and installed; the file's copy is used for nothing. If the builder's is the one you "
                             "meant, push it and submit the file again.")
                package += f" Its copy of the manifest differs from the repository's in {few}; the repository's is what is pinned."
            elif differs == []:
                package += " Its copy of the manifest says what the repository's says, key for key."
            else:
                package += " Its copy of the manifest was not compared (it carries none, or the repository's is not JSON)."
        entry, read_as, why = writer("file://" + repo if local else sub["url"], sub["url"], commit, sha256, sub["folder"], sub["kind"])
        if why:
            raise Refused(f"AerieOS {getattr(writer, 'version', '') or 'at the newest release'} does not take the pack as it is at commit {commit[:12]}: {shown(why, 1500)}",
                          "That is the sentence the Library's Add your own shows for the same pack on an install of your own, where it is quickest to put right "
                          "(AerieOS's docs/tool-packs.md says what each key is).", AGAIN)
        with open(os.path.join(catalog, "index.json"), encoding="utf-8") as f:
            refused = entry_refused(entry, sub, json.load(f))
        if refused:
            raise Refused(*refused)
    except Refused as e:
        # What the builder's file said beside the form is said with a refusal too.
        raise Refused(*e.sentences, *notes) from None
    index_with(catalog, entry)
    app = images_of(repo, commit, sub["folder"]) if sub["kind"] == "app" else None
    _write(work, "review.md", review(sub, commit, sha256, files, entry, read_as or {}, package, getattr(writer, "version", ""), app))
    _write(work, "submission.json", json.dumps({**sub, "commit": commit, "sha256": sha256, "name": entry["name"], "notes": notes,
                                                "pinned": "the commit the builder's file names" if pointer else "the newest commit of its default branch"},
                                               indent=1) + "\n")
    return entry


def checked(work, log, code):
    """What the catalog's check said of the entry, for the submitter and
    for the maintainer: whether it passed."""
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    fails = [ln[4:].strip() for ln in lines if ln.startswith("FAIL")]
    last = next((ln for ln in reversed(lines) if re.search(r"\d+ problem\(s\)$", ln)), "")
    try:
        with open(os.path.join(work, "submission.json"), encoding="utf-8") as f:
            sub = json.load(f)
    except (OSError, ValueError):
        sub = {}
    if code != 0 or fails or not last:
        said = [f"The catalog's check does not pass on your entry (commit {str(sub.get('commit'))[:12]}). In its own words:"]
        said += [shown(ln, 900) for ln in fails[:12]] or ["it ended without saying why; a maintainer will look at the run."]
        said += ["The same check runs on your machine before you submit again (docs/submitting.md, Run the check yourself).", AGAIN]
        _write(work, "answer.md", refusal(said))
        return False
    _write(work, "answer.md",
           f"Your pack was read at commit `{sub.get('commit')}` ({sub.get('pinned')}), its entry was written from its manifest as {shown(sub.get('name'), 60)}, "
           "and the catalog's check passes on it for every AerieOS release the catalog serves.\n\n"
           + "".join(f"- Note: {n}\n" for n in (sub.get("notes") or [])[:6]) + ("\n" if sub.get("notes") else "") +
           "What happens now:\n\n"
           "- A pull request holding that entry alone is opened by this job, and is linked here.\n"
           "- A maintainer reads what the pack fetches and runs, installs and walks it on a test install, and scans what it installs.\n"
           "- When that passes, the maintainers sign the index and merge, and this issue closes. From then on a newer commit of your repository "
           "is taken by the catalog itself (docs/pins.md): you open nothing for an update.\n\n"
           "Nothing of the pack was run by this job, and nothing is offered to any install yet.\n")
    with open(os.path.join(work, "review.md"), "a", encoding="utf-8") as f:
        f.write(f"- The catalog's check passed on this branch before it was opened, entries and whose: {shown(last.strip(), 200)}\n")
    return True


def held(ref, root=None):
    """Why HEAD of the catalog at `root` is more than one submission's
    entry on top of `ref`, each a sentence; [] when that is all it is."""
    root = root or ROOT
    names = _git(root, "diff", "--name-only", "--no-renames", ref, "HEAD").stdout.split()
    if names != ["index.json"]:
        return [f"the change touches {', '.join(names) or 'nothing'}: a submission's is index.json alone"]
    try:
        was, now = (json.loads(_git(root, "show", f"{r}:index.json").stdout) for r in (ref, "HEAD"))
    except ValueError:
        return ["an index could not be read"]
    why = []
    if {k: v for k, v in was.items() if k != "packs"} != {k: v for k, v in now.items() if k != "packs"}:
        why.append("the index says something else beside its entries")
    if now.get("packs", [])[:-1] != was.get("packs") or not now.get("packs"):
        return [*why, "the change is not one entry added at the end of the index, every other as it was"]
    e = now["packs"][-1]
    if not isinstance(e, dict):
        return [*why, "the added entry is no entry"]
    extra = sorted(set(e) - ENTRY_KEYS)
    if extra:
        why.append(f"the added entry says {', '.join(extra)}, which a submission's does not")
    m = REPOSITORY.fullmatch(str(e.get("url") or ""))
    if not m or str(e.get("url")).lower() in SELF:
        why.append("the added entry's repository is not a third party's on a forge this job reads")
    if e.get("tier") != "vetted" or e.get("withdrawn") is not False:
        why.append("the added entry is not at tier vetted and offered, as a submission starts")
    if not (COMMIT.fullmatch(str(e.get("commit") or "")) and SHA256.fullmatch(str(e.get("sha256") or ""))):
        why.append("the added entry pins no full commit and sha256")
    if e.get("path") is not None and not FOLDER.fullmatch(str(e.get("path"))):
        why.append("the added entry's folder is no plain path")
    if any(isinstance(p, dict) and p.get("name") == e.get("name") for p in was.get("packs", [])):
        why.append("the index already had an entry of that name")
    return why


def main(argv):
    ap = argparse.ArgumentParser(prog="submission.py")
    sp = ap.add_subparsers(dest="verb", required=True)
    a_look = sp.add_parser("look")
    a_look.add_argument("--work", required=True)
    a_look.add_argument("--aerieos", required=True)
    a_checked = sp.add_parser("checked")
    a_checked.add_argument("--work", required=True)
    a_checked.add_argument("--log", required=True)
    a_checked.add_argument("--code", required=True, type=int)
    a_held = sp.add_parser("held")
    a_held.add_argument("--from", dest="ref", required=True)
    a = ap.parse_args(argv)
    if a.verb == "look":
        try:
            entry = look(a.work, os.environ, Writer(a.aerieos))
        except Refused as e:
            _write(a.work, "answer.md", refusal(e.sentences))
            for s in e.sentences:
                print("refused  " + s)
            return 3
        print(f"wrote the entry {entry['name']} at {entry['commit'][:12]}")
        return 0
    if a.verb == "checked":
        return 0 if checked(a.work, a.log, a.code) else 3
    why = held(a.ref)
    for ln in why:
        print("FAIL  " + ln)
    if not why:
        print("one submission's entry, added at the end of the index, and nothing else")
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
