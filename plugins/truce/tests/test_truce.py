"""truce core tests, driven only through the core's command-line entry (the spec's single seam).

Run: python3 -m unittest discover -s plugins/truce/tests
"""
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "core" / "truce.py"
WINDOWS = os.name == "nt"


def alive(pid):
    """Whether a process is still running (os.kill(pid, 0) would terminate it on Windows)."""
    if WINDOWS:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not h:
            return False
        try:
            return k.WaitForSingleObject(h, 0) == 0x102  # WAIT_TIMEOUT: not exited yet
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def running(fragment):
    """Whether any other process's command line contains fragment."""
    if WINDOWS:
        ps = ("Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -and "
              "$_.CommandLine.Contains('%s') } | Select-Object -First 1 -ExpandProperty ProcessId") % fragment.replace("'", "''")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
        return bool(out.strip())
    return subprocess.run(["pgrep", "-f", fragment], capture_output=True).returncode == 0


def bash():
    """Git Bash on Windows (not WSL's bash.exe in System32), bash elsewhere."""
    git_bash = r"C:\Program Files\Git\bin\bash.exe"
    return git_bash if WINDOWS and os.path.exists(git_bash) else "bash"

# A stand-in for `claude`: records each call as calls/<pid>.json, creates the session folder real
# `claude -p` creates under <config>/projects even with --no-session-persistence (as #25's stub does),
# then acts as STUB_* variables say.
STUB = """#!%s
import json, os, re, signal, sys, time
for stream in (sys.stdin, sys.stdout):  # claude speaks UTF-8 on every OS
    stream.reconfigure(encoding="utf-8")
d = os.environ["STUB_DIR"]
config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.environ["HOME"], ".claude")
session = os.path.join(config, "projects", re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))
call = {"argv": sys.argv[1:], "cwd": os.getcwd(), "cwd_entries": os.listdir("."), "stdin": sys.stdin.read(),
        "pid": os.getpid(), "ppid": os.getppid(), "session": session,
        "env": {k: os.environ.get(k) for k in ("CLAUDECODE", "TRUCE_INTERNAL")}}
os.makedirs(session, exist_ok=True)
with open(os.path.join(session, "session.jsonl"), "w") as f:
    f.write("{}\\n")
with open(os.path.join(d, "calls", "%%020d-%%d.json" %% (time.time_ns(), os.getpid())), "w") as f:
    json.dump(call, f)
while os.environ.get("STUB_WAIT") and not os.path.exists(os.path.join(d, "release")):
    time.sleep(0.05)
time.sleep(float(os.environ.get("STUB_SLEEP", "0")))
if os.environ.get("STUB_CRASH"):
    os.kill(os.getppid(), getattr(signal, "SIGKILL", signal.SIGTERM))
outs = os.environ.get("STUB_OUTS")  # a JSON list: the n-th call (by start order) answers outs[n]
n = len(os.listdir(os.path.join(d, "calls"))) - 1
sys.stdout.write(json.loads(outs)[n] if outs else os.environ.get("STUB_OUT", ""))
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
""" % sys.executable


class Fixture:
    """A temp world: a HOME with personal skills, a git repo with project skills, a data directory."""

    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="truce-test-"))
        self.home = self.tmp / "home"
        self.repo = self.tmp / "repo"
        self.data = self.tmp / "data"
        (self.repo / ".git").mkdir(parents=True)
        self.cwd = self.repo / "sub"
        self.cwd.mkdir()
        self.home.mkdir()
        self.config = self.home / ".claude"  # Claude Code's config folder; use_config_dir moves it
        self.stub_dir = self.tmp / "stub"
        (self.stub_dir / "calls").mkdir(parents=True)
        self.stub = self.stub_dir / "claude"
        self.stub.write_text(STUB)
        self.stub.chmod(0o755)
        # Windows runs no shebang scripts, so there the stub is started by this Python.
        command = shlex.join([sys.executable, str(self.stub)]) if WINDOWS else str(self.stub)
        self.stub_env = {"TRUCE_CLAUDE": command, "STUB_DIR": str(self.stub_dir)}

    def cleanup(self):
        """Wait for Detectors still running on this fixture (their argv names its skill paths), then delete it."""
        if not self.tmp.exists():
            return  # already cleaned up
        self.release()
        self.wait(lambda: not running(str(self.tmp)), "Detectors to exit", timeout=30)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def use_config_dir(self):
        """Move Claude Code's config folder out of HOME, as CLAUDE_CONFIG_DIR does."""
        self.config = self.tmp / "config"
        self.stub_env["CLAUDE_CONFIG_DIR"] = str(self.config)

    def personal_skill(self, name, text=None):
        return self._skill(self.config / "skills", name, text)

    def project_skill(self, name, text=None):
        return self._skill(self.repo / ".claude" / "skills", name, text)

    @staticmethod
    def _skill(root, name, text):
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        path = d / "SKILL.md"
        path.write_text(text if text is not None else "---\nname: %s\n---\nRules of %s.\n" % (name, name))
        return path

    def plugin(self, name, skills=(), market="mkt", version="1.0.0", enabled=True, scope="user", project_path=None,
               settings=None):
        """An installed plugin in the fixture HOME's plugin cache; returns its installPath."""
        install = self.config / "plugins" / "cache" / market / name / version
        for skill in skills:
            self._skill(install / "skills", skill, None)
        key = "%s@%s" % (name, market)
        entry = {"scope": scope, "installPath": str(install), "version": version}
        if project_path:
            entry["projectPath"] = str(project_path)
        listing = self.config / "plugins" / "installed_plugins.json"
        doc = json.loads(listing.read_text()) if listing.exists() else {"version": 2, "plugins": {}}
        doc["plugins"].setdefault(key, []).append(entry)
        listing.parent.mkdir(parents=True, exist_ok=True)
        listing.write_text(json.dumps(doc))
        if settings is not False:
            self.settings(settings or self.config / "settings.json", {key: enabled})
        return install

    @staticmethod
    def settings(path, flags):
        path = Path(path)
        doc = json.loads(path.read_text()) if path.exists() else {}
        doc.setdefault("enabledPlugins", {}).update(flags)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc))

    @staticmethod
    def agent(root, name, skills=()):
        """An agent definition `<root>/<name>.md` whose frontmatter preloads `skills`."""
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        lines = ["---", "name: %s" % name, "description: test agent"]
        if skills:
            lines += ["skills:"] + ["  - %s" % s for s in skills]
        (root / (name + ".md")).write_text("\n".join(lines + ["---", "You are %s." % name, ""]))

    def personal_agent(self, name, skills=()):
        self.agent(self.config / "agents", name, skills)

    def subagent_start(self, agent_type, agent_id="agent-1", session="sess-1", **extra_env):
        return self.hook({"hook_event_name": "SubagentStart", "session_id": session,
                          "agent_type": agent_type, "agent_id": agent_id}, **extra_env)

    def env(self, **extra):
        drop = ("TRUCE_INTERNAL", "CI", "CLAUDE_PLUGIN_DATA", "CLAUDE_CONFIG_DIR")  # never the real config folder
        env = {k: v for k, v in os.environ.items() if k not in drop}
        env["HOME"] = str(self.home)
        env["USERPROFILE"] = str(self.home)  # Windows reads ~ from here, not HOME
        env["CLAUDE_PLUGIN_DATA"] = str(self.data)
        env["TMPDIR"] = str(self.tmp)  # model-call folders a crashed Detector leaves behind go with the fixture
        env.update(self.stub_env)
        env.update(extra)
        return env

    def run(self, args, stdin="", **extra_env):
        return subprocess.run(
            [sys.executable, str(CORE)] + list(args),
            input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=str(self.cwd), env=self.env(**extra_env),
        )

    def load_event(self, skill, session="sess-1", agent=None):
        event = {
            "session_id": session, "transcript_path": "/tmp/t.jsonl", "cwd": str(self.cwd),
            "hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": skill},
            "tool_use_id": "toolu_1", "prompt_id": "p1", "permission_mode": "default",
            "effort": {"level": "medium"},
        }
        if agent:
            event.update({"agent_type": "general-purpose", "agent_id": agent})
        return json.dumps(event)

    def load(self, skill, session="sess-1", agent=None, **extra_env):
        """Feed a Skill load to the hook; return the injected context, or None if the hook printed nothing."""
        p = self.run(["hook"], self.load_event(skill, session, agent), **extra_env)
        if p.returncode != 0:
            raise AssertionError("hook failed: %s" % p.stderr)
        if not p.stdout.strip():
            return None
        out = json.loads(p.stdout).get("hookSpecificOutput")
        return out["additionalContext"] if out else None

    def load_nudge(self, skill, session="sess-1", agent=None, **extra_env):
        """Feed a Skill load; return the systemMessage the hook printed, or None."""
        p = self.run(["hook"], self.load_event(skill, session, agent), **extra_env)
        if p.returncode != 0:
            raise AssertionError("hook failed: %s" % p.stderr)
        return json.loads(p.stdout).get("systemMessage") if p.stdout.strip() else None

    def hook(self, event, **extra_env):
        """Feed any hook event; return the injected context, or None if the hook printed nothing."""
        base = {"session_id": "sess-1", "transcript_path": "/tmp/t.jsonl", "cwd": str(self.cwd)}
        base.update(event)
        p = self.run(["hook"], json.dumps(base), **extra_env)
        if p.returncode != 0:
            raise AssertionError("hook failed: %s" % p.stderr)
        if not p.stdout.strip():
            return None
        out = json.loads(p.stdout)["hookSpecificOutput"]
        self.last_event_name = out["hookEventName"]
        return out["additionalContext"]

    def type_command(self, name, **base):
        """The user types /<name>: UserPromptExpansion, as captured in docs/truce/hook-payloads.md."""
        return self.hook({"hook_event_name": "UserPromptExpansion", "prompt": "/" + name,
                          "expansion_type": "slash_command", "command_name": name, "command_args": "",
                          "command_source": "projectSettings", **base})

    def read(self, path, **base):
        """Claude reads a file: PreToolUse for Read, as captured in docs/truce/hook-payloads.md."""
        return self.hook({"hook_event_name": "PreToolUse", "tool_name": "Read",
                          "tool_input": {"file_path": str(path)}, "tool_use_id": "toolu_2", **base})

    def approve(self, a, b, lead, text):
        return self.run(["approve", a, b, "--lead", lead], text)

    def show(self, a, b):
        p = self.run(["show", a, b])
        if p.returncode != 0:
            return None
        return json.loads(p.stdout)

    # Detector helpers

    def answer(self, verdict, confidence, reason="r"):
        """Make the stub answer with this Verdict."""
        self.stub_env["STUB_OUT"] = json.dumps({"verdict": verdict, "confidence": confidence, "reason": reason})

    def calls(self):
        out = []
        for p in sorted((self.stub_dir / "calls").iterdir()):
            try:
                out.append(json.loads(p.read_text()))
            except ValueError:  # still being written
                pass
        return out

    def error_lines(self):
        log = self.data / "errors.log"
        return log.read_text().splitlines() if log.exists() else []

    def release(self):
        (self.stub_dir / "release").write_text("")

    def wait(self, cond, what, timeout=60):  # slow Windows runners took over 15 s; success returns at once
        end = time.time() + timeout
        while time.time() < end:
            v = cond()
            if v:
                return v
            time.sleep(0.05)
        raise AssertionError("timed out waiting for " + what)

    def wait_state(self, a, b, state):
        return self.wait(lambda: (self.show(a, b) or {}).get("state") == state and self.show(a, b),
                         "%s+%s to be %s" % (a, b, state))

    def wait_detectors_done(self, n):
        """Wait for n stub calls, then for every Detector process that made them to exit."""
        calls = self.wait(lambda: len(self.calls()) >= n and self.calls(), "%d Detector calls" % n)

        self.wait(lambda: not any(alive(c["ppid"]) for c in calls), "Detectors to exit")
        return calls


class TruceTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)

    def test_approved_bridge_is_injected_when_its_pair_becomes_active(self):
        self.f.personal_skill("alpha")
        self.f.project_skill("beta")
        p = self.f.approve("alpha", "beta", "alpha", "Alpha leads. Example: do X.\n")
        self.assertEqual(p.returncode, 0, p.stderr)

        self.assertIsNone(self.f.load("alpha"))
        ctx = self.f.load("beta")
        self.assertIsNotNone(ctx)
        self.assertIn("Alpha leads. Example: do X.", ctx)

    def test_bridge_is_injected_once_per_session_and_again_in_a_new_session(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "beta", "Beta leads.\n")

        self.f.load("alpha", session="s1")
        self.assertIn("Beta leads.", self.f.load("beta", session="s1"))
        self.assertIsNone(self.f.load("alpha", session="s1"))
        self.assertIsNone(self.f.load("beta", session="s1"))

        self.assertIsNone(self.f.load("beta", session="s2"))
        self.assertIn("Beta leads.", self.f.load("alpha", session="s2"))

    def test_stale_bridge_is_not_injected(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited rules.\n")

        self.f.load("alpha")
        self.assertIsNone(self.f.load("beta"))

    def test_new_pair_injects_nothing_and_is_recorded_unseen(self):
        self.f.personal_skill("alpha")
        self.f.project_skill("beta")
        self.assertIsNone(self.f.show("alpha", "beta"))

        self.assertIsNone(self.f.load("beta"))
        self.assertIsNone(self.f.load("alpha"))

        rec = self.f.show("beta", "alpha")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["state"], "unseen")
        self.assertEqual(rec["skills"], ["alpha", "beta"])
        for field in ("verdict", "confidence", "reason", "verdict_hashes", "lead", "bridge_hashes"):
            self.assertIsNone(rec[field], field)
        self.assertTrue(rec["updated"])

    def test_truce_internal_prints_nothing_and_writes_nothing(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.personal_skill("gamma")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.load("alpha")
        snapshot = lambda: {str(p): p.read_bytes() for p in self.f.data.rglob("*") if p.is_file()}
        before = snapshot()

        for skill in ("beta", "gamma"):
            p = self.f.run(["hook"], self.f.load_event(skill), TRUCE_INTERNAL="1")
            self.assertEqual((p.returncode, p.stdout), (0, ""))
        self.assertEqual(snapshot(), before)

        self.assertIsNone(self.f.show("alpha", "gamma"))
        self.assertIn("Alpha leads.", self.f.load("beta"))

    def test_concurrent_writers_lose_no_update(self):
        names = ["s%d" % i for i in range(8)]
        for n in names:
            self.f.personal_skill(n)
        pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]

        def spawn(args, stdin):
            p = subprocess.Popen([sys.executable, str(CORE)] + args, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 cwd=str(self.f.cwd), env=self.f.env())
            p.stdin.write(stdin)  # small payloads fit the pipe buffer, so every process gets going at once
            p.stdin.close()
            return p

        def finish(procs):
            outs = []
            for p in procs:
                out, err = p.stdout.read(), p.stderr.read()
                p.wait()
                p.stdout.close()
                p.stderr.close()
                self.assertEqual(p.returncode, 0, err)
                outs.append(out)
            return outs

        # Records: every approval races loads in other sessions that create the same Pairs as unseen.
        procs = [spawn(["approve", a, b, "--lead", a], "Bridge %s+%s.\n" % (a, b)) for a, b in pairs]
        procs += [spawn(["hook"], self.f.load_event(n, session="warm-%d" % k)) for k in range(3) for n in names]
        finish(procs)
        for a, b in pairs:
            self.assertEqual(self.f.show(a, b)["state"], "bridged", (a, b))

        # Session state: all skills load at once in the same sessions; each Bridge is injected exactly once per session.
        sessions = ["c%d" % k for k in range(3)]
        procs = [spawn(["hook"], self.f.load_event(n, session=s)) for s in sessions for n in names]
        outs = finish(procs)
        for s in sessions:
            self.assertEqual([self.f.load(n, session=s) for n in names], [None] * len(names))
        injected = []
        for out in outs:
            if out.strip():
                injected += json.loads(out)["hookSpecificOutput"]["additionalContext"].split("\n\n")
        expected = sorted("Bridge %s+%s." % p for p in pairs for _ in sessions)
        self.assertEqual(sorted(injected), expected)

    def test_approve_rejects_bad_input_and_stores_nothing(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        for a, b, lead, text in [("alpha", "ghost", "alpha", "Text.\n"),
                                 ("alpha", "beta", "gamma", "Text.\n"),
                                 ("alpha", "beta", "alpha", " \n")]:
            p = self.f.approve(a, b, lead, text)
            self.assertNotEqual(p.returncode, 0, (a, b, lead, text))
            self.assertTrue(p.stderr.strip())
            self.assertIsNone(self.f.show(a, b))

    def test_approve_records_lead_and_current_hashes(self):
        alpha = self.f.personal_skill("alpha")
        beta = self.f.project_skill("beta")
        self.f.approve("beta", "alpha", "beta", "Beta leads.\n")

        rec = self.f.show("alpha", "beta")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["state"], "bridged")
        self.assertEqual(rec["lead"], "beta")
        sha = lambda p: __import__("hashlib").sha256(p.read_bytes()).hexdigest()
        self.assertEqual(rec["bridge_hashes"], {"alpha": sha(alpha), "beta": sha(beta)})
        self.assertEqual(Path(rec["bridge_path"]).read_text(), "Beta leads.\n")

    def test_typed_command_is_the_same_pair_as_a_skill_load(self):
        self.f.personal_skill("alpha")
        self.f.project_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")

        self.assertIsNone(self.f.load("alpha"))
        ctx = self.f.type_command("beta")
        self.assertIn("Alpha leads.", ctx)
        self.assertEqual(self.f.last_event_name, "UserPromptExpansion")
        self.assertEqual(self.f.show("alpha", "beta")["state"], "bridged")

    def test_typed_command_that_is_not_a_skill_is_ignored(self):
        self.f.personal_skill("alpha")
        self.f.approve("alpha", "alpha2", "alpha", "x\n")  # no such skill: nothing stored
        self.assertIsNone(self.f.type_command("compact"))
        self.assertIsNone(self.f.type_command("alpha2"))
        self.assertFalse(self.f.data.exists())

    def test_read_of_skill_md_is_the_same_pair_as_a_skill_load(self):
        alpha = self.f.personal_skill("alpha")
        beta = self.f.project_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")

        self.assertIsNone(self.f.read(alpha))
        self.assertIn("Alpha leads.", self.f.read(beta))
        self.assertEqual(self.f.last_event_name, "PreToolUse")

    def test_read_of_a_relative_skill_path_resolves_against_cwd(self):
        self.f.personal_skill("alpha")
        self.f.project_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.load("alpha")
        self.assertIn("Alpha leads.", self.f.read("../.claude/skills/beta/SKILL.md"))

    def test_other_reads_are_ignored(self):
        self.f.personal_skill("alpha")
        beta = self.f.project_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.load("alpha")
        (self.f.repo / "notes.md").write_text("hi")
        elsewhere = self.f.tmp / "other-repo" / ".claude" / "skills" / "beta"
        elsewhere.mkdir(parents=True)
        (elsewhere / "SKILL.md").write_text("an unrelated beta\n")
        extra = beta.parent / "reference.md"
        extra.write_text("supporting file")

        for path in (self.f.repo / "notes.md", elsewhere / "SKILL.md", extra, beta.parent):
            self.assertIsNone(self.f.read(path), path)
        self.assertIn("Alpha leads.", self.f.read(beta))  # the real one still counts

    def test_read_through_a_symlinked_personal_skill_counts(self):
        self.f.project_skill("beta")
        kept = self.f.tmp / "skills-repo" / "engineering" / "gamma-real"
        kept.mkdir(parents=True)
        (kept / "SKILL.md").write_text("---\nname: gamma\n---\nGamma rules.\n")
        personal = self.f.home / ".claude" / "skills"
        personal.mkdir(parents=True)
        try:
            (personal / "gamma").symlink_to(kept)
        except OSError:
            self.skipTest("this Windows account can't create symlinks")
        self.f.approve("beta", "gamma", "beta", "Beta leads.\n")

        self.f.load("beta")
        self.assertIn("Beta leads.", self.f.read(kept / "SKILL.md"))  # via the link's target
        self.assertEqual(self.f.show("beta", "gamma")["skills"], ["beta", "gamma"])

    def test_plugin_skill_is_named_with_its_plugin_prefix(self):
        self.f.plugin("plug", ["beta"])
        self.f.personal_skill("alpha")
        p = self.f.approve("alpha", "plug:beta", "alpha", "Alpha leads.\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.f.show("alpha", "plug:beta")["skills"], ["alpha", "plug:beta"])

        for load in (lambda: self.f.load("plug:beta"), lambda: self.f.load("beta"),
                     lambda: self.f.type_command("plug:beta"),
                     lambda: self.f.read(self.f.home / ".claude/plugins/cache/mkt/plug/1.0.0/skills/beta/SKILL.md")):
            self.f.cleanup()
            self.setUp()
            self.f.plugin("plug", ["beta"])
            self.f.personal_skill("alpha")
            self.f.approve("alpha", "plug:beta", "alpha", "Alpha leads.\n")
            self.f.load("alpha")
            self.assertIn("Alpha leads.", load())

    def test_skills_and_plugins_are_found_under_claude_config_dir(self):
        self.f.use_config_dir()
        self.f.personal_skill("alpha")
        self.f.plugin("plug", ["beta"])
        p = self.f.approve("alpha", "plug:beta", "alpha", "Alpha leads.\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.f.load("alpha")
        self.assertIn("Alpha leads.", self.f.load("plug:beta"))

    def test_plugin_skill_ignored_when_disabled_or_not_the_installed_version(self):
        self.f.personal_skill("alpha")
        self.f.plugin("off", ["beta"], enabled=False)
        old = self.f.home / ".claude/plugins/cache/mkt/vers/0.9.0/skills/old"
        old.mkdir(parents=True)
        (old / "SKILL.md").write_text("old version\n")
        self.f.plugin("vers", ["new"], version="1.0.0")
        self.f.plugin("unlisted", ["ghost"], settings=False)

        for name in ("off:beta", "beta", "vers:old", "old", "unlisted:ghost"):
            self.assertIsNone(self.f.load(name), name)
            self.assertIsNone(self.f.read(self.f.home / ".claude/plugins/cache/mkt" / (
                {"off:beta": "off/1.0.0/skills/beta", "beta": "off/1.0.0/skills/beta",
                 "vers:old": "vers/0.9.0/skills/old", "old": "vers/0.9.0/skills/old",
                 "unlisted:ghost": "unlisted/1.0.0/skills/ghost"}[name]) / "SKILL.md"), name)
        self.assertFalse(self.f.data.exists())
        self.assertEqual(self.f.approve("alpha", "off:beta", "alpha", "x\n").returncode, 1)
        self.assertEqual(self.f.approve("alpha", "vers:old", "alpha", "x\n").returncode, 1)
        self.assertEqual(self.f.approve("alpha", "vers:new", "alpha", "x\n").returncode, 0)

    def test_project_settings_override_user_settings_for_plugins(self):
        self.f.plugin("plug", ["beta"])  # enabled for the user
        self.f.settings(self.f.repo / ".claude" / "settings.local.json", {"plug@mkt": False})
        self.assertEqual(self.f.approve("beta", "beta", "beta", "x\n").returncode, 1)
        self.f.personal_skill("alpha")
        self.assertEqual(self.f.approve("alpha", "plug:beta", "alpha", "x\n").returncode, 1)

    def test_project_scope_plugin_entry_counts_only_inside_its_project(self):
        self.f.plugin("plug", ["beta"], scope="project", project_path=self.f.tmp / "elsewhere")
        self.f.personal_skill("alpha")
        self.assertEqual(self.f.approve("alpha", "plug:beta", "alpha", "x\n").returncode, 1)
        self.f.plugin("mine", ["beta"], scope="project", project_path=self.f.repo)
        self.assertEqual(self.f.approve("alpha", "mine:beta", "alpha", "x\n").returncode, 0)

    def test_managed_skills_resolve_and_win_over_personal(self):
        managed = self.f.tmp / "managed"
        self.f._skill(managed / ".claude" / "skills", "alpha", "---\nname: alpha\n---\nManaged alpha.\n")
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        env = {"TRUCE_MANAGED_DIR": str(managed)}
        p = self.f.run(["approve", "alpha", "beta", "--lead", "alpha"], "Alpha leads.\n", **env)
        self.assertEqual(p.returncode, 0, p.stderr)
        sha = lambda p: __import__("hashlib").sha256(p.read_bytes()).hexdigest()
        self.assertEqual(self.f.show("alpha", "beta")["bridge_hashes"]["alpha"],
                         sha(managed / ".claude/skills/alpha/SKILL.md"))
        self.f.load("beta", **env)
        self.assertIn("Alpha leads.", self.f.load("alpha", **env))

    def run_launcher(self, mode, event, spies, path_dirs=()):
        """Run hooks/run.sh like Claude Code does, with stand-in Pythons that log their name instead of running."""
        log = self.f.tmp / "python-ran"
        for folder, names in spies.items():
            folder.mkdir(parents=True, exist_ok=True)
            for name in names:
                (folder / name).write_text("#!/bin/sh\necho %s >> '%s'\ncat > /dev/null\n" % (name, log.as_posix()))
                (folder / name).chmod(0o755)
        path = os.pathsep.join([str(d) for d in list(spies) + list(path_dirs)] + [os.environ["PATH"]])
        env = self.f.env(PATH=path, CLAUDE_PLUGIN_ROOT=CORE.parents[1].as_posix())
        hooks = json.loads((CORE.parents[1] / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"]
        command = [h["command"] for e in hooks if e["matcher"] == ("Read" if mode == "read" else "Skill")
                   for h in e["hooks"]][0]
        command = command.replace("${CLAUDE_PLUGIN_ROOT}", CORE.parents[1].as_posix())
        p = subprocess.run([bash(), "-c", command], input=json.dumps(event), capture_output=True, text=True,
                           encoding="utf-8", env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return log.read_text().split() if log.exists() else []

    def test_read_prefilter_never_starts_python_for_ordinary_reads(self):
        spies = {self.f.tmp / "bin": ["python3", "python", "py"]}

        def ran_for(path):
            event = {"hook_event_name": "PreToolUse", "tool_name": "Read", "cwd": str(self.f.cwd),
                     "tool_input": {"file_path": path}}
            return self.run_launcher("read", event, spies)

        for path in ("/etc/hosts", "/repo/src/main.py", "/repo/SKILL.md.bak", "/repo/docs/skill.md", "/repo/NOT-SKILL.md",
                     "C:\\repo\\src\\main.py", "C:\\repo\\NOT-SKILL.md"):
            self.assertEqual(ran_for(path), [], "python ran for an ordinary read of " + path)
        self.assertEqual(len(ran_for("/repo/.claude/skills/x/SKILL.md")), 1, "python did not run for a SKILL.md read")
        self.assertEqual(len(ran_for("C:\\repo\\.claude\\skills\\x\\SKILL.md")), 2,
                         "python did not run for a Windows SKILL.md read")

    @unittest.skipUnless(WINDOWS, "Windows only")
    def test_windows_launcher_skips_store_aliases_for_a_real_python(self):
        alias = self.f.tmp / "Microsoft" / "WindowsApps"
        ran = self.run_launcher("hook", {"hook_event_name": "SessionStart"},
                                {alias: ["python3"], self.f.tmp / "bin": ["python"]})
        self.assertEqual(ran, ["python"])

    def test_the_skill_runs_core_commands_through_the_launcher(self):
        skill = (CORE.parents[1] / "skills" / "truce" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('bash "${CLAUDE_PLUGIN_ROOT}/hooks/run.sh" <command>', skill)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        launcher = (CORE.parents[1] / "hooks" / "run.sh").as_posix()
        p = subprocess.run([bash(), launcher, "approve", "alpha", "beta", "--lead", "alpha"], input="Alpha leads.\n",
                           capture_output=True, text=True, encoding="utf-8", cwd=str(self.f.cwd), env=self.f.env())
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.f.show("alpha", "beta")["state"], "bridged")

    def test_project_skills_come_from_claude_project_dir_not_the_cwd_after_a_cd(self):
        self.f.personal_skill("alpha")
        self.f.project_skill("beta")
        start = str(self.f.cwd)
        self.f.cwd = self.f.tmp / "elsewhere"  # the shell cd'd out of the repo; events and commands run here
        self.f.cwd.mkdir()
        self.assertIsNone(self.f.load("beta"))  # without CLAUDE_PROJECT_DIR, only cwd counts
        p = self.f.run(["approve", "alpha", "beta", "--lead", "alpha"], "Alpha leads.\n", CLAUDE_PROJECT_DIR=start)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.f.load("alpha", CLAUDE_PROJECT_DIR=start)
        self.assertIn("Alpha leads.", self.f.load("beta", CLAUDE_PROJECT_DIR=start))

    def _worktree(self):
        """A linked worktree of the fixture repo, as `git worktree add` lays it out; returns its folder."""
        gitdir = self.f.repo / ".git" / "worktrees" / "wt"
        gitdir.mkdir(parents=True)
        (gitdir / "commondir").write_text("../..\n")
        wt = self.f.tmp / "wt"
        wt.mkdir()
        (wt / ".git").write_text("gitdir: %s\n" % gitdir)
        return wt

    def test_a_worktree_without_its_own_project_skills_uses_the_main_checkouts(self):
        self.f.personal_skill("alpha")
        self.f.project_skill("beta")  # in the main checkout
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.cwd = self._worktree()
        self.f.load("alpha")
        self.assertIn("Alpha leads.", self.f.load("beta"))

    def test_a_worktree_with_its_own_project_skills_uses_only_those(self):
        self.f.project_skill("beta")
        self.f.cwd = wt = self._worktree()
        self.f._skill(wt / ".claude" / "skills", "gamma", None)
        self.assertIsNone(self.f.load("beta"))
        self.assertEqual(self.f.run(["allow", "beta", "gamma"]).returncode, 1)  # beta isn't found here
        self.assertEqual(self.f.run(["allow", "gamma", "gamma2"]).stderr.strip(), "truce: skill not found: gamma2")

    def test_an_unreadable_git_file_is_not_a_worktree_and_crashes_nothing(self):
        self.f.personal_skill("alpha")
        self.f.cwd = self.f.tmp / "odd"
        self.f.cwd.mkdir()
        (self.f.cwd / ".git").write_bytes(b"\xff\xfe\x00garbage")
        self.assertIsNone(self.f.load("alpha"))
        self.assertEqual(self.f.run(["status"]).returncode, 0)

    def test_the_skill_passes_the_project_dir_to_the_core(self):
        skill = (CORE.parents[1] / "skills" / "truce" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('CLAUDE_PROJECT_DIR="${CLAUDE_PROJECT_DIR}" bash', skill)

    def test_non_ascii_bridge_text_round_trips(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        text = "Alpha leads \u2192 ask first \u2014 tokens \u00f7 4, \u201cquoted\u201d.\n"
        p = self.f.approve("alpha", "beta", "alpha", text)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.f.load("alpha")
        self.assertIn(text.strip(), self.f.load("beta"))

    def test_names_with_either_path_separator_resolve_to_nothing(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        for name in ("../alpha", "x/alpha", "x\\alpha", "..\\alpha"):
            self.assertIsNone(self.f.load(name))
        self.assertEqual(self.f.calls(), [])

    def test_a_name_or_read_path_in_the_wrong_case_resolves_to_nothing_and_harms_no_record(self):
        self.f.personal_skill("alpha")
        zed = self.f.personal_skill("zed")
        self.f.approve("alpha", "zed", "alpha", "Alpha leads.\n")
        self.assertIsNone(self.f.load("alpha", session="s1"))
        self.assertIsNone(self.f.read(zed.parent.parent / "ZED" / "SKILL.md", session_id="s1"))  # would inject
        self.assertIsNone(self.f.load("zed", session="s2"))
        self.assertIsNone(self.f.load("ALPHA", session="s2"))  # would inject
        self.assertEqual(self.f.run(["approve", "ALPHA", "zed", "--lead", "zed"], "x\n").returncode, 1)
        self.assertFalse((self.f.data / "corrupt").exists())
        self.assertEqual(self.f.show("alpha", "zed")["state"], "bridged")
        self.assertIn("Alpha leads.", self.f.load("alpha", session="s2"))

    def test_subagent_preloading_a_bridged_pair_gets_the_bridge_once(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "beta", "Beta leads.\n")
        self.f.personal_agent("worker", skills=["alpha", "beta"])

        self.assertIn("Beta leads.", self.f.subagent_start("worker"))
        self.assertEqual(self.f.last_event_name, "SubagentStart")
        self.assertIsNone(self.f.subagent_start("worker"))
        # the main session's once-per-session state is unaffected
        self.f.load("alpha")
        self.assertIn("Beta leads.", self.f.load("beta"))

    def test_built_in_agents_do_nothing(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "beta", "Beta leads.\n")
        for agent_type in ("general-purpose", "Explore", "Plan"):
            self.assertIsNone(self.f.subagent_start(agent_type, agent_id="a-" + agent_type))
        self.assertFalse((self.f.data / "sessions").exists())

    def test_plugin_agent_is_resolved_with_its_plugin_prefix(self):
        install = self.f.plugin("plug", skills=["gamma"])
        self.f.personal_skill("alpha")
        self.f.agent(install / "agents", "pagent", skills=["alpha", "plug:gamma"])
        self.f.approve("alpha", "plug:gamma", "alpha", "Alpha leads over gamma.\n")

        self.assertIn("Alpha leads over gamma.", self.f.subagent_start("plug:pagent"))

    def test_hooks_json_registers_the_read_and_command_hooks(self):
        hooks = json.loads((CORE.parents[1] / "hooks" / "hooks.json").read_text())["hooks"]
        self.assertEqual(sorted(e["matcher"] for e in hooks["PreToolUse"]), ["Read", "Skill"])
        self.assertIn("UserPromptExpansion", hooks)
        self.assertIn("UserPromptSubmit", hooks)

    def test_hooks_json_registers_subagent_start(self):
        hooks = json.loads((CORE.parents[1] / "hooks" / "hooks.json").read_text())["hooks"]
        self.assertIn("SubagentStart", hooks)


class DetectorTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")

    def test_clash_at_or_above_threshold_is_stored_as_clash(self):
        self.f.answer("CLASH", 0.8, "alpha asks first, beta builds first")
        self.f.load("alpha")
        self.assertIsNone(self.f.load("beta"))

        rec = self.f.wait_state("alpha", "beta", "clash")
        self.assertEqual((rec["verdict"], rec["confidence"]), ("CLASH", 0.8))
        self.assertEqual(rec["reason"], "alpha asks first, beta builds first")

    def test_detector_call_is_isolated_and_sees_only_the_two_skill_files(self):
        self.f.personal_skill("alpha", "---\nname: alpha\n---\nAlways ask {B} first.\n")
        self.f.answer("NO_CLASH", 0.9)
        self.f.load("alpha", CLAUDECODE="1")
        self.f.load("beta", CLAUDECODE="1")

        [call] = self.f.wait_detectors_done(1)
        self.assertEqual(call["argv"], ["-p", "--setting-sources", "project,local", "--disable-slash-commands",
                                        "--tools", "", "--no-session-persistence"])
        self.assertEqual(call["cwd_entries"], [])
        self.assertFalse(call["cwd"].startswith(str(self.f.repo.resolve())))
        self.assertFalse(os.path.exists(call["cwd"]), "the call's temp folder should be removed")
        self.assertEqual(call["env"], {"CLAUDECODE": None, "TRUCE_INTERNAL": "1"})
        self.assertIn("===== SKILL A: alpha =====\n---\nname: alpha\n---\nAlways ask {B} first.\n", call["stdin"])
        self.assertIn("===== SKILL B: beta =====\n---\nname: beta\n---\nRules of beta.\n", call["stdin"])
        self.assertTrue(call["stdin"].startswith("You are a clash detector for AI-agent skills."))

    def assert_failure_stores_nothing(self, a, b, session, logged, **env):
        before = len(self.f.error_lines())
        self.f.personal_skill(a)
        self.f.personal_skill(b)
        self.f.load(a, session=session, **env)
        self.f.load(b, session=session, **env)
        self.f.wait(lambda: len(self.f.error_lines()) > before, "an error-log line for %s+%s" % (a, b))
        self.f.wait(lambda: not running("detect %s" % a), "the Detector to exit")
        lines = self.f.error_lines()[before:]
        self.assertEqual(len(lines), 1, lines)
        self.assertIn(logged, lines[0])
        rec = self.f.show(a, b)
        self.assertEqual(rec["state"], "unseen")
        for field in ("verdict", "confidence", "reason", "verdict_hashes"):
            self.assertIsNone(rec[field], field)

    def test_failed_or_invalid_answers_store_nothing_and_log_one_line(self):
        bad = [
            ({"STUB_EXIT": "1", "STUB_OUT": '{"verdict":"CLASH","confidence":0.9}'}, "exited 1"),
            ({"STUB_OUT": "I cannot decide."}, "no JSON"),
            ({"STUB_OUT": '{"verdict":"MAYBE","confidence":0.9,"reason":"r"}'}, "verdict"),
            ({"STUB_OUT": '{"verdict":"CLASH","confidence":1.5,"reason":"r"}'}, "confidence"),
            ({"STUB_OUT": '{"verdict":"CLASH","confidence":"0.9","reason":"r"}'}, "confidence"),
            ({"STUB_OUT": '{"verdict":"CLASH","reason":"r"}'}, "confidence"),
            ({"STUB_OUT": '{"verdict":"CLASH","confidence":0.9,'}, "not valid JSON"),
            ({"TRUCE_CLAUDE": str(self.f.tmp / "no-such-claude")}, "not found"),
        ]
        for i, (env, logged) in enumerate(bad):
            with self.subTest(env=env):
                self.assert_failure_stores_nothing("fa%d" % i, "fb%d" % i, "fs%d" % i, logged, **env)

    def test_call_hanging_past_the_timeout_is_killed_stores_nothing_and_logs_one_line(self):
        self.f.answer("CLASH", 0.9)
        self.assert_failure_stores_nothing("ta", "tb", "ts", "timed out", TRUCE_TIMEOUT="1", STUB_SLEEP="25")
        [call] = self.f.calls()
        self.assertEqual(subprocess.run(["ps", "-p", str(call["pid"])], capture_output=True).returncode, 1,
                         "the hung claude process was not killed")

    def test_braces_inside_a_valid_reason_parse_fine(self):
        answer = {"verdict": "CLASH", "confidence": 0.7, "reason": "alpha wants {plan} first; beta says } then {"}
        self.f.stub_env["STUB_OUT"] = "Answer: " + json.dumps(answer) + "\n{trailing noise}\n"
        self.f.load("alpha")
        self.f.load("beta")
        rec = self.f.wait_state("alpha", "beta", "clash")
        self.assertEqual(rec["reason"], "alpha wants {plan} first; beta says } then {")
        self.assertEqual(self.f.error_lines(), [])

    def test_control_and_escape_characters_are_stripped_from_the_reason(self):
        self.f.answer("CLASH", 0.9, "\x1b[31mred\x1b[0m alert\x07 \x1b]0;pwned\x07title\r C1\x9b2J\x00 end")
        self.f.load("alpha")
        self.f.load("beta")
        rec = self.f.wait_state("alpha", "beta", "clash")
        self.assertEqual(rec["reason"], "red alert title C12J end")

    def test_hook_returns_without_waiting_for_the_detector(self):
        self.f.answer("CLASH", 0.9)
        self.f.stub_env["STUB_SLEEP"] = "4"
        self.f.load("alpha")
        started = time.time()
        self.assertIsNone(self.f.load("beta"))
        self.assertLess(time.time() - started, 2)
        self.assertEqual(self.f.show("alpha", "beta")["state"], "unseen")
        self.f.wait_state("alpha", "beta", "clash")

    def test_verdict_arriving_after_the_pair_was_bridged_is_discarded(self):
        self.f.answer("CLASH", 0.9)
        self.f.stub_env["STUB_WAIT"] = "1"
        self.f.load("alpha")
        self.f.load("beta")
        self.f.wait(self.f.calls, "the Detector call")
        self.assertEqual(self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n").returncode, 0)
        self.f.release()
        self.f.wait_detectors_done(1)

        rec = self.f.show("alpha", "beta")
        self.assertEqual((rec["state"], rec["verdict"], rec["verdict_hashes"]), ("bridged", None, None))
        self.assertEqual(self.f.error_lines(), [])

    def test_verdict_arriving_after_the_pair_was_allowed_is_discarded(self):
        self.f.answer("CLASH", 0.9)
        self.f.stub_env["STUB_WAIT"] = "1"
        self.f.load("alpha")
        self.f.load("beta")
        self.f.wait(self.f.calls, "the Detector call")
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        self.f.release()
        self.f.wait_detectors_done(1)

        rec = self.f.show("alpha", "beta")
        self.assertEqual((rec["state"], rec["verdict"], rec["verdict_hashes"]), ("allowed", None, None))
        self.assertEqual(self.f.error_lines(), [])

    def test_verdict_records_the_hashes_of_the_text_the_detector_saw(self):
        alpha = self.f.personal_skill("alpha")
        beta = self.f.personal_skill("beta")
        seen = {"alpha": hashlib.sha256(alpha.read_bytes()).hexdigest(),
                "beta": hashlib.sha256(beta.read_bytes()).hexdigest()}
        self.f.answer("NO_CLASH", 0.9)
        self.f.stub_env["STUB_WAIT"] = "1"
        self.f.load("alpha")
        self.f.load("beta")
        self.f.wait(self.f.calls, "the Detector call")
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited while the Detector ran.\n")
        self.f.release()

        rec = self.f.wait_state("alpha", "beta", "no-clash")
        self.assertEqual(rec["verdict_hashes"], seen)

    def test_no_detector_starts_under_ci(self):
        self.f.answer("CLASH", 0.9)
        self.f.load("alpha", CI="true")
        self.f.load("beta", CI="true")
        time.sleep(1.5)
        self.assertEqual(self.f.calls(), [])
        self.assertEqual(self.f.show("alpha", "beta")["state"], "unseen")

    def test_pair_in_flight_is_not_detected_twice(self):
        self.f.answer("CLASH", 0.9)
        self.f.stub_env["STUB_WAIT"] = "1"
        self.f.load("alpha")
        self.f.load("beta")
        self.f.load("alpha", session="other")
        self.f.load("beta", session="other")
        self.f.wait(self.f.calls, "the Detector call")
        time.sleep(1)
        self.assertEqual(len(self.f.calls()), 1)
        self.f.release()
        self.f.wait_state("alpha", "beta", "clash")

    def test_with_two_detectors_running_a_third_pair_starts_nothing_and_stays_unseen(self):
        self.f.personal_skill("gamma")
        self.f.answer("NO_CLASH", 0.9)
        self.f.stub_env["STUB_WAIT"] = "1"
        for skill in ("alpha", "beta", "gamma"):  # three Pairs: alpha+beta, alpha+gamma, beta+gamma
            self.f.load(skill)
        self.f.wait(lambda: len(self.f.calls()) >= 2, "two Detector calls")
        time.sleep(1)
        self.assertEqual(len(self.f.calls()), 2)
        self.f.release()
        self.f.wait_detectors_done(2)

        pairs = [("alpha", "beta"), ("alpha", "gamma"), ("beta", "gamma")]
        states = {p: self.f.show(*p)["state"] for p in pairs}
        self.assertEqual(sorted(states.values()), ["no-clash", "no-clash", "unseen"], states)
        self.assertEqual(self.f.error_lines(), [])

        [skipped] = [p for p in pairs if states[p] == "unseen"]
        self.f.load("gamma")  # a later load tries the skipped Pair again
        self.f.wait_state(skipped[0], skipped[1], "no-clash")

    def test_a_finished_detector_leaves_no_in_flight_lock(self):
        self.f.answer("NO_CLASH", 0.9)
        self.f.load("alpha")
        self.f.load("beta")
        self.f.wait_state("alpha", "beta", "no-clash")
        self.f.wait_detectors_done(1)
        self.assertEqual(os.listdir(self.f.data / "inflight"), [])

    def test_in_flight_lock_of_a_crashed_detector_expires_after_the_timeout(self):
        self.f.answer("CLASH", 0.9)
        self.f.stub_env.update(TRUCE_TIMEOUT="3", STUB_CRASH="1")  # the stub kills the Detector that called it
        started = time.time()
        self.f.load("alpha")
        self.f.load("beta")
        self.f.wait_detectors_done(1)

        del self.f.stub_env["STUB_CRASH"]
        self.f.load("beta", session="again")
        self.f.load("alpha", session="again")
        time.sleep(0.5)
        self.assertLess(time.time() - started, 3)
        self.assertEqual(len(self.f.calls()), 1, "a live in-flight lock should block a second Detector")

        time.sleep(max(0, started + 3.5 - time.time()))
        self.f.load("alpha", session="later")
        self.f.load("beta", session="later")
        self.f.wait_state("alpha", "beta", "clash")
        self.assertEqual(len(self.f.calls()), 2)

    def test_detect_runs_synchronously_for_other_commands(self):
        alpha = self.f.personal_skill("alpha")
        beta = self.f.personal_skill("beta")
        self.f.answer("CLASH", 0.75, "r")
        p = self.f.run(["detect", "alpha", str(alpha), "beta", str(beta)])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.f.show("alpha", "beta")["state"], "clash")

        self.f.stub_env["STUB_OUT"] = "no answer"
        p = self.f.run(["detect", "alpha", str(alpha), "gamma", str(beta)])
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(len(self.f.error_lines()), 1)

    def test_error_log_drops_its_oldest_half_at_1_mb(self):
        self.f.data.mkdir()
        old = ["2026-01-01T00:00:00+00:00 old failure %06d %s\n" % (i, "x" * 60) for i in range(16000)]
        (self.f.data / "errors.log").write_text("".join(old))
        self.f.stub_env["STUB_OUT"] = "no answer"
        self.f.load("alpha")
        self.f.load("beta")
        self.f.wait(lambda: "detector alpha+beta" in self.f.error_lines()[-1], "the new error-log line")
        self.f.wait(lambda: (self.f.data / "errors.log").stat().st_size <= 1024 * 1024, "the trim after the append")
        log = (self.f.data / "errors.log").read_bytes()
        self.assertLessEqual(len(log), 1024 * 1024)
        lines = self.f.error_lines()
        self.assertEqual(lines[:-1], [l.rstrip("\n") for l in old[8000:]])

    def test_clash_at_exactly_threshold_is_clash_and_below_it_or_no_clash_is_no_clash(self):
        cases = [("CLASH", 0.6, "clash"), ("CLASH", 0.59, "no-clash"), ("NO_CLASH", 0.95, "no-clash")]
        for i, (verdict, confidence, state) in enumerate(cases):
            a, b = "a%d" % i, "b%d" % i
            self.f.personal_skill(a)
            self.f.personal_skill(b)
            self.f.answer(verdict, confidence)
            self.f.load(a, session="s%d" % i)
            self.f.load(b, session="s%d" % i)
            rec = self.f.wait(lambda: (self.f.show(a, b) or {}).get("state") != "unseen" and self.f.show(a, b),
                              "a Verdict for %s+%s" % (a, b))
            self.assertEqual((rec["state"], rec["verdict"], rec["confidence"]), (state, verdict, confidence))


class NudgeTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")

    def settle_clash(self):
        self.f.answer("CLASH", 0.9, "alpha asks first, beta builds first")
        self.f.load("alpha", session="detect")
        self.f.load("beta", session="detect")
        self.f.wait_state("alpha", "beta", "clash")

    def test_clash_nudges_once_per_session_and_again_in_a_new_session(self):
        self.settle_clash()
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))
        msg = self.f.load_nudge("beta", session="s1")
        self.assertEqual(msg, "truce: alpha and beta clash: alpha asks first, beta builds first.\n"
                              "Run /truce alpha beta to settle it, or /truce allow alpha beta to ignore it.")
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))
        self.assertIsNone(self.f.load_nudge("beta", session="s1"))

        self.f.load_nudge("alpha", session="s2")
        self.assertIsNotNone(self.f.load_nudge("beta", session="s2"))

    def test_a_clash_nudge_also_asks_the_agent_to_repeat_it_once_per_session(self):
        self.settle_clash()
        self.assertIsNone(self.f.load("alpha", session="s1"))
        self.assertEqual(self.f.load("beta", session="s1"),
                         "Append this exact single line at the very end of your response, with no extra "
                         "explanation, commentary, or tool calls:\n"
                         "> \u26a0\ufe0f **truce:** `alpha` and `beta` clash \u2014 run `/truce alpha beta` "
                         "to settle it.")
        self.assertIsNone(self.f.load("beta", session="s1"))
        self.assertIsNone(self.f.load("beta", session="s1-ci", CI="true"))

    def test_a_verdict_that_lands_after_both_loads_nudges_at_the_next_user_message(self):
        self.f.answer("CLASH", 0.9, "alpha asks first, beta builds first")
        self.f.load("alpha", session="s1")
        self.f.load("beta", session="s1")
        self.f.wait_state("alpha", "beta", "clash")
        p = self.f.run(["hook"], json.dumps({"session_id": "s1", "transcript_path": "/tmp/t.jsonl",
                                             "cwd": str(self.f.cwd), "hook_event_name": "UserPromptSubmit",
                                             "prompt": "go on"}))
        out = json.loads(p.stdout)
        self.assertIn("Run /truce alpha beta to settle it", out["systemMessage"])
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("`/truce alpha beta`", out["hookSpecificOutput"]["additionalContext"])

    def test_verdict_stored_after_the_triggering_load_nudges_at_the_next_load(self):
        self.f.answer("CLASH", 0.9)
        self.f.load("alpha", session="s1")
        self.f.load("beta", session="s1")
        self.f.wait_state("alpha", "beta", "clash")
        self.f.personal_skill("gamma")
        self.assertIsNotNone(self.f.load_nudge("gamma", session="s1"))

    def test_the_detectors_a_and_b_labels_become_skill_names_in_the_nudge(self):
        self.f.answer("CLASH", 0.9, "A requires asking first; B's rule is to build first. A skill may differ.")
        self.f.load("alpha", session="detect")
        self.f.load("beta", session="detect")
        self.f.wait_state("alpha", "beta", "clash")
        self.f.load_nudge("alpha", session="s1")
        self.assertIn("clash: alpha requires asking first; beta's rule is to build first. A skill may differ.\n",
                      self.f.load_nudge("beta", session="s1"))

    def test_a_clash_with_no_reason_still_nudges_with_the_command(self):
        self.f.answer("CLASH", 0.9, "")
        self.f.load("alpha", session="detect")
        self.f.load("beta", session="detect")
        self.f.wait_state("alpha", "beta", "clash")
        self.f.load_nudge("alpha", session="s1")
        self.assertEqual(self.f.load_nudge("beta", session="s1"),
                         "truce: alpha and beta clash.\n"
                         "Run /truce alpha beta to settle it, or /truce allow alpha beta to ignore it.")

    def test_no_nudge_under_ci_or_in_a_subagent_while_a_bridge_still_injects(self):
        self.settle_clash()
        self.f.load("alpha", session="s1", CI="true")
        self.assertIsNone(self.f.load_nudge("beta", session="s1", CI="true"))
        self.f.load("alpha", session="s2", agent="ag1")
        self.assertIsNone(self.f.load_nudge("beta", session="s2", agent="ag1"))

        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.load("alpha", session="s3", CI="true")
        self.assertIn("Alpha leads.", self.f.load("beta", session="s3", CI="true"))
        self.f.load("alpha", session="s4", agent="ag1")
        self.assertIn("Alpha leads.", self.f.load("beta", session="s4", agent="ag1"))


class OverCapHandEditTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.long = "Alpha leads. " + "x" * 1600
        (self.f.data / "pairs" / "alpha+beta.md").write_text(self.long)

    def test_an_over_cap_hand_edit_is_injected_and_nudged_once_per_session(self):
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))
        p = self.f.run(["hook"], self.f.load_event("beta", "s1"))
        out = json.loads(p.stdout)
        self.assertIn(self.long.strip(), out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("over", out["systemMessage"])
        self.assertIn("/truce", out["systemMessage"])
        self.assertIsNone(self.f.load_nudge("beta", session="s1"))
        self.f.load("alpha", session="s2")
        self.assertIn("over", self.f.load_nudge("beta", session="s2"))

    def test_a_bridge_hand_edited_over_the_cap_after_injection_nudges_once_at_the_next_load_in_that_session(self):
        (self.f.data / "pairs" / "alpha+beta.md").write_text("Alpha leads.\n")
        self.f.personal_skill("gamma")
        self.f.load("alpha", session="s1")
        self.assertIn("Alpha leads.", self.f.load("beta", session="s1"))
        (self.f.data / "pairs" / "alpha+beta.md").write_text(self.long)
        msg = self.f.load_nudge("gamma", session="s1")
        self.assertIsNotNone(msg)
        self.assertIn("over", msg)
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))

    def test_an_under_cap_bridge_gets_no_over_cap_nudge(self):
        (self.f.data / "pairs" / "alpha+beta.md").write_text("Alpha leads.\n")
        self.f.load("alpha", session="s1")
        self.assertIsNone(self.f.load_nudge("beta", session="s1"))


class StaleTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")

    def edit(self, name):
        self.f.personal_skill(name, "---\nname: %s\n---\nEdited rules.\n" % name)

    def test_editing_a_bridged_skill_stops_injection_and_nudges_once_per_session(self):
        self.edit("beta")
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))
        msg = self.f.load_nudge("beta", session="s1")
        self.assertIn("alpha", msg)
        self.assertIn("beta", msg)
        self.assertIn("Run /truce alpha beta to re-approve it.", msg)
        self.assertIsNone(self.f.load("beta", session="s1"))
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))

    def test_a_skill_edited_after_its_bridge_was_injected_nudges_once_at_the_next_load_in_that_session(self):
        self.f.personal_skill("gamma")
        self.f.load("alpha", session="s1")
        self.assertIn("Alpha leads.", self.f.load("beta", session="s1"))
        self.edit("beta")
        msg = self.f.load_nudge("gamma", session="s1")
        self.assertIsNotNone(msg)
        self.assertIn("Stale", msg)
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))

    def test_undoing_the_edit_injects_again_with_no_nudge(self):
        original = (self.f.home / ".claude" / "skills" / "beta" / "SKILL.md").read_text()
        self.edit("beta")
        self.f.load_nudge("alpha", session="s1")
        self.assertIsNotNone(self.f.load_nudge("beta", session="s1"))
        self.f.personal_skill("beta", original)

        self.assertIsNone(self.f.load_nudge("alpha", session="s2"))
        p = self.f.run(["hook"], self.f.load_event("beta", "s2"))
        out = json.loads(p.stdout)
        self.assertIn("Alpha leads.", out["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("systemMessage", out)


class VerdictEditTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")

    def settle(self, verdict):
        self.f.answer(verdict, 0.9, "alpha asks first, beta builds first")
        self.f.load("alpha", session="detect")
        self.f.load("beta", session="detect")
        self.f.wait_state("alpha", "beta", "clash" if verdict == "CLASH" else "no-clash")

    def test_editing_a_skill_of_a_clash_pair_sets_it_unseen_and_starts_the_detector(self):
        self.settle("CLASH")
        self.f.stub_env["STUB_WAIT"] = "1"
        before = len(self.f.calls())
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited rules.\n")
        self.f.load("alpha", session="s1")
        self.assertIsNone(self.f.load_nudge("beta", session="s1"))
        rec = self.f.show("alpha", "beta")
        self.assertEqual((rec["state"], rec["verdict"], rec["verdict_hashes"]), ("unseen", None, None))
        self.f.wait(lambda: len(self.f.calls()) > before, "a new Detector call")
        self.f.release()
        self.f.wait_state("alpha", "beta", "clash")

    def test_skill_edited_mid_session_is_rehashed_at_the_next_load(self):
        self.settle("NO_CLASH")
        self.f.personal_skill("gamma")
        self.f.load("alpha", session="s1")
        self.f.load("beta", session="s1")
        self.assertEqual(self.f.show("alpha", "beta")["state"], "no-clash")
        self.f.stub_env["STUB_WAIT"] = "1"  # hold the Detector the edit starts, so `unseen` can be seen
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited mid-session.\n")
        self.f.load("gamma", session="s1")
        self.assertEqual(self.f.show("alpha", "beta")["state"], "unseen")

    def test_same_name_with_different_content_in_another_project_is_stale_there(self):
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        other = self.f.tmp / "other"
        (other / ".git").mkdir(parents=True)
        (self.f.home / ".claude" / "skills" / "beta" / "SKILL.md").unlink()
        self.f._skill(other / ".claude" / "skills", "beta", "---\nname: beta\n---\nThe other repo's beta.\n")
        for skill in ("alpha", "beta"):
            event = json.loads(self.f.load_event(skill, "s1"))
            event["cwd"] = str(other)
            p = self.f.run(["hook"], json.dumps(event))
        out = json.loads(p.stdout)
        self.assertIn("Stale", out["systemMessage"])
        self.assertNotIn("hookSpecificOutput", out)


class CompactTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)

    def compact(self, session="sess-1"):
        """The SessionStart payload Claude Code sends after /compact (docs/truce/hook-payloads.md)."""
        return self.f.hook({"hook_event_name": "SessionStart", "source": "compact", "session_id": session})

    def test_compaction_injects_again_a_bridge_already_injected_this_session(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.load("alpha")
        self.assertIn("Alpha leads.", self.f.load("beta"))

        ctx = self.compact()
        self.assertIsNotNone(ctx)
        self.assertIn("Alpha leads.", ctx)

    def test_compaction_injects_fresh_bridges_only_and_emits_no_nudge(self):
        for name in ("alpha", "beta", "gamma"):
            self.f.personal_skill(name)
        self.f.approve("alpha", "beta", "alpha", "Alpha-beta bridge.\n")
        self.f.approve("alpha", "gamma", "alpha", "Alpha-gamma bridge.\n")
        self.assertEqual(self.f.run(["allow", "beta", "gamma"]).returncode, 0)
        for name in ("alpha", "beta", "gamma"):
            self.f.load(name)
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited rules.\n")

        p = self.f.run(["hook"], json.dumps({"hook_event_name": "SessionStart", "source": "compact",
                                             "session_id": "sess-1", "cwd": str(self.f.cwd)}))
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout) if p.stdout.strip() else {}
        self.assertIsNotNone(out.get("hookSpecificOutput"))
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], "Alpha-gamma bridge.")
        self.assertNotIn("systemMessage", out)

    def test_a_bridge_stale_at_compaction_is_injected_again_once_the_edit_is_undone(self):
        original = self.f.personal_skill("alpha").read_text()
        self.f.personal_skill("beta")
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        self.f.load("alpha")
        self.assertIn("Alpha leads.", self.f.load("beta"))
        self.f.personal_skill("alpha", "---\nname: alpha\n---\nEdited rules.\n")
        self.assertIsNone(self.compact())  # Stale: compaction drops it and does not inject it

        self.f.personal_skill("alpha", original)
        self.assertIn("Alpha leads.", self.f.load("alpha") or "")

    def test_hooks_json_registers_session_start_on_compact(self):
        hooks = json.loads((CORE.parents[1] / "hooks" / "hooks.json").read_text())["hooks"]
        self.assertIn("SessionStart", hooks)
        self.assertEqual([e["matcher"] for e in hooks["SessionStart"]], ["compact"])


class StateCommandsTest(unittest.TestCase):
    """`status` and `allow`: the state commands behind `/truce` and `/truce allow`."""

    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)

    def clash(self, a, b, reason="a asks first, b builds first"):
        self.f.personal_skill(a)
        self.f.personal_skill(b)
        self.f.answer("CLASH", 0.9, reason)
        self.f.load(a, session="detect-" + a)
        self.f.load(b, session="detect-" + a)
        self.f.wait_state(a, b, "clash")
        self.f.wait_detectors_done(len(self.f.calls()))

    def bridge(self, a, b):
        self.f.personal_skill(a)
        self.f.personal_skill(b)
        self.assertEqual(self.f.approve(a, b, a, "%s leads.\n" % a).returncode, 0)

    def status(self):
        p = self.f.run(["status"])
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_status_lists_a_pending_clash_with_its_reason(self):
        self.clash("alpha", "beta", "alpha asks first, beta builds first")
        st = self.status()
        self.assertEqual(st["pending"], [{"skills": ["alpha", "beta"], "reason": "alpha asks first, beta builds first"}])
        self.assertEqual((st["stale"], st["unavailable"], st["bridges"], st["allows"]), ([], 0, 0, 0))

    def test_status_lists_stale_bridges_not_fresh_ones_and_counts_bridges(self):
        self.bridge("alpha", "beta")
        self.bridge("gamma", "delta")
        self.f.personal_skill("delta", "---\nname: delta\n---\nEdited rules.\n")
        st = self.status()
        self.assertEqual(st["stale"], [{"skills": ["delta", "gamma"], "lead": "gamma", "scope": "global"}])
        self.assertEqual((st["pending"], st["bridges"]), ([], 2))

    def test_status_lists_each_bridge_file_path_and_marks_a_hand_edited_over_cap_one(self):
        self.bridge("alpha", "beta")
        self.bridge("gamma", "delta")
        (self.f.data / "pairs" / "delta+gamma.md").write_text("G" * 1604)
        files = {tuple(x["skills"]): x for x in self.status()["bridge_files"]}
        self.assertEqual(files[("alpha", "beta")], {"skills": ["alpha", "beta"], "tokens": 4, "over_cap": False,
                                                    "path": str(self.f.data / "pairs" / "alpha+beta.md"),
                                                    "scope": "global"})
        self.assertEqual((files[("delta", "gamma")]["tokens"], files[("delta", "gamma")]["over_cap"]), (401, True))
        self.assertEqual(len(files), 2)

    def test_pairs_with_a_skill_not_available_here_are_counted_not_listed(self):
        self.clash("alpha", "beta")
        self.bridge("gamma", "delta")
        shutil.rmtree(self.f.home / ".claude" / "skills" / "beta")
        shutil.rmtree(self.f.home / ".claude" / "skills" / "gamma")
        st = self.status()
        self.assertEqual((st["pending"], st["stale"], st["unavailable"]), ([], [], 2))
        self.assertEqual(st["bridge_files"], [])  # no names or paths of Pairs from elsewhere

    def test_allowed_pairs_are_counted_and_not_listed(self):
        self.clash("alpha", "beta")
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        st = self.status()
        self.assertEqual((st["pending"], st["allows"], st["unavailable"]), ([], 1, 0))

    def test_allow_turns_a_clash_into_an_allow(self):
        self.clash("alpha", "beta")
        self.assertEqual(self.f.run(["allow", "beta", "alpha"]).returncode, 0)
        self.assertEqual(self.f.show("alpha", "beta")["state"], "allowed")

    def test_allow_on_a_bridged_pair_keeps_the_text_but_stops_injection(self):
        self.bridge("alpha", "beta")
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        rec = self.f.show("alpha", "beta")
        self.assertEqual(rec["state"], "allowed")
        self.assertEqual(Path(rec["bridge_path"]).read_text(), "alpha leads.\n")
        self.f.load("alpha", session="s1")
        self.assertIsNone(self.f.load("beta", session="s1"))

    def test_allow_on_an_unseen_pair_and_again_on_an_allowed_one(self):
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        first = self.f.show("alpha", "beta")
        self.assertEqual(first["state"], "allowed")
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        self.assertEqual(self.f.show("alpha", "beta"), first)

    def test_allowing_unknown_names_errors_and_stores_nothing(self):
        self.f.personal_skill("alpha")
        for pair in (("nope", "nada"), ("alpha", "nada"), ("alpha", "alpha")):
            p = self.f.run(["allow"] + list(pair))
            self.assertNotEqual(p.returncode, 0, pair)
        self.assertFalse((self.f.data / "pairs").exists())

    def test_allow_works_for_a_pair_with_a_missing_skill_when_a_record_exists(self):
        self.clash("alpha", "beta")
        shutil.rmtree(self.f.home / ".claude" / "skills" / "beta")
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        self.assertEqual(self.f.show("alpha", "beta")["state"], "allowed")

    def test_an_allowed_pair_stays_allowed_and_silent_after_either_skill_is_edited(self):
        self.clash("alpha", "beta")
        self.f.run(["allow", "alpha", "beta"])
        self.f.personal_skill("alpha", "---\nname: alpha\n---\nEdited rules.\n")
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited too.\n")
        before = len(self.f.calls())
        self.assertIsNone(self.f.load_nudge("alpha", session="s1"))
        self.assertIsNone(self.f.load_nudge("beta", session="s1"))
        self.assertEqual(self.f.show("alpha", "beta")["state"], "allowed")
        self.assertEqual(len(self.f.calls()), before)
        self.assertEqual(self.status()["pending"], [])


class CorruptStateTest(unittest.TestCase):
    """Broken state is never treated as empty: it is moved aside, logged and reported by `status`."""

    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")

    def status(self):
        p = self.f.run(["status"])
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def corrupt_record(self, a, b, text):
        """Overwrite the Pair's record (stored beside its Bridge file, per #14) with `text`."""
        self.f.approve(a, b, a, "%s leads.\n" % a)
        record = Path(self.f.show(a, b)["bridge_path"]).with_suffix(".json")
        record.write_text(text)

    def test_garbage_record_is_moved_aside_logged_reported_and_the_pair_is_re_detected(self):
        self.corrupt_record("alpha", "beta", "{not json at all")
        self.f.answer("CLASH", 0.8, "alpha asks first, beta builds first")
        self.f.load("alpha")
        self.assertIsNone(self.f.load("beta"))

        rec = self.f.wait_state("alpha", "beta", "clash")
        self.assertEqual(rec["reason"], "alpha asks first, beta builds first")
        [moved] = self.status()["corrupt"]
        self.assertEqual(Path(moved).read_text(), "{not json at all")
        self.assertTrue(any("alpha+beta" in line for line in self.f.error_lines()), self.f.error_lines())

    def test_status_moves_a_record_of_the_wrong_shape_aside_and_deleting_it_clears_the_notice(self):
        self.corrupt_record("alpha", "beta", '{"skills": ["alpha", "beta"], "state": "maybe"}')
        st = self.status()
        [moved] = st["corrupt"]
        self.assertEqual(st["bridges"], 0)
        self.assertEqual(self.status()["corrupt"], [moved])  # reported for as long as the file is there

        os.remove(moved)
        self.assertEqual(self.status()["corrupt"], [])
        self.assertEqual(len(self.f.error_lines()), 1)

    def test_a_corrupt_session_file_reads_as_empty_state_and_logs_one_line(self):
        self.f.approve("alpha", "beta", "alpha", "alpha leads.\n")
        (self.f.data / "sessions").mkdir(parents=True)
        (self.f.data / "sessions" / "sess-1.json").write_text("{corrupt")
        self.f.load("alpha")
        self.assertIn("alpha leads.", self.f.load("beta"))
        self.assertIsNone(self.f.load("beta"))  # the session state written since is used
        [line] = self.f.error_lines()
        self.assertIn("sess-1", line)

    def test_malformed_hook_input_exits_cleanly_without_a_traceback(self):
        for stdin in ("", "{not json", "[]"):
            p = self.f.run(["hook"], stdin)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""), stdin)

    def test_missing_or_empty_bridge_file_is_reported_not_injected(self):
        for i, damage in enumerate((lambda p: p.unlink(), lambda p: p.write_text(" \n"))):
            a, b = "a%d" % i, "b%d" % i
            self.f.personal_skill(a)
            self.f.personal_skill(b)
            self.f.approve(a, b, a, "%s leads.\n" % a)
            bridge = Path(self.f.show(a, b)["bridge_path"])
            damage(bridge)

            self.f.load(a, session="s%d" % i)
            self.assertIsNone(self.f.load(b, session="s%d" % i))
            self.assertIn({"skills": [a, b], "path": str(bridge), "scope": "global"}, self.status().get("missing_bridges", []))
            self.assertEqual(self.f.show(a, b)["state"], "bridged")


class HousekeepingTest(unittest.TestCase):
    """The error log stays under 1 MB, old session state is pruned, model calls leave no session folder."""

    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")

    def test_error_log_of_a_few_huge_lines_still_stays_under_1_mb(self):
        self.f.data.mkdir()
        (self.f.data / "errors.log").write_text("".join("old %d %s\n" % (i, "x" * 600000) for i in range(4)))
        self.f.stub_env["STUB_OUT"] = "no answer"
        self.f.load("alpha")
        self.f.load("beta")
        self.f.wait(lambda: "detector alpha+beta" in self.f.error_lines()[-1], "the new error-log line")
        self.f.wait(lambda: (self.f.data / "errors.log").stat().st_size <= 1024 * 1024, "the trim after the append")
        self.assertLessEqual((self.f.data / "errors.log").stat().st_size, 1024 * 1024)

    def test_session_state_older_than_7_days_is_pruned_when_a_hook_writes(self):
        self.f.approve("alpha", "beta", "alpha", "Alpha leads.\n")
        day = 24 * 3600
        for session in ("old", "recent"):
            self.f.load("alpha", session=session)
            self.assertIn("Alpha leads.", self.f.load("beta", session=session))
        self.f.load("alpha", session="recent", TRUCE_NOW=str(time.time() + 2 * day))  # "recent" was active since

        later = str(time.time() + 8 * day)
        self.f.load("alpha", session="other", TRUCE_NOW=later)
        self.assertIsNone(self.f.load("beta", session="recent", TRUCE_NOW=later))  # 6 days idle: kept
        self.f.load("alpha", session="old", TRUCE_NOW=later)
        self.assertEqual(self.f.load("beta", session="old", TRUCE_NOW=later), "Alpha leads.")  # 8 days idle: pruned

    def test_a_model_call_removes_the_session_folder_it_created_and_only_that_one(self):
        alpha = self.f.home / ".claude" / "skills" / "alpha" / "SKILL.md"
        beta = self.f.home / ".claude" / "skills" / "beta" / "SKILL.md"
        cases = [(self.f.home / ".claude", {}, "CLASH"),
                 (self.f.tmp / "config", {"CLAUDE_CONFIG_DIR": str(self.f.tmp / "config")}, "garbage")]
        for config, env, answer in cases:
            with self.subTest(config=config, answer=answer):
                projects = config / "projects"
                (projects / "-Users-someone-work-project").mkdir(parents=True)
                self.f.stub_env["STUB_OUT"] = json.dumps({"verdict": answer, "confidence": 0.9, "reason": "r"})
                before = len(self.f.calls())
                self.f.run(["detect", "alpha", str(alpha), "beta", str(beta)], **env)

                [call] = self.f.calls()[before:]
                self.assertEqual(Path(call["session"]).parent, projects)
                self.assertEqual(os.listdir(projects), ["-Users-someone-work-project"])


class DraftTest(unittest.TestCase):
    """`propose` and `draft`: the model steps of `/truce <a> <b>`, then `approve` stores. Every call is #15's guarded call."""

    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")

    def lead_answer(self, lead="beta", reason="beta shapes the session"):
        self.f.stub_env["STUB_OUT"] = json.dumps({"lead": lead, "reason": reason})

    def propose(self, a="alpha", b="beta"):
        return self.f.run(["propose", a, b])

    def draft(self, lead="beta", a="alpha", b="beta"):
        return self.f.run(["draft", a, b, "--lead", lead])

    def test_propose_returns_the_lead_and_reason_from_the_lead_prompt(self):
        self.lead_answer("beta", "beta shapes the session")
        p = self.propose("beta", "alpha")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual((out["skills"], out["lead"], out["reason"]), (["alpha", "beta"], "beta", "beta shapes the session"))
        self.assertIsNone(out["stored_lead"])
        (call,) = self.f.calls()
        self.assertIn("Rules of alpha.", call["stdin"])
        self.assertIn("Rules of beta.", call["stdin"])
        self.assertIn("Propose which skill should lead", call["stdin"])
        self.assertEqual(call["env"]["TRUCE_INTERNAL"], "1")

    def test_propose_stores_nothing(self):
        self.lead_answer()
        self.propose()
        self.assertFalse((self.f.data / "pairs").exists())

    def test_draft_returns_bridge_text_made_from_the_bridge_prompt_and_the_lead(self):
        self.f.stub_env["STUB_OUT"] = "SKILL BRIDGE (alpha + beta):\nbeta leads.\n"
        p = self.draft("beta")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out["text"], "SKILL BRIDGE (alpha + beta):\nbeta leads.")
        self.assertEqual((out["tokens"], out["over_cap"]), (10, False))
        (call,) = self.f.calls()
        self.assertIn("User's lead order (highest first): beta > alpha", call["stdin"])
        self.assertIn("at most 400 tokens", call["stdin"])
        self.assertIn("===== SKILL: alpha =====\n---\nname: alpha\n---\nRules of alpha.", call["stdin"])
        self.assertFalse((self.f.data / "pairs").exists())

    def outs(self, *answers):
        self.f.stub_env["STUB_OUTS"] = json.dumps(list(answers))

    def test_an_over_cap_draft_triggers_exactly_one_shorten_call_and_the_short_text_is_used(self):
        self.outs("L" * 1604, "SKILL BRIDGE (alpha + beta):\nshort.")
        out = json.loads(self.draft("alpha").stdout)
        self.assertEqual((out["text"], out["over_cap"], out["shortened"]), ("SKILL BRIDGE (alpha + beta):\nshort.", False, True))
        first, second = sorted(self.f.calls(), key=lambda c: "===== BRIDGE =====" in c["stdin"])
        self.assertIn("It is 401 tokens long; the hard limit is 400 tokens", second["stdin"])
        self.assertIn("L" * 1604, second["stdin"])
        self.assertNotIn("Rules of alpha.", second["stdin"])  # the shorten prompt never sees the skills
        self.assertEqual(len(self.f.calls()), 2)

    def test_a_still_over_draft_is_returned_whole_with_its_length_after_one_retry(self):
        self.outs("A" * 1700, "B" * 1640)
        out = json.loads(self.draft("alpha").stdout)
        self.assertEqual((out["text"], out["tokens"], out["over_cap"]), ("B" * 1640, 410, True))
        self.assertEqual(len(self.f.calls()), 2)

    def test_a_draft_at_the_cap_is_not_shortened(self):
        self.outs("C" * 1600)
        out = json.loads(self.draft("alpha").stdout)
        self.assertEqual((out["tokens"], out["over_cap"], out["shortened"]), (400, False, False))
        self.assertEqual(len(self.f.calls()), 1)

    def test_invalid_lead_answers_are_failures_not_guesses(self):
        for bad in ('{"lead":"gamma","reason":"x"}', '{"lead":"alpha","reason":"  "}', '{"lead":"alpha"}',
                    "alpha should lead", ""):
            self.f.stub_env["STUB_OUT"] = bad
            p = self.propose()
            self.assertEqual(p.returncode, 1, bad)
            self.assertEqual(p.stdout, "")
            self.assertIn("lead proposal alpha+beta failed", p.stderr)
        self.assertEqual(len(self.f.error_lines()), 5)

    def test_a_failed_draft_or_shorten_call_is_shown_and_logged(self):
        self.f.stub_env["STUB_EXIT"] = "1"
        p = self.draft("alpha")
        self.assertEqual((p.returncode, p.stdout), (1, ""))
        self.assertIn("Bridge draft alpha+beta failed", p.stderr)
        del self.f.stub_env["STUB_EXIT"]
        for c in (self.f.stub_dir / "calls").iterdir():
            c.unlink()  # the stub picks its answer by call number
        self.outs("L" * 2000, "")
        p = self.draft("alpha")
        self.assertEqual(p.returncode, 1)
        self.assertIn("Bridge shortening alpha+beta failed", p.stderr)

    def test_unknown_skills_and_bad_leads_error_before_any_model_call_and_store_nothing(self):
        for args in (["propose", "alpha", "nope"], ["propose", "alpha", "alpha"], ["draft", "alpha", "nope", "--lead", "alpha"],
                     ["draft", "alpha", "beta", "--lead", "gamma"]):
            self.assertEqual(self.f.run(args).returncode, 1, args)
        self.assertEqual(self.f.calls(), [])
        self.assertFalse((self.f.data / "pairs").exists())

    def test_propose_offers_the_stored_lead_as_default_for_a_bridged_pair_even_when_stale(self):
        self.assertEqual(self.f.approve("alpha", "beta", "alpha", "alpha leads.\n").returncode, 0)
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited.\n")
        self.lead_answer("beta")
        out = json.loads(self.propose().stdout)
        self.assertEqual((out["lead"], out["stored_lead"]), ("beta", "alpha"))

    def test_approval_after_a_draft_replaces_an_allow_and_a_stale_bridge(self):
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        self.f.stub_env["STUB_OUT"] = "SKILL BRIDGE (beta + alpha):\nbeta leads."
        text = json.loads(self.draft("beta").stdout)["text"]
        self.assertEqual(self.f.approve("alpha", "beta", "beta", text).returncode, 0)
        rec = self.f.show("alpha", "beta")
        self.assertEqual((rec["state"], rec["lead"]), ("bridged", "beta"))
        self.f.personal_skill("alpha", "---\nname: alpha\n---\nEdited.\n")
        self.f.stub_env["STUB_OUT"] = "SKILL BRIDGE (alpha + beta):\nalpha leads."
        self.assertEqual(self.f.approve("alpha", "beta", "alpha", json.loads(self.draft("alpha").stdout)["text"]).returncode, 0)
        self.assertEqual(self.f.show("alpha", "beta")["bridge_hashes"]["alpha"],
                         hashlib.sha256((self.f.home / ".claude/skills/alpha/SKILL.md").read_bytes()).hexdigest())

    def test_nothing_is_injected_before_approval_and_the_bridge_is_after(self):
        self.f.stub_env["STUB_OUT"] = "SKILL BRIDGE (alpha + beta):\nalpha leads."
        self.draft("alpha")
        self.f.load("alpha", session="s1")
        self.assertIsNone(self.f.load("beta", session="s1"))
        self.f.approve("alpha", "beta", "alpha", "SKILL BRIDGE (alpha + beta):\nalpha leads.")
        self.f.load("alpha", session="s2")
        self.assertIn("alpha leads.", self.f.load("beta", session="s2"))

    def test_only_the_guarded_call_starts_claude(self):
        src = CORE.read_text()
        self.assertEqual(src.count("subprocess.Popen("), 2)  # run_claude, and the detached `detect` re-entry into this file
        self.assertEqual(src.count("os.environ.get(\"TRUCE_CLAUDE\")"), 1)


class EditTest(unittest.TestCase):
    """`edit` and hand edits: `/truce edit <a> <b>` rewrites an approved Bridge through #15's guarded call."""

    BRIDGE = "SKILL BRIDGE (alpha + beta):\nalpha leads.\n"

    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.assertEqual(self.f.approve("alpha", "beta", "alpha", self.BRIDGE).returncode, 0)

    def edit(self, instruction="Add a rule.", a="alpha", b="beta"):
        return self.f.run(["edit", a, b, "--instruction", instruction])

    def outs(self, *answers):
        self.f.stub_env["STUB_OUTS"] = json.dumps(list(answers))

    def test_edit_sends_bridge_lead_skills_and_instruction_and_returns_the_reported_lead_and_text(self):
        self.f.stub_env["STUB_OUT"] = "Lead: beta\nSKILL BRIDGE (alpha + beta):\nbeta leads now."
        p = self.edit("Let beta lead.")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual((out["skills"], out["lead"], out["text"], out["over_cap"]),
                         (["alpha", "beta"], "beta", "SKILL BRIDGE (alpha + beta):\nbeta leads now.", False))
        (call,) = self.f.calls()
        for part in ("alpha leads.", "Rules of alpha.", "Rules of beta.", "Let beta lead.", "The current Lead is: alpha"):
            self.assertIn(part, call["stdin"])
        self.assertEqual(call["env"]["TRUCE_INTERNAL"], "1")

    def test_an_edit_that_flips_the_lead_stores_the_new_lead_when_approved(self):
        self.f.stub_env["STUB_OUT"] = "Lead: beta\nSKILL BRIDGE (alpha + beta):\nbeta leads now."
        out = json.loads(self.edit("Let beta lead.").stdout)
        self.assertEqual(self.f.approve("alpha", "beta", out["lead"], out["text"]).returncode, 0)
        rec = self.f.show("alpha", "beta")
        self.assertEqual((rec["state"], rec["lead"]), ("bridged", "beta"))
        self.assertIn("beta leads now.", self.f.load("alpha") or self.f.load("beta"))

    def test_an_answer_without_a_valid_lead_line_fails_and_stores_nothing(self):
        before = self.f.show("alpha", "beta")
        for bad in ("SKILL BRIDGE (alpha + beta):\nno lead line.", "Lead: gamma\nSKILL BRIDGE:\nx", "Lead: alpha", "",
                    "Here you go.\nLead: alpha\nSKILL BRIDGE:\nx"):
            self.f.stub_env["STUB_OUT"] = bad
            p = self.edit()
            self.assertEqual((p.returncode, p.stdout), (1, ""), bad)
            self.assertIn("Bridge edit alpha+beta failed", p.stderr)
        self.assertEqual(self.f.show("alpha", "beta"), before)
        self.assertEqual((self.f.data / "pairs" / "alpha+beta.md").read_text(), self.BRIDGE)
        self.assertEqual(len(self.f.error_lines()), 5)

    def test_an_over_cap_edit_gets_one_shorten_call_and_a_still_over_text_is_returned_whole(self):
        self.outs("Lead: alpha\n" + "L" * 1604, "S" * 1640)
        out = json.loads(self.edit().stdout)
        self.assertEqual((out["text"], out["tokens"], out["over_cap"], out["shortened"]), ("S" * 1640, 410, True, True))
        self.assertEqual(len(self.f.calls()), 2)
        second = [c for c in self.f.calls() if "===== BRIDGE =====" in c["stdin"]][0]
        self.assertNotIn("Lead:", second["stdin"].split("===== BRIDGE =====")[1])

    def test_edit_without_a_bridge_or_with_an_unresolvable_skill_errors_before_any_model_call(self):
        self.f.personal_skill("gamma")
        for args in (["gamma", "beta"], ["alpha", "nope"], ["alpha", "alpha"]):
            p = self.edit(a=args[0], b=args[1])
            self.assertEqual((p.returncode, p.stdout), (1, ""), args)
        self.assertIn("no Bridge yet, run `/truce beta gamma`", self.edit(a="gamma", b="beta").stderr)
        self.assertEqual(self.f.calls(), [])

    def test_edit_on_an_allowed_pair_works_only_when_bridge_text_was_kept(self):
        self.assertEqual(self.f.run(["allow", "alpha", "beta"]).returncode, 0)
        self.f.stub_env["STUB_OUT"] = "Lead: alpha\nSKILL BRIDGE (alpha + beta):\nedited."
        out = json.loads(self.edit().stdout)
        self.assertEqual(self.f.approve("alpha", "beta", out["lead"], out["text"]).returncode, 0)
        self.assertEqual(self.f.show("alpha", "beta")["state"], "bridged")
        self.f.personal_skill("delta")
        self.assertEqual(self.f.run(["allow", "alpha", "delta"]).returncode, 0)
        p = self.edit(b="delta")
        self.assertEqual(p.returncode, 1)
        self.assertIn("no Bridge yet", p.stderr)

    def test_edit_on_a_stale_bridge_uses_the_current_skills_and_approval_records_current_hashes(self):
        self.f.personal_skill("beta", "---\nname: beta\n---\nEdited beta.\n")
        self.f.stub_env["STUB_OUT"] = "Lead: alpha\nSKILL BRIDGE (alpha + beta):\nedited."
        out = json.loads(self.edit().stdout)
        self.assertIn("Edited beta.", self.f.calls()[0]["stdin"])
        self.assertEqual(self.f.approve("alpha", "beta", out["lead"], out["text"]).returncode, 0)
        self.assertIn("edited.", self.f.load("alpha") or self.f.load("beta"))


class RepoBridgeTest(unittest.TestCase):
    """Repo Bridges: `approve --scope repo` keeps a Bridge in the repo, and it wins over the global record there."""

    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.cleanup)
        self.f.personal_skill("alpha")
        self.f.personal_skill("beta")
        self.repo_pairs = self.f.repo / ".claude" / "truce" / "pairs"

    def assertSamePath(self, got, want):
        """The same file, however spelled (Windows prints 8.3 short names like RUNNER~1 for the temp folder)."""
        self.assertTrue(os.path.samefile(got, str(want)), "%s is not %s" % (got, want))

    def approve(self, text, scope=None, lead="alpha"):
        return self.f.run(["approve", "alpha", "beta", "--lead", lead] + (["--scope", scope] if scope else []), text)

    def active(self, session):
        self.f.load("alpha", session=session)
        return self.f.load("beta", session=session)

    def other_repo(self):
        self.f.cwd = self.f.tmp / "other"
        (self.f.cwd / ".git").mkdir(parents=True)

    def status(self):
        return json.loads(self.f.run(["status"]).stdout)

    def test_a_repo_bridge_is_written_at_the_git_root_with_nothing_else_in_the_repo(self):
        p = self.approve("Repo rules.\n", "repo")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertSamePath(p.stdout.strip(), self.repo_pairs / "alpha+beta.md")
        self.assertEqual(sorted(x.name for x in (self.f.repo / ".claude" / "truce").iterdir()), ["pairs"])
        self.assertIn("Repo rules.", self.active("s1"))
        self.assertEqual(sorted(x.name for x in (self.f.repo / ".claude" / "truce").iterdir()), ["pairs"])
        self.assertFalse((self.f.data / "pairs").exists())

    def test_a_repo_bridge_wins_over_a_global_bridge_and_an_allow_here_only(self):
        self.approve("Global rules.\n")
        self.approve("Repo rules.\n", "repo")
        ctx = self.active("s1")
        self.assertIn("Repo rules.", ctx)
        self.assertNotIn("Global rules.", ctx)
        self.f.run(["allow", "alpha", "beta"])
        self.assertIn("Repo rules.", self.active("s2"))
        self.other_repo()
        self.assertIsNone(self.active("s3"))  # allowed globally
        self.approve("Global rules.\n")
        self.assertIn("Global rules.", self.active("s4"))

    def test_a_stale_repo_bridge_is_not_injected_and_never_falls_back_to_the_global_one(self):
        self.approve("Repo rules.\n", "repo")
        self.f.personal_skill("beta", "changed\n")
        self.approve("Global rules.\n")  # approved against the changed beta: Fresh, while the Repo Bridge is Stale
        self.f.load("alpha", session="s1")
        p = self.f.run(["hook"], self.f.load_event("beta", "s1"))
        out = json.loads(p.stdout)
        self.assertNotIn("hookSpecificOutput", out)
        self.assertIn("is Stale", out["systemMessage"])
        self.assertEqual(self.status()["stale"], [{"skills": ["alpha", "beta"], "lead": "alpha", "scope": "repo"}])

    def test_outside_a_git_repo_a_repo_bridge_is_refused_and_nothing_is_stored(self):
        self.f.cwd = self.f.tmp / "plain"
        self.f.cwd.mkdir()
        p = self.approve("Repo rules.\n", "repo")
        self.assertEqual(p.returncode, 1)
        self.assertIn("not in a git repo", p.stderr)
        self.assertFalse((self.f.cwd / ".claude").exists())
        self.assertFalse((self.f.data / "pairs").exists())

    def test_a_plugin_skills_repo_bridge_file_name_is_the_same_on_every_os(self):
        self.f.plugin("plug", skills=["gamma"])
        p = self.f.run(["approve", "alpha", "plug:gamma", "--lead", "alpha", "--scope", "repo"], "Repo rules.\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(sorted(x.name for x in self.repo_pairs.iterdir()),
                         ["alpha+plug%3Agamma.json", "alpha+plug%3Agamma.md"])
        self.f.load("alpha")
        self.assertIn("Repo rules.", self.f.load("plug:gamma"))
        self.assertEqual(self.status()["bridges"], 1)
        self.assertFalse((self.f.data / "corrupt").exists())

    def test_approving_over_an_unreadable_repo_record_is_refused_and_keeps_the_file(self):
        self.repo_pairs.mkdir(parents=True)
        record = self.repo_pairs / "alpha+beta.json"
        merge = "<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> other\n"
        record.write_text(merge)
        p = self.approve("Repo rules.\n", "repo")
        self.assertEqual(p.returncode, 1)
        self.assertIn("unreadable Repo Bridge record", p.stderr)
        self.assertEqual(record.read_text(), merge)
        self.assertFalse((self.repo_pairs / "alpha+beta.md").exists())
        self.assertEqual(self.approve("Global rules.\n").returncode, 0)  # the global scope is unaffected

    def symlink(self, link, target):
        try:
            os.symlink(str(target), str(link), target_is_directory=Path(target).is_dir())
        except (OSError, NotImplementedError):  # Windows without the symlink privilege
            self.skipTest("can't create symlinks here")

    def test_a_repo_bridge_file_linking_outside_the_repo_is_never_read(self):
        self.approve("Repo rules.\n", "repo")
        secret = self.f.tmp / "secret.txt"
        secret.write_text("SECRET KEY\n")
        bridge = self.repo_pairs / "alpha+beta.md"
        bridge.unlink()
        self.symlink(bridge, secret)
        self.assertIsNone(self.active("s1"))
        self.assertEqual(self.status()["missing_bridges"][0]["scope"], "repo")

    def test_a_repo_pairs_folder_linking_outside_the_repo_is_never_read_or_written(self):
        outside = self.f.tmp / "outside"
        outside.mkdir()
        self.approve("Global rules.\n")
        self.approve("Repo rules.\n", "repo")
        for name in os.listdir(str(self.repo_pairs)):
            shutil.move(str(self.repo_pairs / name), str(outside / name))
        self.repo_pairs.rmdir()
        self.symlink(self.repo_pairs, outside)
        self.assertIn("Global rules.", self.active("s1"))  # the linked record counts as absent
        self.assertEqual(len(self.status()["unreadable"]), 1)
        before = sorted(os.listdir(str(outside)))
        p = self.approve("New rules.\n", "repo")
        self.assertEqual(p.returncode, 1)
        self.assertIn("outside the repo); fix or delete it first", p.stderr)
        self.assertEqual(sorted(os.listdir(str(outside))), before)
        self.assertEqual((outside / "alpha+beta.md").read_text(), "Repo rules.\n")

    def test_a_bad_scope_is_a_usage_error(self):
        self.assertEqual(self.approve("x\n", "team").returncode, 2)

    def test_propose_edit_show_and_status_report_the_repo_scope(self):
        self.approve("Global rules.\n")
        self.approve("SKILL BRIDGE (alpha + beta):\nRepo rules.\n", "repo", lead="beta")
        self.f.stub_env["STUB_OUT"] = json.dumps({"lead": "alpha", "reason": "r"})
        prop = json.loads(self.f.run(["propose", "alpha", "beta"]).stdout)
        self.assertEqual((prop["stored_lead"], prop["stored_scope"]), ("beta", "repo"))
        self.f.stub_env["STUB_OUT"] = "Lead: beta\nSKILL BRIDGE (alpha + beta):\nRepo rules, edited.\n"
        edit = json.loads(self.f.run(["edit", "alpha", "beta", "--instruction", "Edit it."]).stdout)
        self.assertEqual(edit["scope"], "repo")
        self.assertIn("Repo rules.", self.f.calls()[-1]["stdin"])
        shown = self.f.show("beta", "alpha")
        self.assertEqual(shown["scope"], "repo")
        self.assertSamePath(shown["bridge_path"], self.repo_pairs / "alpha+beta.md")
        st = self.status()
        self.assertEqual([x["scope"] for x in st["bridge_files"]], ["repo"])
        self.assertSamePath(st["bridge_files"][0]["path"], self.repo_pairs / "alpha+beta.md")
        self.assertEqual(st["bridges"], 1)

    def test_propose_reports_no_stored_scope_without_a_bridge(self):
        self.f.stub_env["STUB_OUT"] = json.dumps({"lead": "alpha", "reason": "r"})
        prop = json.loads(self.f.run(["propose", "alpha", "beta"]).stdout)
        self.assertEqual((prop["stored_lead"], prop["stored_scope"]), (None, None))

    def test_an_unreadable_repo_record_is_left_in_place_and_reported_and_the_global_bridge_applies(self):
        self.approve("Global rules.\n")
        self.repo_pairs.mkdir(parents=True)
        record = self.repo_pairs / "alpha+beta.json"
        record.write_text("<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> other\n")  # mid-merge
        self.assertIn("Global rules.", self.active("s1"))
        st = self.status()
        self.assertTrue(record.exists())
        self.assertEqual([os.path.basename(x) for x in st["unreadable"]], ["alpha+beta.json"])
        self.assertEqual(st["corrupt"], [])
        self.assertFalse((self.f.data / "corrupt").exists())
        self.assertEqual(sorted(x.name for x in (self.f.repo / ".claude" / "truce").iterdir()), ["pairs"])


class PromptDocsTest(unittest.TestCase):
    """The prompts truce.py embeds are copies of docs/truce/prompts/ (docs don't ship with the plugin)."""

    DOCS = CORE.parents[3] / "docs" / "truce" / "prompts"
    COPIES = {"DETECTOR_PROMPT": "detector.md", "LEAD_PROMPT": "lead-proposal.md", "BRIDGE_PROMPT": "bridge.md",
              "SHORTEN_PROMPT": "shorten.md", "EDIT_PROMPT": "edit.md"}

    def test_each_embedded_prompt_matches_its_docs_file(self):
        if not self.DOCS.is_dir():
            self.skipTest("docs/truce/prompts/ is not here (an installed plugin)")
        spec = importlib.util.spec_from_file_location("truce_core", CORE)
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        for const, doc in self.COPIES.items():
            with self.subTest(const):
                text = (self.DOCS / doc).read_text(encoding="utf-8")
                # The same extraction as bench/truce/skillclash/gen_bridges.py's prompt_template.
                prompt = re.search(r"## Prompt\n\n```text\n(.*?)\n```", text, re.S).group(1)
                self.assertEqual(getattr(core, const), prompt + "\n")


if __name__ == "__main__":
    unittest.main()
