"""Test helpers: temp git projects, hook calls through the real gate.py, standard library only."""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # tests leave no __pycache__ in the plugin folder

HOOKS = Path(__file__).resolve().parents[1]
GATE = HOOKS / "gate.py"
PLUGIN = HOOKS.parent
NAME = "eyesclosed-team"

GIT_ENV = {"GIT_AUTHOR_NAME": "Test Person", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "Test Person", "GIT_COMMITTER_EMAIL": "t@example.com"}


def run(args, cwd, stdin="", env=None, timeout=60):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_PLUGIN_OPTION_", "EYESCLOSED_"))}
    e.update(GIT_ENV)
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    e.update(env or {})
    r = subprocess.run(args, cwd=str(cwd), input=stdin, capture_output=True, text=True, env=e, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def git(cwd, *args):
    return run(["git"] + list(args), cwd)


class Project:
    """A temp git repo with the plugin's process started in it."""

    def __init__(self, tier="normal", typ="new_feature", flags=(), init=True, idea_id="demo"):
        self.root = Path(os.path.realpath(tempfile.mkdtemp(prefix="ec-test-")))
        self.id = idea_id
        git(self.root, "init", "-q", ".")
        git(self.root, "config", "user.name", "Test Person")
        (self.root / "README.md").write_text("hello\n")
        (self.root / ".gitignore").write_text("")
        git(self.root, "add", "--", "README.md", ".gitignore")
        git(self.root, "commit", "-qm", "init")
        if init:
            c, o, e = self.gate("init", idea_id, "--title", "Demo", "--type", typ, "--tier", tier, *flags)
            assert c == 0, (o, e)

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)

    @property
    def idea(self):
        return self.root / "ideas" / self.id

    def gate(self, *args, env=None):
        return run([sys.executable, str(GATE)] + [str(a) for a in args], self.root, env=env)

    def hook(self, event, payload, env=None):
        payload = dict(payload)
        payload.setdefault("cwd", str(self.root))
        payload.setdefault("hook_event_name", event)
        return run([sys.executable, str(GATE), event], self.root, stdin=json.dumps(payload), env=env)

    def pre(self, tool, role=None, env=None, **ti):
        d = {"tool_name": tool, "tool_input": ti}
        if role:
            d["agent_type"] = f"{NAME}:{role}"
        return self.hook("pre-tool", d, env=env)

    def bash(self, command, role=None, env=None):
        return self.pre("Bash", role, env=env, command=command)

    def write(self, path, content="x\n", role=None, env=None):
        return self.pre("Write", role, env=env, file_path=str(path), content=content)

    def type(self, prompt, env=None):
        return self.hook("user-prompt", {"prompt": prompt}, env=env)

    def reviews(self):
        p = self.idea / "reviews.md"
        return p.read_text() if p.exists() else ""

    def kinds(self):
        return re.findall(r"kind=(\S+)", self.reviews())

    def log(self):
        p = self.idea / "log.jsonl"
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]

    def set_idea_body(self, extra=""):
        text = (self.idea / "idea.md").read_text()
        hdr = text.split("\n\n", 1)[0]
        body = ("\n\n## Goal\n\noutcome: 3 teams use it by 2026-12-31\nwhy_now: the pilot ends in January\n"
                "kill: fewer than 2 teams after 14 days\nmeasure_end: 2027-01-15\n" + extra + "\n")
        (self.idea / "idea.md").write_text(hdr + body)

    def put(self, name, text):
        p = self.idea / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def line(self, kind, step, by, why="looks fine"):
        """A role's review line, the way it happens: the hook allows the call and writes the ticket, then the call runs."""
        self.bash(f"python3 {GATE} line {kind} {step} --by {by} --why {shlex.quote(why)}", role=by)
        return self.gate("line", kind, step, "--by", by, "--why", why)

    def commit_all(self, msg="work"):
        git(self.root, "add", "--", ".")
        git(self.root, "commit", "-qm", msg)


class Base(unittest.TestCase):
    def setUp(self):
        self._projects = []

    def tearDown(self):
        for p in self._projects:
            p.cleanup()

    def project(self, *a, **k):
        p = Project(*a, **k)
        self._projects.append(p)
        return p

    def assertBlocked(self, res, text=None):
        code, out, err = res
        self.assertEqual(code, 2, f"expected exit 2, got {code}: {out} {err}")
        if text:
            self.assertIn(text.lower(), err.lower())

    def assertAllowed(self, res):
        code, out, err = res
        self.assertEqual(code, 0, f"expected exit 0, got {code}: {out} {err}")
        self.assertNotIn("Blocked", err)
