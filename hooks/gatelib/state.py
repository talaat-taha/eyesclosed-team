"""Paths, the process file, ideas, hashes and git facts. Standard library only."""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

NAME = "eyesclosed-team"  # the plugin name; the manifests carry the same word
ALWAYS_ON = ("reviewer", "qa")
TIER_ORDER = ["tiny", "small", "normal", "risky"]
PROTECTED_TOP = (".git", ".claude", ".claude-plugin", "process", "hooks")
STATE_FILES = ("reviews.md", "status.md", "log.jsonl")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
PLUGIN_ROOT = Path(__file__).resolve().parents[2]


class Refuse(Exception):
    """A rule says no. enforce_always: the rule is never off, so warn mode does not soften it."""

    def __init__(self, rule, msg, enforce_always=False):
        super().__init__(msg)
        self.rule = rule
        self.msg = msg
        self.enforce_always = enforce_always


class Fatal(Exception):
    """The gate itself cannot work (bad process file, bad input). Gated events fail closed."""


def opt(key, default=""):
    v = os.environ.get("CLAUDE_PLUGIN_OPTION_" + key.upper())
    return v if v not in (None, "") else default


def ideas_dirname():
    return opt("ideas_dir", "ideas").strip("/") or "ideas"


def acceptance_dirname():
    return opt("acceptance_dir", "acceptance").strip("/") or "acceptance"


def decisions_dirname():
    return "docs/decisions"


def cf(s):
    return str(s).casefold()


def role_name(r):
    return re.sub(r"\s*\(.*\)\s*$", "", str(r)).strip()


def role_of(data):
    """None for the main session. A role name for a plugin agent. 'other:<x>' for anyone else."""
    if not isinstance(data, dict):
        return None
    t = data.get("agent_type")
    if t is None or t == "":
        return None
    if not isinstance(t, str):
        return "other:?"  # a malformed value is never the main session
    if ":" in t:
        ns, r = t.split(":", 1)
        return r if ns == NAME else "other:" + t
    return t


# ---------- root ----------

def find_root(cwd):
    """The project root if the project has opted in (has a process file or an ideas index); else None."""
    try:
        p = Path(cwd or os.getcwd()).resolve()
    except OSError:
        return None
    # The project is the git top folder around cwd (or cwd itself when there is no git).
    # Never look above it: a notes folder higher up must not gate every project below it.
    d = p
    for cand in [p] + list(p.parents):
        if (cand / ".git").exists():
            d = cand
            break
    ide = d / ideas_dirname()
    if (d / "process" / "process.json").is_file() or (ide / "index.md").is_file():
        return d
    if (d / "process").is_dir() and ide.is_dir():
        return d
    try:  # an ideas folder that holds an idea counts too, as the hooks.json wrapper counts an ideas folder
        if ide.is_dir() and any((ide / n / "idea.md").is_file() for n in os.listdir(ide)):
            return d
    except OSError:
        pass
    return None


# ---------- process file ----------

def validate_process(d):
    probs = []
    if not isinstance(d, dict):
        return ["the process file is not a JSON object"]
    roles = d.get("roles")
    steps = d.get("steps")
    if not isinstance(roles, list) or not roles:
        probs.append("roles is missing or empty")
        roles = []
    if not isinstance(steps, list) or not steps:
        return probs + ["steps is missing or empty"]
    R = set(roles)
    ids = [s.get("id") if isinstance(s, dict) else None for s in steps]
    if None in ids or len(set(ids)) != len(ids):
        return probs + ["step ids are missing or repeated"]
    reasons = d.get("skip_reasons") or {}
    for s in steps:
        i = s["id"]
        owner = s.get("owner")
        acc = s.get("accepter")
        if owner not in R:
            probs.append(f"step {i}: owner {owner!r} is not a role")
        if not isinstance(acc, str) or acc not in R:
            probs.append(f"step {i}: exactly one accepter is required, and it must be a role")
        if acc == owner:
            probs.append(f"step {i}: the owner is also the accepter")
        for r in s.get("reviewer") or []:
            if role_name(r) not in R:
                probs.append(f"step {i}: reviewer {r!r} is not a role")
            if role_name(r) == owner:
                probs.append(f"step {i}: the owner is also a reviewer")
        for dep in s.get("depends_on") or []:
            if dep not in ids:
                probs.append(f"step {i}: depends on unknown step {dep}")
        if not isinstance(s.get("output"), str) or not s.get("output"):
            probs.append(f"step {i}: output is missing")
        for r in s.get("skip_reasons") or []:
            if r not in reasons:
                probs.append(f"step {i}: skip reason {r!r} is not defined")
        for pr in s.get("probes") or []:
            try:
                re.compile(pr["pattern"])
            except Exception:
                probs.append(f"step {i}: a probe pattern does not compile")
    for sid, per in ((d.get("tier_rules") or {}).get("accepter_by_tier") or {}).items():
        step = next((s for s in steps if s["id"] == sid), None)
        for tier, a in per.items():
            if a not in R:
                probs.append(f"accepter_by_tier {sid}/{tier}: {a!r} is not a role")
            if step and a == step.get("owner"):
                probs.append(f"accepter_by_tier {sid}/{tier}: the owner is the accepter")
    tiers = d.get("tiers")
    if not isinstance(tiers, dict) or any(t not in tiers for t in TIER_ORDER):
        probs.append("tiers must define tiny, small, normal and risky")
    else:
        for t, v in tiers.items():
            for sid in v.get("steps_on", []):
                if sid not in ids:
                    probs.append(f"tier {t}: unknown step {sid}")
    # cycles
    graph = {s["id"]: list(s.get("depends_on") or []) for s in steps}
    state = {}

    def visit(n):
        if state.get(n) == 1:
            return True
        if state.get(n) == 2:
            return False
        state[n] = 1
        for m in graph.get(n, []):
            if m in graph and visit(m):
                return True
        state[n] = 2
        return False

    if any(visit(n) for n in graph):
        probs.append("the steps depend on each other in a loop")
    return probs


_PROC_CACHE = {}


def load_process(root):
    f = Path(root) / "process" / "process.json"
    try:
        raw = f.read_text(encoding="utf-8")
        key = (str(f), hash(raw))
        if key in _PROC_CACHE:
            return _PROC_CACHE[key]
        d = json.loads(raw)
    except Exception as e:
        raise Fatal(f"process/process.json is missing or unreadable ({type(e).__name__}). "
                    f"Restore it (copy it from the plugin's process folder), then run /doctor.")
    probs = validate_process(d)
    if probs:
        raise Fatal("process/process.json is invalid: " + "; ".join(probs[:3]) +
                    (f" (and {len(probs) - 3} more)" if len(probs) > 3 else "") + ". Restore it, then run /doctor.")
    _PROC_CACHE[key] = d
    return d


def step_by_id(proc, sid):
    return next((s for s in proc["steps"] if s["id"] == sid), None)


def out_name(proc, sid, tier):
    s = step_by_id(proc, sid)
    ov = ((proc.get("tiers") or {}).get(tier) or {}).get("outputs") or {}
    name = ov.get(sid) or s["output"]
    return name.split(" + ")[0].strip()


# ---------- git ----------

def git(root, *args):
    try:
        r = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True, text=True, timeout=4)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.rstrip("\n") if r.returncode == 0 else None


def git_user(root):
    return git(root, "config", "user.name") or os.environ.get("USER") or "person"


def branch_of(root):
    return git(root, "rev-parse", "--abbrev-ref", "HEAD")


def tree_hash(root):
    """12 hex of the committed tree outside the ideas folder (review lines live there)."""
    out = git(root, "ls-tree", "-r", "HEAD")
    if out is None:
        return None
    pre = ideas_dirname() + "/"
    keep = [ln for ln in out.splitlines() if not ln.split("\t", 1)[-1].startswith(pre)]
    return hashlib.sha256("\n".join(keep).encode()).hexdigest()[:12]


def dirty_paths(root):
    out = git(root, "status", "--porcelain")
    if out is None:
        return None
    pre = ideas_dirname() + "/"
    paths = []
    for ln in out.splitlines():
        p = ln[3:]
        if " -> " in p:
            p = p.split(" -> ", 1)[1]
        p = p.strip('"')
        if not p.startswith(pre):
            paths.append(p)
    return paths


# ---------- ideas ----------

KV = re.compile(r"^([a-z_0-9]+):[ \t]*(.*)$")


def split_header(text):
    """(header dict, body text). The header is the key: value block before the first blank line."""
    lines = text.splitlines()
    hdr = {}
    n = 0
    for ln in lines:
        m = KV.match(ln)
        if not m:
            break
        hdr[m.group(1)] = m.group(2).strip()
        n += 1
    if n == 0:
        return {}, text
    return hdr, "\n".join(lines[n:])


def csv(v):
    return [x.strip() for x in str(v or "").split(",") if x.strip()]


class Idea:
    def __init__(self, root, iid, proc):
        self.root = Path(root)
        self.id = iid
        self.proc = proc
        self.dir = self.root / ideas_dirname() / iid
        try:
            self.text = (self.dir / "idea.md").read_text(encoding="utf-8")
        except OSError:
            self.text = ""
        self.header, self.body = split_header(self.text)

    @property
    def tier(self):
        t = self.header.get("tier", "")
        return t if t in TIER_ORDER else "risky"  # unknown or unreadable: the strictest

    @property
    def steps(self):
        return set(csv(self.header.get("steps")))

    @property
    def roles(self):
        return set(csv(self.header.get("roles_on")))

    def on(self, role):
        return role in self.roles or role in ALWAYS_ON

    def step_on(self, sid):
        return sid in self.steps

    def out_path(self, sid):
        return self.dir / out_name(self.proc, sid, self.tier)

    def reviews_path(self):
        return self.dir / "reviews.md"

    def flag(self, key):
        return self.header.get(key, "").lower() in ("yes", "true", "1")


def norm_text(t):
    return "\n".join(ln.rstrip() for ln in t.replace("\r\n", "\n").split("\n")).strip()


def section_hash(idea, sid):
    p = idea.out_path(sid)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return None
    if p.name == "idea.md":
        text = split_header(text)[1]
    return hashlib.sha256(norm_text(text).encode()).hexdigest()[:12]


def open_ideas(root):
    base = Path(root) / ideas_dirname()
    out = []
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return out
    for n in names:
        d = base / n
        if (d / "idea.md").is_file() and ID_RE.match(n):
            try:
                rv = (d / "reviews.md").read_text(encoding="utf-8")
            except OSError:
                rv = ""
            if not re.search(r"\bkind=STOP\b", rv):
                out.append(n)
    return out


def current_idea_id(root):
    b = branch_of(root)
    if b and b.startswith("idea/"):
        iid = b[5:]
        if (Path(root) / ideas_dirname() / iid / "idea.md").is_file():
            return iid
        return None
    ids = open_ideas(root)
    return ids[0] if len(ids) == 1 else None


def current_idea(root, proc):
    iid = current_idea_id(root)
    return Idea(root, iid, proc) if iid else None
