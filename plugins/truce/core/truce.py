"""truce core: one command-line entry for hook and state commands (Python 3.9, stdlib only).

    truce.py hook                          hook event JSON on stdin, hook JSON (or nothing) on stdout
    truce.py approve <a> <b> --lead <name> [--scope repo]
                                           Bridge text on stdin; stores the Pair as bridged, as a Repo Bridge with
                                           --scope repo (prints the Bridge file path)
    truce.py propose <a> <b>               JSON: the proposed Lead and its reason (stored_lead and stored_scope: the
                                           Lead and scope of the Bridge in effect here, if any)
    truce.py draft <a> <b> --lead <name>   JSON: the drafted Bridge text, its tokens and whether it is over the cap
    truce.py edit <a> <b> --instruction <words>
                                           JSON: the Bridge in effect here rewritten per the instruction, with the Lead
                                           it reports and the Bridge's scope (stores nothing)
    truce.py show <a> <b>                  the record in effect here as JSON, with its scope and Bridge file path
    truce.py status                        JSON: pending Clashes, Stale Bridges, missing or empty Bridge files, corrupt
                                           files moved aside, unreadable Repo Bridge records left in place,
                                           unavailable count, Bridge and Allow counts
    truce.py allow <a> <b>                 mark the Pair as needing no Bridge (prints nothing)
    truce.py detect <a> <path-a> <b> <path-b>
                                           run the Detector for a Pair now and store its Verdict
                                           (the hook starts this detached)

Environment: CLAUDE_PLUGIN_DATA (state folder), CLAUDE_PROJECT_DIR (the folder the session started in; project
skills are found from there, falling back to the working directory when it is unset), CLAUDE_CONFIG_DIR (Claude Code's config folder, default ~/.claude), TRUCE_INTERNAL=1 (hooks exit at once),
CI (no Detector), TRUCE_CLAUDE (the `claude` command line; tests use a stub),
TRUCE_TIMEOUT (seconds per model call, default 120; for tests), TRUCE_NOW (epoch seconds; for tests),
TRUCE_MANAGED_DIR (Claude Code's managed settings directory; for tests).
"""
import contextlib
import datetime
import functools
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote

WINDOWS = os.name == "nt"

# --- Platform ------------------------------------------------------------------
# The only places truce differs by OS: file locks, how child processes are started and killed.

if WINDOWS:
    import msvcrt

    def lock_file(f, blocking=True):
        """Lock byte 0 of an open file; False if not blocking and another process holds it."""
        while True:
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                return True
            except OSError:
                if not blocking:
                    return False
                time.sleep(0.02)

    def unlock_file(f):
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def lock_file(f, blocking=True):
        """flock the open file; False if not blocking and another process holds it."""
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
            return True
        except OSError:
            if blocking:
                raise
            return False

    def unlock_file(f):
        fcntl.flock(f, fcntl.LOCK_UN)


def group_kwargs(detached=False):
    """Popen arguments that start a child in its own process group, with no console window: a detached child
    gets no console at all (Windows ignores CREATE_NO_WINDOW alongside DETACHED_PROCESS, so it is not added)."""
    if WINDOWS:
        console = subprocess.DETACHED_PROCESS if detached else subprocess.CREATE_NO_WINDOW
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | console}
    return {"start_new_session": True}


def kill_group(proc):
    """Kill a child started with group_kwargs and everything it started."""
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        proc.kill()
    else:
        os.killpg(proc.pid, signal.SIGKILL)


# --- Skill resolution -------------------------------------------------------


def managed_dir():
    """Claude Code's managed settings directory (TRUCE_MANAGED_DIR overrides it, for tests)."""
    override = os.environ.get("TRUCE_MANAGED_DIR")
    if override:
        return override
    if WINDOWS:
        return r"C:\Program Files\ClaudeCode"
    return "/Library/Application Support/ClaudeCode" if sys.platform == "darwin" else "/etc/claude-code"


def project_dirs(cwd):
    """cwd up to the repo root (the folder holding .git); only cwd itself when no repo root is above it."""
    dirs = []
    d = os.path.abspath(cwd)
    while True:
        dirs.append(d)
        if os.path.exists(os.path.join(d, ".git")):
            return dirs
        parent = os.path.dirname(d)
        if parent == d:
            return dirs[:1]
        d = parent


def main_checkout(root):
    """The main checkout of a linked git worktree whose `.git` file is at root, or None (not a worktree, or a
    bare repository's). Its gitdir is `<main>/.git/worktrees/<name>`, whose `commondir` file points at `<main>/.git`."""
    try:
        with open(os.path.join(root, ".git"), encoding="utf-8") as f:
            line = f.readline().strip()
        if not line.startswith("gitdir:"):
            return None
        gitdir = os.path.join(root, line[len("gitdir:"):].strip())
        with open(os.path.join(gitdir, "commondir"), encoding="utf-8") as f:
            common = os.path.normpath(os.path.join(gitdir, f.readline().strip()))
    except (OSError, UnicodeDecodeError):  # no .git file (a folder, or none), no commondir (a submodule), or garbage
        return None
    return os.path.dirname(common) if os.path.basename(common) == ".git" else None


def _read_json_file(path):
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def config_dir():
    """Claude Code's config folder: CLAUDE_CONFIG_DIR, else ~/.claude."""
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def enabled_plugin_roots(cwd, sub="skills"):
    """[(plugin name, `sub` folder)] for plugins that are enabled, at their installed version only."""
    home = config_dir()
    layers = [os.path.join(home, "settings.json")]
    dirs = project_dirs(cwd)
    for d in reversed(dirs):
        layers += [os.path.join(d, ".claude", "settings.json"), os.path.join(d, ".claude", "settings.local.json")]
    enabled = {}  # plugin@marketplace -> bool; later layers (project, local) override earlier ones
    for layer in layers:
        flags = _read_json_file(layer).get("enabledPlugins")
        if isinstance(flags, dict):
            enabled.update({k: v is True for k, v in flags.items()})
    plugins = _read_json_file(os.path.join(home, "plugins", "installed_plugins.json")).get("plugins")
    if not isinstance(plugins, dict):
        return []
    here = [os.path.realpath(d) for d in dirs]
    roots = []
    for key in sorted(plugins):
        if not enabled.get(key) or not isinstance(plugins[key], list):
            continue
        entries = [e for e in plugins[key] if isinstance(e, dict) and e.get("installPath")]
        # a project entry for this repo wins
        scoped = [e for e in entries if e.get("projectPath") and os.path.realpath(e["projectPath"]) in here]
        unscoped = [e for e in entries if not e.get("projectPath")]
        chosen = (scoped or unscoped or [None])[-1]
        if chosen:
            roots.append((key.split("@")[0], os.path.join(chosen["installPath"], sub)))
    return roots


def project_start(cwd):
    """Where project skills are searched from: CLAUDE_PROJECT_DIR, the folder the session started in, as
    Claude Code does. The hook event's cwd follows `cd`, so it is only the fallback (tests, manual runs)."""
    return os.environ.get("CLAUDE_PROJECT_DIR") or cwd


@functools.lru_cache(maxsize=None)
def _roots(cwd, sub):
    """Cached, so one command reads the settings files once however many names it resolves."""
    start = project_start(cwd)
    dirs = project_dirs(start)
    if sub == "skills" and not os.path.isdir(os.path.join(dirs[-1], ".claude", "skills")):
        # Claude Code 2.1.277+: a worktree with no .claude/skills at its root loads the main checkout's instead
        dirs[-1] = main_checkout(dirs[-1]) or dirs[-1]
    roots = [("", os.path.join(managed_dir(), ".claude", sub)),
             ("", os.path.join(config_dir(), sub))]
    roots += [("", os.path.join(d, ".claude", sub)) for d in dirs]
    return tuple(roots + [(plugin + ":", folder) for plugin, folder in enabled_plugin_roots(start, sub)])


def skill_roots(cwd):
    """[(name prefix, folder)] in Claude Code's precedence: managed, personal, project (from project_start up to the
    repo root), plugins."""
    return _roots(cwd, "skills")


def agent_roots(cwd):
    """The same roots for agent definitions (`<root>/<agent>.md`), plugin agents prefixed `plugin:`."""
    return _roots(cwd, "agents")


def frontmatter_skills(path):
    """The `skills:` list of an agent definition's frontmatter (block or inline list); [] when absent."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    if not lines or lines[0].strip() != "---":
        return []
    skills, in_list = [], False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if in_list and line.strip().startswith("-"):
            skills.append(line.strip()[1:].strip().strip("\"'"))
            continue
        in_list = False
        key, _, value = line.partition(":")
        if key.strip() == "skills" and not line.startswith((" ", "\t")):
            value = value.strip()
            if value.startswith("["):
                skills += [v.strip().strip("\"'") for v in value.strip("[]").split(",") if v.strip()]
            elif value:
                skills.append(value.strip("\"'"))
            else:
                in_list = True
    return [n for n in skills if n]


def _exact_entry(root, entry):
    """Whether root holds an entry spelled exactly `entry` (case included)."""
    try:
        return entry in os.listdir(root)
    except OSError:
        return False


def _find(name, roots, relpath):
    """(canonical name, path) of the first existing `<root>/<relpath % base>` for a bare or `plugin:base` name,
    or None. The canonical name is base, `plugin:`-prefixed for plugin roots. A name with a path separator,
    or whose base is empty, `.` or `..`, finds nothing. So does a name whose case differs from the entry on
    disk, on every OS (case-insensitive file systems would otherwise give one skill two names)."""
    if not name or "/" in name or "\\" in name:
        return None
    plugin, _, base = name.rpartition(":")
    if base in ("", ".", ".."):
        return None
    for prefix, root in roots:
        if plugin and prefix != plugin + ":":
            continue
        path = os.path.join(root, relpath % base)
        if os.path.isfile(path) and _exact_entry(root, (relpath % base).split(os.sep)[0]):
            return prefix + base, path
    return None


def resolve_agent_skills(agent_type, cwd):
    """The skills an agent definition preloads, resolved to {canonical name: SKILL.md path}.

    Built-in agents have no definition file, so they (and unknown names) resolve to nothing."""
    found = _find(agent_type, agent_roots(cwd), "%s.md")
    if not found:
        return {}
    return dict(filter(None, (resolve_skill(n, cwd) for n in frontmatter_skills(found[1]))))


def resolve_skill(name, cwd):
    """Return (canonical name, SKILL.md path) for a skill name, or None if no SKILL.md is found.

    `name` is a bare folder name or `plugin:skill`; the canonical name is the folder name, `plugin:`-prefixed
    for plugin skills."""
    return _find(name, skill_roots(cwd), os.path.join("%s", "SKILL.md"))


def resolve_read(file_path, cwd):
    """Resolve a Read of a SKILL.md to (canonical name, path), or None if it is not a skill in a known root.

    The path counts as given (symlinks not followed) when it lies in a root; failing that, when its real path
    is the real path of a skill's SKILL.md in a root (roots often hold symlinks to skills kept elsewhere)."""
    if not file_path or os.path.basename(file_path) != "SKILL.md":
        return None
    path = os.path.normpath(os.path.join(cwd, file_path))
    folder = os.path.dirname(path)
    if not _exact_entry(os.path.dirname(folder), os.path.basename(folder)):
        return None  # wrong case: realpath on Windows returns the on-disk case and would match it below
    roots = skill_roots(cwd)
    for prefix, root in roots:
        if os.path.dirname(folder) == os.path.normpath(root):
            return prefix + os.path.basename(folder), path
    real = os.path.realpath(path)
    for prefix, root in roots:
        try:
            entries = sorted(os.listdir(root))
        except OSError:
            continue
        for entry in entries:
            candidate = os.path.join(root, entry, "SKILL.md")
            if os.path.isfile(candidate) and os.path.realpath(candidate) == real:
                return prefix + entry, candidate
    return None


def resolve_event(event):
    """The skill a hook event loads, as (canonical name, SKILL.md path), or None for anything else."""
    cwd = event.get("cwd") or os.getcwd()
    name, tool = event.get("hook_event_name"), event.get("tool_name")
    tool_input = event.get("tool_input") or {}
    if name == "PreToolUse" and tool == "Skill":
        return resolve_skill(tool_input.get("skill"), cwd)
    if name == "PreToolUse" and tool == "Read":
        return resolve_read(tool_input.get("file_path"), cwd)
    if name == "UserPromptExpansion" and event.get("expansion_type") == "slash_command":
        return resolve_skill(event.get("command_name"), cwd)
    return None


def skill_hash(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


# --- Store -------------------------------------------------------------------


def clock():
    """Seconds since the epoch (TRUCE_NOW overrides it, for tests)."""
    try:
        return float(os.environ["TRUCE_NOW"])
    except (KeyError, ValueError):
        return time.time()


def now():
    return datetime.datetime.fromtimestamp(clock(), datetime.timezone.utc).isoformat(timespec="seconds")


def pair_key(a, b, portable=False):
    """The Pair's file name stem. `:` (from plugin:skill) is kept on macOS and Linux, and encoded on
    Windows, where file names can't contain it. portable encodes it on every OS, for Repo Bridge files
    that are committed and checked out on all of them."""
    a, b = sorted((a, b))
    safe = "-_." if WINDOWS or portable else "-_.:"
    return quote(a, safe=safe) + "+" + quote(b, safe=safe)


class Store:
    """All persistent state, under ${CLAUDE_PLUGIN_DATA}; or, with repo_root set, a repo's Repo Bridges under
    `<repo root>/.claude/truce`, which keeps only Pair records and Bridge files. A repo store is used under the
    global store's lock and never moves or deletes a repo file: an unreadable record is left in place, counted as absent
    and listed in `unreadable` (the working tree is the user's, and the file may be mid-merge). A repo comes from
    whoever wrote it, so a repo path that resolves outside the repo (a symlink) is never read or written."""

    STATES = ("unseen", "no-clash", "clash", "bridged", "allowed")  # a Pair record's state
    SESSION_TTL = 7 * 24 * 3600  # sessions not updated for this long are pruned
    ERROR_LOG_CAP = 1024 * 1024

    def __init__(self, data_dir, repo_root=None):
        self.dir = data_dir
        self.repo_root = repo_root  # set for a repo store only
        self.is_repo = repo_root is not None  # a repo's files are shared across OSes and come from its authors
        self.unreadable = []  # unreadable records a repo store left in place

    def _path(self, *parts):
        return os.path.join(self.dir, *parts)

    def _escapes(self, path):
        """Whether path, in a repo store, resolves outside the repo root."""
        if not self.is_repo:
            return False
        root = os.path.realpath(self.repo_root)
        try:
            return os.path.commonpath([root, os.path.realpath(path)]) != root  # a prefix test fails at `/` or `C:\`
        except ValueError:  # Windows: another drive
            return True

    @contextlib.contextmanager
    def lock(self):
        """Hold the persistent lock file (never renamed or deleted) across a read-modify-write."""
        os.makedirs(self.dir, exist_ok=True)
        with open(self._path("lock"), "a") as f:
            lock_file(f)
            try:
                yield
            finally:
                unlock_file(f)

    def _write(self, path, text):
        """Write via a temp file in the same folder, renamed into place."""
        if self._escapes(path):
            raise OSError("%s resolves outside the repo, so it is not written" % path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            for attempt in range(20):
                try:
                    os.replace(tmp, path)
                    break
                except PermissionError:  # Windows: the target is open in another process (a reader, antivirus)
                    if attempt == 19:
                        raise
                    time.sleep(0.05)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def _read_json(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None

    # Pair records: one JSON file per Pair, the Bridge as Markdown beside it.

    def record_path(self, a, b):
        return self._path("pairs", pair_key(a, b, self.is_repo) + ".json")

    def bridge_path(self, a, b):
        return self._path("pairs", pair_key(a, b, self.is_repo) + ".md")

    def get_record(self, a, b):
        """The Pair's record, or None if there is none. A record that can't be parsed is moved
        to the corrupt folder and logged, and the Pair counts as unseen. Call under the lock."""
        return self._load_record(self.record_path(a, b))

    def all_records(self):
        """Every Pair record on disk, in file order; corrupt ones are moved aside. Call under the lock."""
        folder = self._path("pairs")
        names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        loaded = (self._load_record(os.path.join(folder, n)) for n in names if n.endswith(".json"))
        return [rec for rec in loaded if rec]

    def _load_record(self, path):
        if self._escapes(path):
            return self._reject(path, "resolves outside the repo") if os.path.exists(path) else None
        try:
            rec = self._read_json(path)
        except (ValueError, UnicodeDecodeError) as e:
            return self._reject(path, "not JSON (%s)" % e)
        if rec is None:
            return None
        skills = rec.get("skills") if isinstance(rec, dict) else None
        if not (isinstance(skills, list) and len(skills) == 2 and all(isinstance(n, str) for n in skills)
                and os.path.basename(path) == pair_key(*skills, portable=self.is_repo) + ".json" and rec.get("state") in self.STATES):
            return self._reject(path, "not a Pair record")
        return rec

    def _reject(self, path, why):
        """A record that can't be used counts as absent (returns None): a repo store leaves it in place and lists
        it in unreadable; the global store moves it into the corrupt folder (never overwriting one there) and logs it."""
        if self.is_repo:
            self.unreadable.append(path)
            return None
        os.makedirs(self._path("corrupt"), exist_ok=True)
        dest, n = self._path("corrupt", os.path.basename(path)), 0
        while os.path.exists(dest):
            n += 1
            dest = self._path("corrupt", "%s.%d" % (os.path.basename(path), n))
        os.replace(path, dest)
        self.log_error("corrupt record %s moved to %s: %s" % (os.path.basename(path), dest, why))
        return None

    def corrupt_files(self):
        """Files in the corrupt folder; each stays reported until the user deletes it."""
        folder = self._path("corrupt")
        return [os.path.join(folder, n) for n in sorted(os.listdir(folder))] if os.path.isdir(folder) else []

    @staticmethod
    def new_record(a, b):
        return {
            "skills": sorted((a, b)),
            "state": "unseen",  # one of STATES (Stale is computed, never stored)
            "verdict": None,  # CLASH | NO_CLASH
            "confidence": None,
            "reason": None,
            "verdict_hashes": None,  # {skill: sha256} the Verdict was made against
            "lead": None,
            "bridge_hashes": None,  # {skill: sha256} the Bridge was approved against
            "updated": None,
        }

    def put_record(self, rec):
        rec["updated"] = now()
        a, b = rec["skills"]
        self._write(self.record_path(a, b), json.dumps(rec, indent=2, sort_keys=True) + "\n")

    def get_bridge(self, a, b):
        if self._escapes(self.bridge_path(a, b)):
            return None  # reported like a missing Bridge file
        try:
            with open(self.bridge_path(a, b), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def put_bridge(self, a, b, text):
        self._write(self.bridge_path(a, b), text)

    # Session state: one JSON file per session_id, one entry per agent ("main" when there is no agent_id).

    def _session_path(self, session_id):
        return self._path("sessions", quote(session_id, safe="-_.") + ".json")

    def _session_doc(self, session_id, log=False):
        """The session file's content; a corrupt one reads as empty (logged when log is set). Call under the lock."""
        path = self._session_path(session_id)
        try:
            doc = self._read_json(path)
            why = None if doc is None or isinstance(doc, dict) else "not an object"
        except (ValueError, UnicodeDecodeError) as e:
            doc, why = None, "not JSON (%s)" % e
        if why and log:
            self.log_error("corrupt session state %s read as empty: %s" % (os.path.basename(path), why))
        return doc if isinstance(doc, dict) else {}

    def get_session(self, session_id, agent_id):
        doc = self._session_doc(session_id, log=True)
        s = doc.get("agents", {}).get(agent_id or "main", {})
        return {
            "skills": dict(s.get("skills", {})),  # canonical name -> SKILL.md path
            "injected": list(s.get("injected", [])),  # pair keys whose Bridge was injected
            "nudged": list(s.get("nudged", [])),  # pair keys already Nudged
        }

    def put_session(self, session_id, agent_id, state):
        """Write this session's state and prune sessions not updated for SESSION_TTL. Call under the lock."""
        path = self._session_path(session_id)
        doc = self._session_doc(session_id)  # get_session already logged a corrupt one
        doc.setdefault("agents", {})[agent_id or "main"] = state
        doc["updated"] = now()
        self._write(path, json.dumps(doc, indent=2, sort_keys=True) + "\n")
        folder = self._path("sessions")
        for name in os.listdir(folder):
            other = os.path.join(folder, name)
            if other == path or not name.endswith(".json"):
                continue
            try:
                updated = datetime.datetime.fromisoformat(self._read_json(other)["updated"]).timestamp()
            except (ValueError, TypeError, KeyError, UnicodeDecodeError):
                continue  # not readable session state: left as it is
            if clock() - updated > self.SESSION_TTL:
                os.unlink(other)

    # Error log: one line per failure, capped at ERROR_LOG_CAP (the oldest half is dropped, again if still over).

    def log_error(self, message):
        """Append one line; call while holding the lock."""
        path = self._path("errors.log")
        os.makedirs(self.dir, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (now(), " ".join(clean_text(message).split())[:4096]))  # one line never nears the cap
        if os.path.getsize(path) <= self.ERROR_LOG_CAP:
            return
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines(True)
        while len(lines) > 1 and len("".join(lines).encode()) > self.ERROR_LOG_CAP:
            lines = lines[len(lines) // 2:]
        self._write(path, "".join(lines))

    # Detector in-flight lock: one file per Pair, live until the call timeout has passed.

    def _inflight_path(self, a, b):
        return self._path("inflight", pair_key(a, b))

    def take_inflight(self, a, b, ttl):
        """Take the Pair's in-flight lock unless a live one exists; return its token or None. Call under the lock."""
        path = self._inflight_path(a, b)
        try:
            if time.time() - os.path.getmtime(path) < ttl:
                return None
        except FileNotFoundError:
            pass
        token = "%d-%f" % (os.getpid(), time.time())
        self._write(path, token)
        return token

    def drop_inflight(self, a, b, token):
        """Release the Pair's in-flight lock if it is still ours. Call under the lock."""
        path = self._inflight_path(a, b)
        try:
            with open(path, encoding="utf-8") as f:
                ours = f.read() == token
            if ours:
                os.unlink(path)  # after closing it: Windows can't delete an open file
        except FileNotFoundError:
            pass

    def take_slot(self):
        """Return an open file holding one of the Detector slots, or None if all are taken.

        A slot is a lock on slots/<n>. The Detector inherits the open file, so the slot is held for as long
        as that process lives, and freed however it exits. macOS and Linux only (see start_detector)."""
        os.makedirs(self._path("slots"), exist_ok=True)
        for n in range(DETECTOR_SLOTS):
            f = open(self._path("slots", str(n)), "a")
            if lock_file(f, blocking=False):
                return f
            f.close()
        return None

    def live_inflight(self, ttl):
        """The number of in-flight locks still live. Call under the lock."""
        try:
            names = os.listdir(self._path("inflight"))
        except FileNotFoundError:
            return 0
        t, live = time.time(), 0
        for name in names:
            try:
                live += t - os.path.getmtime(self._path("inflight", name)) < ttl
            except FileNotFoundError:
                pass
        return live


def store():
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        raise SystemExit("truce: CLAUDE_PLUGIN_DATA is not set")
    return Store(data)


def repo_store(cwd):
    """The Repo Bridge store of the git repo the session started in, or None outside a git repo."""
    root = project_dirs(project_start(cwd))[-1]
    if not os.path.exists(os.path.join(root, ".git")):
        return None
    return Store(os.path.join(root, ".claude", "truce"), repo_root=root)


def effective(st, repo, a, b):
    """(record, store holding it, scope) of the Pair as it applies here: a bridged Repo Bridge record wins over
    the global record in every state; otherwise the global record (None when there is none). Call under the lock."""
    if repo:
        rec = repo.get_record(a, b)
        if rec and rec["state"] == "bridged":
            return rec, repo, "repo"
    return st.get_record(a, b), st, "global"


# --- Model calls ---------------------------------------------------------------
# truce's one guarded path to a model. Every prompt (Detector, Lead proposal, drafting,
# shortening, editing) goes through run_claude, and every JSON answer through check_answer.

CLAUDE_FLAGS = ["-p", "--setting-sources", "project,local", "--disable-slash-commands",
                "--tools", "", "--no-session-persistence"]


class ModelCallFailed(Exception):
    """A model call that gave no usable answer: not found, failed, timed out, or failed its schema."""


def call_timeout():
    """Seconds per model call: 120 (TRUCE_TIMEOUT overrides it, for tests)."""
    try:
        return float(os.environ.get("TRUCE_TIMEOUT", "120"))
    except ValueError:
        return 120.0


def session_folder(cwd):
    """The folder `claude -p` creates for cwd under <config>/projects even with --no-session-persistence:
    the real path with every non-alphanumeric turned into '-' (the rule of bench/truce/run.py).
    None when the name is too long, since Claude Code shortens those and we can't tell which is ours."""
    config = config_dir()
    name = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(cwd))
    return os.path.join(config, "projects", name) if len(name) <= 200 else None


def run_claude(prompt):
    """Run one isolated `claude -p` call with the prompt on stdin; return its stdout.

    Isolated: the spec's flags, an empty temp folder as cwd, CLAUDECODE removed and
    TRUCE_INTERNAL=1 set, and a timeout (call_timeout). The command is TRUCE_CLAUDE (a command line,
    default `claude`), its program found on PATH so `claude.exe` and `claude.cmd` work on Windows.
    The temp folder and the session folder the call created for it are removed afterwards.
    Raises ModelCallFailed."""
    command = os.environ.get("TRUCE_CLAUDE") or "claude"
    argv = shlex.split(command)
    program = shutil.which(argv[0]) if argv else None
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    env["TRUCE_INTERNAL"] = "1"
    timeout = call_timeout()
    # realpath: the same name session_folder sees (Windows 8.3 names)
    cwd = os.path.realpath(tempfile.mkdtemp(prefix="truce-call-"))
    try:
        try:
            if not program:
                raise OSError("not on PATH")
            proc = subprocess.Popen([program] + argv[1:] + CLAUDE_FLAGS, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env,
                                    **group_kwargs())
        except OSError as e:
            raise ModelCallFailed("claude command not found or not runnable: %s (%s)" % (command, e))
        try:
            out, err = proc.communicate(prompt.encode(), timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_group(proc)  # the whole group, so no grandchild keeps the pipes open
            proc.communicate()
            raise ModelCallFailed("claude timed out after %gs" % timeout)
        if proc.returncode != 0:
            raise ModelCallFailed("claude exited %d: %s" % (proc.returncode, err.decode(errors="replace")[:300]))
        return out.decode(errors="replace")
    finally:
        session = session_folder(cwd)
        if session:
            shutil.rmtree(session, ignore_errors=True)
        shutil.rmtree(cwd, ignore_errors=True)


def check_answer(text, schema):
    """Decode the JSON object starting at the first `{` of text and check it against schema.

    schema maps each field to a predicate on its value (None when the field is missing).
    Returns the object; raises ModelCallFailed if there is none or any predicate fails."""
    start = text.find("{")
    if start < 0:
        raise ModelCallFailed("no JSON object in answer: %r" % text[:200])
    try:
        obj, _ = json.JSONDecoder().raw_decode(text, start)
    except ValueError as e:
        raise ModelCallFailed("answer is not valid JSON (%s): %r" % (e, text[:200]))
    if not isinstance(obj, dict):
        raise ModelCallFailed("answer is not a JSON object: %r" % text[:200])
    for field, ok in schema.items():
        if not ok(obj.get(field)):
            raise ModelCallFailed("answer field %r is invalid: %r" % (field, obj.get(field)))
    return obj


_ESCAPE_SEQ = re.compile(r"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)?|[@-Z\\-_])")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def clean_text(text):
    """Strip terminal escape sequences and control characters (newlines and tabs kept) from model text."""
    return _CONTROL.sub("", _ESCAPE_SEQ.sub("", text))


# --- Detector ------------------------------------------------------------------

CLASH_THRESHOLD = 0.6
DETECTOR_SLOTS = 2  # Detectors running at once, across all sessions


DETECTOR_PROMPT = """You are a clash detector for AI-agent skills. Two SKILL.md files are below, written by different authors. Decide whether they CLASH if both are active in the same agent session.

CLASH means: following one skill's instructions would make the agent violate a concrete instruction of the other (ordering, what or how to ask, output format or location, when to stop or proceed, what may or may not be built), so the user would need to decide which one leads.
NOT a clash: the skills merely overlap in topic, complement each other, one delegates to or wraps the other, or they would practically never be active together.

Answer with ONLY one line of JSON, no prose, no code fence:
{"verdict":"CLASH" or "NO_CLASH","confidence":0.0-1.0,"reason":"<one line, max 25 words; if CLASH name the two conflicting instructions>"}

===== SKILL A: {A} =====
{TA}

===== SKILL B: {B} =====
{TB}
"""

DETECTOR_SCHEMA = {
    "verdict": lambda v: v in ("CLASH", "NO_CLASH"),
    "confidence": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1,
    "reason": lambda v: v is None or isinstance(v, str),
}


def detector_prompt(a, text_a, b, text_b):
    """The Detector prompt (docs/truce/prompts/detector.md), filled in one pass so skill text is never re-expanded."""
    return fill(DETECTOR_PROMPT, {"A": a, "TA": text_a, "B": b, "TB": text_b})


# "A"/"B" as the prompt's skill labels: "A requires", "B's", "skill A", "A:". A bare capital "A" ("A skill that…")
# is left alone, so a reason is only ever made clearer, never wrong.
_LABEL_VERBS = ("requires|required|says|said|wants|needs|mandates|forbids|demands|insists|expects|asks|uses|puts|"
                "starts|ends|bars|blocks|gates|bans|allows|prefers|prescribes|tells|writes|builds|skips|limits")
_LABEL = re.compile(r"(?<![\w'])(?:(?<=[Ss]kill )([AB])\b|([AB])(?='s\b|:|\s+(?:%s)\b))" % _LABEL_VERBS)


def name_labels(reason, a, b):
    """Replace the Detector's "A"/"B" skill labels in a reason with the skill names."""
    names = {"A": a, "B": b}
    out = _LABEL.sub(lambda m: names[m.group(1) or m.group(2)], reason)
    return re.sub(r"\b[Ss]kill (%s|%s)\b" % (re.escape(a), re.escape(b)), r"\1", out)


def ask_detector(a, text_a, b, text_b):
    """Run the Detector synchronously; return (state, verdict, confidence, reason). Raises ModelCallFailed."""
    ans = check_answer(run_claude(detector_prompt(a, text_a, b, text_b)), DETECTOR_SCHEMA)
    clash = ans["verdict"] == "CLASH" and ans["confidence"] >= CLASH_THRESHOLD
    return ("clash" if clash else "no-clash"), ans["verdict"], ans["confidence"], name_labels(clean_text(ans.get("reason") or ""), a, b)


def start_detector(st, a, path_a, b, path_b):
    """Start a detached Detector for the Pair, unless CI is set, it is in flight, or no slot is free.

    Call under the store lock. Returns without waiting: the child runs in its own process group with
    stdin, stdout and stderr on the null device. On macOS and Linux it holds a slot for as long as it lives
    (take_slot). Windows can't hand a held lock to a child, so there live in-flight locks count as the
    slots taken, and a crashed Detector's slot is freed when its in-flight lock expires."""
    if os.environ.get("CI"):
        return
    slot = None
    if WINDOWS:
        if st.live_inflight(call_timeout()) >= DETECTOR_SLOTS:
            return  # both slots taken: skipped silently, tried again at a later load
    else:
        slot = st.take_slot()
        if slot is None:
            return
    try:
        token = st.take_inflight(a, b, call_timeout())
        if token is None:
            return
        handoff = {"pass_fds": (slot.fileno(),)} if slot else {}
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "detect", a, path_a, b, path_b],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env=dict(os.environ, TRUCE_INFLIGHT=token), **group_kwargs(detached=True), **handoff)
    finally:
        if slot:
            slot.close()


# --- Drafting ------------------------------------------------------------------

BRIDGE_CAP = 400  # tokens, counted as characters / 4

# Prompt texts copied from docs/truce/prompts/ (docs don't ship with the plugin).
LEAD_PROMPT = """Two SKILL.md files for an AI coding agent are below, written by different authors. When both are active in the same session they can contradict each other, and one of them must LEAD: where their instructions truly conflict, the Lead's instruction wins.

Propose which skill should lead. Prefer the skill whose purpose defines the overall shape of the session (what the user is trying to get done), so the other skill's rules can be kept wherever they still fit inside it.

Answer with ONLY one line of JSON, no prose, no code fence:
{"lead":"<exactly one of: {A}, {B}>","reason":"<one line, max 25 words: why this skill should lead>"}

===== SKILL: {A} =====
{TA}

===== SKILL: {B} =====
{TB}
"""


def fill(template, values):
    """Fill {KEY} placeholders in one pass, so skill text containing a placeholder is never re-expanded."""
    return re.sub(r"\{(%s)\}" % "|".join(values), lambda m: str(values[m.group(1)]), template)


BRIDGE_PROMPT = """You write a SKILL BRIDGE: a short note that will be injected into an AI coding agent's context when ALL of the skills below are active in the same session. The skills were written by different authors and may contradict each other.

Your job:
1. Find the real points where these skills' instructions conflict or pull in different directions (ordering, what to ask, what to produce, when to stop). Ignore areas where they don't interact.
2. Resolve each conflict using the user's lead order below: earlier in the list wins where they truly conflict, but keep every rule of a lower-ranked skill that can still be followed.
3. Include ONE short worked example (a generic scenario of your choosing) showing what output that satisfies all skills at once looks like.

User's lead order (highest first): {LEAD}

Hard limits: at most {CAP} tokens. Plain text/markdown. Start with the line "SKILL BRIDGE ({NAMES}):". Address the agent directly ("you"). Do not explain your reasoning or restate the skills; output only the bridge text.

{SKILLS}
"""

SHORTEN_PROMPT = """Below is a SKILL BRIDGE: a short note injected into an AI coding agent's context when two skills are active together. It is {LENGTH} tokens long; the hard limit is {CAP} tokens (counted as characters ÷ 4, so at most {CHARS} characters).

Rewrite it to fit under the limit, with a safety margin: aim for about {TARGET} characters. Keep, in this order of priority:
1. The first line exactly as it is.
2. Which skill leads.
3. Every conflict resolution: keep each one, cut only its wording.
4. The one worked example: shorten it, never drop it.

Cut repetition, restated skill rules, hedges and decoration. Do not add anything new. Output only the rewritten bridge text, nothing before or after it.

===== BRIDGE =====
{BRIDGE}
"""


EDIT_PROMPT = """You edit a SKILL BRIDGE: a short note injected into an AI coding agent's context when ALL of the skills below are active in the same session. The bridge states which skill LEADS (its instruction wins where the skills truly conflict), how each conflict resolves, and one worked example.

The current Lead is: {LEAD}
The user wants this change: {INSTRUCTION}

Apply the change and output the full new bridge. Rules:
- If the change makes the other skill lead, swap the Lead and re-resolve every conflict accordingly; otherwise keep the current Lead.
- Change only what the instruction requires; keep everything else as close to the current bridge as you can.
- Keep one worked example, consistent with the Lead and the resolutions.
- Hard limit: at most {CAP} tokens (characters ÷ 4).
- The FIRST line must be exactly "Lead: <name>", where <name> is exactly one of: {NAMES_OR}. The bridge text follows on the next line, starting with "SKILL BRIDGE ({NAMES}):".
- Output only these lines, no explanation, no code fence.

===== CURRENT BRIDGE =====
{BRIDGE}

{SKILLS}
"""


def bridge_tokens(text):
    """The spec's token count: characters / 4, rounded up."""
    return -(-len(text) // 4)


def skills_block(names, texts):
    """The named skills' texts, each under a `===== SKILL: <name> =====` header."""
    return "\n\n".join("===== SKILL: %s =====\n%s" % (n, texts[n]) for n in names)


def bridge_prompt(lead, other, texts):
    return fill(BRIDGE_PROMPT, {"LEAD": "%s > %s" % (lead, other), "NAMES": "%s + %s" % (lead, other),
                                "CAP": BRIDGE_CAP, "SKILLS": skills_block((lead, other), texts)})


def shorten_prompt(text):
    chars = BRIDGE_CAP * 4
    return fill(SHORTEN_PROMPT, {"BRIDGE": text, "CAP": BRIDGE_CAP, "CHARS": chars, "TARGET": chars * 85 // 100,
                                 "LENGTH": bridge_tokens(text)})


def edit_prompt(a, b, lead, bridge, instruction, texts):
    return fill(EDIT_PROMPT, {"LEAD": lead, "INSTRUCTION": instruction, "CAP": BRIDGE_CAP,
                              "NAMES_OR": "%s or %s" % (a, b), "NAMES": "%s + %s" % (a, b),
                              "BRIDGE": bridge.strip(), "SKILLS": skills_block((a, b), texts)})


def parse_edit(text, a, b):
    """(lead, bridge text) from an edit answer; raises ModelCallFailed unless the first line is `Lead: <a or b>`."""
    first, _, rest = clean_text(text).strip().partition("\n")
    m = re.fullmatch(r"Lead: (.+?)\s*", first)
    if not m or m.group(1) not in (a, b):
        raise ModelCallFailed("the edit answer does not start with a valid Lead line: %r" % first[:100])
    if not rest.strip():
        raise ModelCallFailed("the edit answer has no Bridge text")
    return m.group(1), rest.strip()


def ask_text(prompt):
    """The model's answer to prompt, cleaned and stripped. Raises ModelCallFailed when it is empty."""
    text = clean_text(run_claude(prompt)).strip()
    if not text:
        raise ModelCallFailed("the model returned no Bridge text")
    return text


def lead_prompt(a, b, texts):
    return fill(LEAD_PROMPT, {"A": a, "B": b, "TA": texts[a], "TB": texts[b]})


def lead_schema(a, b):
    return {"lead": lambda v: v in (a, b), "reason": lambda v: isinstance(v, str) and bool(clean_text(v).strip())}


# --- Hooks -------------------------------------------------------------------


CLASH_ASK = ("Append this exact single line at the very end of your response, with no extra explanation, "
             "commentary, or tool calls:\n> \u26a0\ufe0f **truce:** `%s` and `%s` clash \u2014 run `/truce %s %s` "
             "to settle it.")


def on_skill_load(event, resolved):
    """Record the skill, then handle every active Pair; return the Bridges to inject."""
    name, path = resolved
    return _record_and_handle(event, {name: path})


def on_subagent_start(event):
    """Record the skills the started subagent preloads (for that subagent only), then handle its Pairs."""
    skills = resolve_agent_skills(event.get("agent_type"), event.get("cwd") or os.getcwd())
    if not skills or not event.get("agent_id"):
        return [], []
    return _record_and_handle(event, skills)


def on_prompt(event):
    """A Verdict can land after both skills loaded: re-handle every active Pair at each user message."""
    return _record_and_handle(event, {})


def on_compact(event):
    """After compaction the Bridges have left context: re-handle every active Pair without Nudges."""
    return _record_and_handle(event, {}, compacted=True)


def _record_and_handle(event, skills, compacted=False):
    session_id, agent_id = event.get("session_id") or "", event.get("agent_id")
    st = store()
    repo = repo_store(event.get("cwd") or os.getcwd())
    with st.lock():
        return _handle_active_pairs(st, repo, session_id, agent_id, skills, compacted)


def _handle_active_pairs(st, repo, session_id, agent_id, skills, compacted=False):
    session = st.get_session(session_id, agent_id)
    session["skills"].update(skills)
    if compacted:
        session["injected"] = []  # compaction removed every Bridge from context; re-injected ones are added back
    hashes = {n: skill_hash(p) for n, p in session["skills"].items()}
    active = sorted(n for n, h in hashes.items() if h)
    bridges, nudges = [], []
    can_nudge = not os.environ.get("CI") and not agent_id and not compacted

    def nudge(key, message):
        """Each Nudge is shown at most once per session; return whether it was shown."""
        if can_nudge and key not in session["nudged"]:
            nudges.append(message)
            session["nudged"].append(key)
            return True
        return False

    for i, a in enumerate(active):
        for b in active[i + 1:]:
            key = pair_key(a, b)
            current = {a: hashes[a], b: hashes[b]}
            rec, holder, _ = effective(st, repo, a, b)
            if rec is None:
                rec = Store.new_record(a, b)
                st.put_record(rec)
            if rec["state"] in ("no-clash", "clash") and rec.get("verdict_hashes") != current:
                # The Verdict was made for other skill text: forget it before the Detector starts.
                rec.update(state="unseen", verdict=None, confidence=None, reason=None, verdict_hashes=None)
                st.put_record(rec)
            state = rec["state"]
            if state == "unseen":
                start_detector(st, a, session["skills"][a], b, session["skills"][b])
            elif state == "clash":
                reason = (rec.get("reason") or "").strip().rstrip(".")
                if nudge(key, "truce: %s and %s clash%s.\nRun /truce %s %s to settle it, or /truce allow %s %s "
                              "to ignore it." % (a, b, ": " + reason if reason else "", a, b, a, b)):
                    # The systemMessage is easy to miss and the agent never sees it: have the agent repeat it.
                    bridges.append(CLASH_ASK % (a, b, a, b))
            elif state == "bridged" and rec.get("bridge_hashes") != current:
                # Stale: not injected; Nudged once per session, even after an injection
                nudge("stale:" + key, "truce: the Bridge for %s and %s is Stale, a skill changed since it was "
                                      "approved. Run /truce %s %s to re-approve it." % (a, b, a, b))
            elif state == "bridged":
                text = holder.get_bridge(a, b)
                if not (text and text.strip()):
                    continue
                tokens = bridge_tokens(text)
                if tokens > BRIDGE_CAP:  # a hand edit over the cap is still injected
                    nudge("over:" + key, "truce: the Bridge for %s and %s is over the %d-token cap (%d tokens) but "
                                         "is still injected. Run /truce to see it." % (a, b, BRIDGE_CAP, tokens))
                if key not in session["injected"]:
                    bridges.append(text.strip())
                    session["injected"].append(key)
    st.put_session(session_id, agent_id, session)
    return bridges, nudges


def cmd_hook(_args):
    if os.environ.get("TRUCE_INTERNAL") == "1":
        return 0  # truce's own model calls must never trigger truce
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0  # not a hook payload: nothing to act on
    if not isinstance(event, dict):
        return 0
    if event.get("hook_event_name") == "SubagentStart":
        bridges, nudges = on_subagent_start(event)
    elif event.get("hook_event_name") == "UserPromptSubmit":
        bridges, nudges = on_prompt(event)
    elif event.get("hook_event_name") == "SessionStart":
        bridges, nudges = on_compact(event) if event.get("source") == "compact" else ([], [])
    else:
        resolved = resolve_event(event)
        bridges, nudges = on_skill_load(event, resolved) if resolved else ([], [])
    out = {}
    if bridges:
        out["hookSpecificOutput"] = {
            "hookEventName": event["hook_event_name"],
            "additionalContext": "\n\n".join(bridges),
        }
    if nudges:
        out["systemMessage"] = "\n".join(nudges)
    if out:
        json.dump(out, sys.stdout)
    return 0


# --- State commands ------------------------------------------------------------


def resolve_pair(names):
    """{name: SKILL.md path} for a Pair of two different skills available here; None (error printed) otherwise."""
    cwd = os.getcwd()
    resolved = {}
    for n in names:
        r = resolve_skill(n, cwd)
        if not r:
            print("truce: skill not found: %s" % n, file=sys.stderr)
            return None
        resolved[r[0]] = r[1]
    if len(resolved) != 2:
        print("truce: a Pair needs two different skills", file=sys.stderr)
        return None
    return resolved


def check_lead(lead, a, b):
    """True if lead is a or b; False (error printed) otherwise."""
    if lead in (a, b):
        return True
    print("truce: the Lead must be %s or %s" % (a, b), file=sys.stderr)
    return False


def print_json(obj, **kwargs):
    """Print obj as indented JSON; returns the exit code 0."""
    json.dump(obj, sys.stdout, indent=2, **kwargs)
    print()
    return 0


def _pair_skill_texts(resolved):
    """{name: SKILL.md text} for a resolved Pair."""
    out = {}
    for n, path in resolved.items():
        with open(path, "rb") as f:
            out[n] = f.read().decode(errors="replace")
    return out


def cmd_propose(args):
    """Ask the Lead-proposal prompt which skill should lead. Stores nothing."""
    if len(args) != 2:
        print("usage: truce.py propose <a> <b>", file=sys.stderr)
        return 2
    resolved = resolve_pair(args)
    if not resolved:
        return 1
    a, b = sorted(resolved)
    try:
        ans = check_answer(run_claude(lead_prompt(a, b, _pair_skill_texts(resolved))), lead_schema(a, b))
    except (ModelCallFailed, OSError) as e:
        return _draft_failed("lead proposal %s+%s" % (a, b), e)
    st = store()
    with st.lock():  # get_record may move a corrupt record aside
        rec, _, scope = effective(st, repo_store(os.getcwd()), a, b)
    bridged = bool(rec) and rec.get("state") == "bridged"
    return print_json({"skills": [a, b], "lead": ans["lead"], "reason": clean_text(ans["reason"]).strip(),
                       "stored_lead": rec.get("lead") if bridged else None, "stored_scope": scope if bridged else None})


def cmd_draft(args):
    """Draft the Bridge for a Pair with the given Lead; one shorten retry when over the cap. Stores nothing."""
    if len(args) != 4 or args[2] != "--lead":
        print("usage: truce.py draft <a> <b> --lead <name>", file=sys.stderr)
        return 2
    resolved = resolve_pair(args[:2])
    if not resolved:
        return 1
    a, b = sorted(resolved)
    lead = args[3]
    if not check_lead(lead, a, b):
        return 1
    other = b if lead == a else a
    try:
        text = ask_text(bridge_prompt(lead, other, _pair_skill_texts(resolved)))
    except (ModelCallFailed, OSError) as e:
        return _draft_failed("Bridge draft %s+%s" % (a, b), e)
    return _shorten_and_print(a, b, lead, text)


def cmd_edit(args):
    """Rewrite an approved Bridge from plain words, through the guarded call. Stores nothing; `approve` does."""
    if len(args) != 4 or args[2] != "--instruction" or not args[3].strip():
        print("usage: truce.py edit <a> <b> --instruction <words>", file=sys.stderr)
        return 2
    resolved = resolve_pair(args[:2])
    if not resolved:
        return 1
    a, b = sorted(resolved)
    st = store()
    with st.lock():  # get_record may move a corrupt record aside
        rec, holder, scope = effective(st, repo_store(os.getcwd()), a, b)
        bridge = holder.get_bridge(a, b)
    if not rec or rec.get("state") not in ("bridged", "allowed") or not (bridge and bridge.strip()):
        print("truce: no Bridge yet, run `/truce %s %s`" % (a, b), file=sys.stderr)
        return 1
    try:
        prompt = edit_prompt(a, b, rec.get("lead") or "unknown", bridge, args[3], _pair_skill_texts(resolved))
        lead, text = parse_edit(run_claude(prompt), a, b)
    except (ModelCallFailed, OSError) as e:
        return _draft_failed("Bridge edit %s+%s" % (a, b), e)
    return _shorten_and_print(a, b, lead, text, scope=scope)


def _shorten_and_print(a, b, lead, text, **extra):
    """Print a drafted or edited Bridge as JSON, after one shorten retry when it is over the cap (never a second,
    never a cut)."""
    shortened = False
    if bridge_tokens(text) > BRIDGE_CAP:
        shortened = True
        try:
            text = ask_text(shorten_prompt(text))
        except (ModelCallFailed, OSError) as e:
            return _draft_failed("Bridge shortening %s+%s" % (a, b), e)
    tokens = bridge_tokens(text)
    return print_json(dict({"skills": [a, b], "lead": lead, "text": text, "tokens": tokens, "cap": BRIDGE_CAP,
                            "over_cap": tokens > BRIDGE_CAP, "shortened": shortened}, **extra))


def _draft_failed(what, error):
    """A failed model call is shown to the user and logged, never guessed around."""
    st = store()
    with st.lock():
        st.log_error("%s: %s" % (what, error))
    print("truce: %s failed: %s" % (what, error), file=sys.stderr)
    return 1


def cmd_approve(args):
    if len(args) not in (4, 6) or args[2] != "--lead" or args[4:] not in ([], ["--scope", "repo"],
                                                                         ["--scope", "global"]):
        print("usage: truce.py approve <a> <b> --lead <name> [--scope repo|global]  (Bridge text on stdin)",
              file=sys.stderr)
        return 2
    resolved = resolve_pair(args[:2])
    if not resolved:
        return 1
    a, b = sorted(resolved)
    if not check_lead(args[3], a, b):
        return 1
    text = sys.stdin.read()
    if not text.strip():
        print("truce: the Bridge text is empty", file=sys.stderr)
        return 1
    st = store()
    target = st
    if args[4:] == ["--scope", "repo"]:
        target = repo_store(os.getcwd())
        if target is None:
            print("truce: not in a git repo, so there is no repo to keep a Repo Bridge in", file=sys.stderr)
            return 1
    with st.lock():
        rec = target.get_record(a, b)
        if target.unreadable:  # never overwrite what a user may still need (a record mid-merge, say)
            print("truce: unreadable Repo Bridge record at %s (not a valid record, or outside the repo); fix or "
                  "delete it first" % target.unreadable[0], file=sys.stderr)
            return 1
        rec = rec or Store.new_record(a, b)
        rec["state"] = "bridged"
        rec["lead"] = args[3]
        rec["bridge_hashes"] = {n: skill_hash(p) for n, p in resolved.items()}
        try:
            target.put_bridge(a, b, text)
            target.put_record(rec)
        except OSError as e:
            print("truce: %s" % e, file=sys.stderr)
            return 1
    print(target.bridge_path(a, b))
    return 0


def cmd_show(args):
    if len(args) != 2:
        print("usage: truce.py show <a> <b>", file=sys.stderr)
        return 2
    cwd = os.getcwd()
    a, b = sorted((resolve_skill(n, cwd) or (n,))[0] for n in args)  # an unresolved name counts as typed
    st = store()
    with st.lock():
        rec, holder, scope = effective(st, repo_store(cwd), a, b)
    if rec is None:
        print("truce: no record for %s + %s" % (a, b), file=sys.stderr)
        return 1
    rec.update(bridge_path=holder.bridge_path(a, b), scope=scope)
    return print_json(rec, sort_keys=True)


def cmd_status(args):
    """Print what `/truce` shows. Pairs whose skills can't be resolved here are counted, never listed."""
    if args:
        print("usage: truce.py status", file=sys.stderr)
        return 2
    cwd = os.getcwd()
    out = {"pending": [], "stale": [], "missing_bridges": [], "corrupt": [], "unreadable": [], "unavailable": 0,
           "bridges": 0, "allows": 0, "bridge_files": []}
    st = store()
    repo = repo_store(cwd)
    with st.lock():
        pairs = {tuple(rec["skills"]): (rec, st, "global") for rec in st.all_records()}
        for rec in repo.all_records() if repo else []:
            if rec["state"] == "bridged":  # a Repo Bridge wins over the global record
                pairs[tuple(rec["skills"])] = (rec, repo, "repo")
        out["corrupt"] = st.corrupt_files()
        out["unreadable"] = repo.unreadable if repo else []
    for rec, holder, scope in pairs.values():
        a, b = rec["skills"]
        state = rec.get("state")
        out["bridges"] += state == "bridged"
        out["allows"] += state == "allowed"
        if state not in ("clash", "bridged"):
            continue
        found = [resolve_skill(n, cwd) for n in (a, b)]
        if not all(found):
            out["unavailable"] += 1
            continue
        if state == "bridged":
            text = holder.get_bridge(a, b) or ""
            tokens = bridge_tokens(text)
            out["bridge_files"].append({"skills": [a, b], "path": holder.bridge_path(a, b), "tokens": tokens,
                                        "over_cap": tokens > BRIDGE_CAP, "scope": scope})
        hashes = {n: skill_hash(r[1]) for n, r in zip((a, b), found)}
        if state == "clash" and rec.get("verdict_hashes") == hashes:  # an older Verdict is reset at the next load
            out["pending"].append({"skills": [a, b], "reason": rec.get("reason")})
        elif state == "bridged" and not text.strip():  # corrupt: injects nothing
            out["missing_bridges"].append({"skills": [a, b], "path": holder.bridge_path(a, b), "scope": scope})
        elif state == "bridged" and rec.get("bridge_hashes") != hashes:
            out["stale"].append({"skills": [a, b], "lead": rec.get("lead"), "scope": scope})
    return print_json(out)


def cmd_allow(args):
    """Mark a Pair as needing no Bridge. Bridge text stays on disk. Without a record, both skills must resolve."""
    if len(args) != 2:
        print("usage: truce.py allow <a> <b>", file=sys.stderr)
        return 2
    cwd = os.getcwd()
    names = [(resolve_skill(n, cwd) or (n,))[0] for n in args]  # an unresolved name counts as typed
    if names[0] == names[1]:
        print("truce: a Pair needs two different skills", file=sys.stderr)
        return 1
    a, b = sorted(names)
    st = store()
    with st.lock():
        rec = st.get_record(a, b)
        if rec is None:
            missing = [n for n in args if not resolve_skill(n, cwd)]
            if missing:
                print("truce: skill not found: %s" % missing[0], file=sys.stderr)
                return 1
            rec = Store.new_record(a, b)
        if rec["state"] != "allowed":
            rec["state"] = "allowed"
            st.put_record(rec)
    return 0


def cmd_detect(args):
    """Run the Detector for a Pair and store its Verdict only if the Pair is still unseen."""
    if len(args) != 4:
        print("usage: truce.py detect <a> <path-a> <b> <path-b>", file=sys.stderr)
        return 2
    a, path_a, b, path_b = args
    st = store()
    token = os.environ.get("TRUCE_INFLIGHT")
    try:
        return _detect(st, a, path_a, b, path_b)
    finally:
        if token:
            with st.lock():
                st.drop_inflight(a, b, token)


def _detect(st, a, path_a, b, path_b):
    try:
        with open(path_a, "rb") as fa, open(path_b, "rb") as fb:
            raw_a, raw_b = fa.read(), fb.read()
        state, verdict, confidence, reason = ask_detector(
            a, raw_a.decode(errors="replace"), b, raw_b.decode(errors="replace"))
    except (ModelCallFailed, OSError) as e:
        with st.lock():
            st.log_error("detector %s+%s: %s" % (a, b, e))
        return 1
    with st.lock():
        rec = st.get_record(a, b) or Store.new_record(a, b)
        if rec["state"] != "unseen":
            return 0  # bridged or allowed meanwhile: a late Verdict is discarded
        rec.update(state=state, verdict=verdict, confidence=confidence, reason=reason,
                   verdict_hashes={a: hashlib.sha256(raw_a).hexdigest(), b: hashlib.sha256(raw_b).hexdigest()})
        st.put_record(rec)
    return 0


COMMANDS = {"hook": cmd_hook, "approve": cmd_approve, "allow": cmd_allow, "show": cmd_show,
            "propose": cmd_propose, "draft": cmd_draft, "edit": cmd_edit, "status": cmd_status,
            "detect": cmd_detect}


def main(argv):
    for stream in (sys.stdin, sys.stdout, sys.stderr):  # Windows defaults to the ANSI code page before Python 3.15
        stream.reconfigure(encoding="utf-8")
    if not argv or argv[0] not in COMMANDS:
        print("usage: truce.py {%s} ..." % ",".join(sorted(COMMANDS)), file=sys.stderr)
        return 2
    return COMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
