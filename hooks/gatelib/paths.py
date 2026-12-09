"""W1: where a role may write. Resolves symlinks and '..' before it decides."""
import fnmatch
import os
import tempfile
from pathlib import Path

from .state import (PROTECTED_TOP, cf, STATE_FILES, Refuse, acceptance_dirname, ideas_dirname, opt, out_name)

DOC_EXT = (".md", ".txt", ".rst")
OPEN_ROLES_FOR_UNKNOWN = ()


def _temp_roots():
    roots = {"/tmp", "/private/tmp", "/var/tmp", "/private/var/tmp", "/private/var/folders", "/dev/null", "/dev/stderr", "/dev/stdout"}
    try:
        roots.add(tempfile.gettempdir())
    except Exception:
        pass
    return {os.path.realpath(r) for r in roots} | roots


def resolve(cwd, p):
    p = os.path.expanduser(str(p))
    if not os.path.isabs(p):
        p = os.path.join(cwd or os.getcwd(), p)
    return Path(os.path.realpath(p))


def is_temp(rp):
    s = str(rp)
    return any(s == r or s.startswith(r.rstrip("/") + "/") for r in _temp_roots())


def rel_parts(root, rp):
    try:
        return Path(rp).relative_to(Path(os.path.realpath(root))).parts
    except ValueError:
        return None


def step_candidates(proc, idea, name):
    """Steps whose output file in this idea has this name."""
    return [s["id"] for s in proc["steps"] if cf(out_name(proc, s["id"], idea.tier)) == cf(name)]


def writer_ok(proc, idea, sid, role):
    owner = next(s for s in proc["steps"] if s["id"] == sid)["owner"]
    if owner == "orchestrator":
        return role is None
    if role == owner:
        return True
    return role is None and not idea.on(owner)  # the owner role is off: the main session wears the hat


def classify(root, proc, idea, role, rp):
    """Apply W1. Returns ('temp'|'output'|'code'|'other', info). Raises Refuse."""
    if is_temp(rp) and rel_parts(root, rp) is None:
        return "temp", None
    parts = rel_parts(root, rp)
    if parts is None:
        raise Refuse("W1", f"Blocked: {rp} is outside this project. Writes stay inside the project folder.", True)
    if not parts:
        raise Refuse("W1", "Blocked: that path is the project folder itself.", True)
    top = parts[0]
    if cf(top) in {cf(x) for x in PROTECTED_TOP}:
        raise Refuse("W1", f"Blocked: {'/'.join(parts)} is a protected path (process, hooks, .claude, .git). Only the person changes it, by hand.", True)
    ideas = ideas_dirname()
    if cf(top) == cf(ideas):
        name = parts[-1]
        if cf(name) in {cf(x) for x in STATE_FILES} or cf(name).endswith(".lock") or ".tickets" in {cf(x) for x in parts}:
            raise Refuse("W1", f"Blocked: {name} is written only by the gate (the review ledger, the status, the log and the one-shot tickets). Reviews are added with `gate.py line`, status by `gate.py status --write`.", True)
        if len(parts) == 3 and idea is not None and cf(parts[1]) == idea.id:
            cands = step_candidates(proc, idea, name)
            if cands:
                if not any(writer_ok(proc, idea, c, role) for c in cands):
                    owners = ", ".join(sorted({next(s for s in proc['steps'] if s['id'] == c)['owner'] for c in cands}))
                    who = "the main session" if role is None else f"{role}"
                    raise Refuse("W1", f"Blocked: {name} belongs to {owners}; {who} may not write it. Hand the work to that role, or add a hat with /team.", True)
                return "output", cands
        return "other", None
    if cf(top) == cf(acceptance_dirname()):
        if role != "qa":
            raise Refuse("W1", "Blocked: the acceptance folder is written only by the qa role, so the builder never edits its own tests.", True)
        return "other", None
    if is_code(rp, parts):
        return "code", parts
    return "other", None


def is_code(rp, parts):
    top = parts[0]
    rel = "/".join(parts)
    for g in [x.strip() for x in opt("risky_paths", "").split(",") if x.strip()]:
        if fnmatch.fnmatch(rel, g):
            return True
    if cf(top) in (cf(ideas_dirname()), "docs", "process", cf(acceptance_dirname())):
        return False
    return not Path(rel).name.lower().endswith(DOC_EXT)
