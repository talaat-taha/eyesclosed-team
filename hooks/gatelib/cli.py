"""Subcommands a person or an agent runs through the shell: init, line, status, hash, rubric, check, selftest."""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from . import lines as L
from . import log as LG
from .state import (ALWAYS_ON, ID_RE, NAME, PLUGIN_ROOT, TIER_ORDER, Fatal, Idea, Refuse, current_idea,
                    find_root, git, ideas_dirname, load_process, opt, role_name, section_hash, step_by_id,
                    validate_process)

VERSION = "0.1.0-beta.2"


def _root_and_proc(need_idea=True):
    root = find_root(os.getcwd())
    if root is None:
        print("This folder has no process yet. Run /start to begin an idea here.", file=sys.stderr)
        return None, None, None
    proc = load_process(root)
    idea = current_idea(root, proc)
    if need_idea and idea is None:
        print("There is no open idea here (or more than one). Switch to the branch idea/<id>, or run /start.", file=sys.stderr)
        return root, proc, None
    return root, proc, idea


# ---------- init ----------

def cmd_init(argv):
    ap = argparse.ArgumentParser(prog="gate.py init")
    ap.add_argument("id")
    ap.add_argument("--title", default="")
    ap.add_argument("--type", required=True)
    ap.add_argument("--tier", required=True, choices=TIER_ORDER)
    ap.add_argument("--also", default="", help="extra steps, comma separated (4b,8,...)")
    ap.add_argument("--roles", default="", help="extra roles, comma separated")
    ap.add_argument("--talks-to-people", action="store_true")
    ap.add_argument("--trust-boundary", action="store_true")
    ap.add_argument("--leaves-folder", action="store_true")
    ap.add_argument("--spends-money", action="store_true")
    ap.add_argument("--no-branch", action="store_true")
    a = ap.parse_args(argv)
    if not ID_RE.match(a.id):
        print("The id must be lowercase letters, digits and dashes, up to 41 characters.", file=sys.stderr)
        return 1
    top = git(os.getcwd(), "rev-parse", "--show-toplevel")
    root = find_root(os.getcwd()) or Path(top or os.getcwd())
    pf = root / "process" / "process.json"
    if not pf.is_file():
        if (root / "ideas" / "index.md").is_file():
            print("process/process.json is missing but ideas exist. Restore it by hand: the gate will not recreate it.", file=sys.stderr)
            return 1
        pf.parent.mkdir(parents=True, exist_ok=True)
        pf.write_text((PLUGIN_ROOT / "process" / "process.json").read_text(encoding="utf-8"), encoding="utf-8")
    proc = load_process(root)
    types = {k: v for k, v in proc["types"].items() if k != "always_on_by_trigger"}
    if a.type not in types:
        print("Unknown type. Choose one of: " + ", ".join(types), file=sys.stderr)
        return 1
    idir = root / ideas_dirname() / a.id
    if idir.exists():
        print(f"{idir} already exists.", file=sys.stderr)
        return 1
    order = [s["id"] for s in proc["steps"]]
    T = proc["tiers"][a.tier]
    steps = set(T["steps_on"]) | {x.strip() for x in a.also.split(",") if x.strip()}
    if a.leaves_folder:
        steps.add("13")
    bad = [s for s in steps if s not in order]
    if bad:
        print("Unknown step(s): " + ", ".join(bad), file=sys.stderr)
        return 1
    roles = set()
    for r in types[a.type].get("roles_on", []):
        base = role_name(r)
        if "(" in r and not ("4b" in steps and base == "psychologist"):
            continue
        roles.add(base)
    if a.tier in ("tiny", "small"):
        roles &= {"engineer", "qa", "reviewer"}  # tiny and small use three roles; /team adds more
    roles |= set(ALWAYS_ON)
    roles |= {x.strip() for x in a.roles.split(",") if x.strip()}
    roles |= set((proc.get("tier_roles") or {}).get(a.tier, []))
    if a.trust_boundary:
        roles |= {"security", "tech-lead"}
    if a.leaves_folder:
        roles.add("compliance")
    idir.mkdir(parents=True)
    tpl = (PLUGIN_ROOT / "templates" / "idea.md").read_text(encoding="utf-8")
    fills = {
        "id": a.id, "title": a.title or a.id, "type": a.type, "tier": a.tier,
        "steps": ",".join(sorted(steps, key=order.index)), "roles": ",".join(sorted(roles)),
        "date": time.strftime("%Y-%m-%d"), "days": T.get("time_box_days", 14),
        "talks": "yes" if a.talks_to_people else "no", "trust": "yes" if a.trust_boundary else "no",
        "leaves": "yes" if a.leaves_folder else "no", "spends": "yes" if a.spends_money else "no", "version": VERSION,
    }
    for k, v in fills.items():
        tpl = tpl.replace("{" + k + "}", str(v))
    (idir / "idea.md").write_text(tpl, encoding="utf-8")
    (idir / "reviews.md").write_text(L.HEADER, encoding="utf-8")
    idx = root / ideas_dirname() / "index.md"
    if not idx.is_file():
        idx.write_text("# Ideas\n\n| id | goal | tier | type | state | link |\n|---|---|---|---|---|---|\n", encoding="utf-8")
    with open(idx, "a", encoding="utf-8") as f:
        f.write(f"| {a.id} | {a.title or a.id} | {a.tier} | {a.type} | open | {ideas_dirname()}/{a.id}/idea.md |\n")
    msg = f"Created {ideas_dirname()}/{a.id}/idea.md (tier {a.tier}, type {a.type}). Steps on: {fills['steps']}."
    if not a.no_branch and top:
        r = subprocess.run(["git", "-C", str(root), "checkout", "-b", f"idea/{a.id}"], capture_output=True, text=True)
        msg += f" Branch idea/{a.id} created." if r.returncode == 0 else " No branch made (" + (r.stderr.strip().splitlines() or ["git said no"])[-1] + ")."
    print(msg)
    idea = Idea(root, a.id, proc)
    LG.write_status(root, idea)
    return 0


# ---------- line ----------

def cmd_line(argv):
    try:
        a = L.parse_line_argv(argv)
    except Refuse as r:
        print("Refused (" + r.rule + "): " + r.msg, file=sys.stderr)
        return 1
    if not a.by:
        print("Refused (W4): --by <role> is needed.", file=sys.stderr)
        return 1
    root = find_root(os.getcwd())
    if root is None:
        print("No process here. Run /start first.", file=sys.stderr)
        return 1
    proc = load_process(root)
    if a.idea and not ID_RE.match(a.idea):
        print("Refused (W4): --idea must be an idea id.", file=sys.stderr)
        return 1
    idea = Idea(root, a.idea, proc) if a.idea else current_idea(root, proc)
    if idea is None or not (idea.dir / "idea.md").is_file():
        print("There is no open idea here. Switch to the branch idea/<id>, or pass --idea <id>.", file=sys.stderr)
        return 1
    try:
        L.take_ticket(idea, a.kind, a.step, a.by, a.why)
        line = L.cmd_line(idea, a.kind.upper(), a.step, a.by, a.why)
    except Refuse as r:
        LG.log_event(root, idea, event="line", rule=r.rule, decision="refuse", role=a.by, step=a.step, why=r.msg[:200])
        print("Refused (" + r.rule + "): " + r.msg, file=sys.stderr)
        return 1
    LG.log_event(root, idea, event="line", decision="allow", role=a.by, step=a.step, kind=a.kind.upper())
    LG.write_status(root, idea)
    print("Written: " + line)
    return 0


# ---------- the small ones ----------

def cmd_status(argv):
    root, proc, idea = _root_and_proc()
    if idea is None:
        return 1
    if "--write" in argv:
        print(LG.write_status(root, idea), end="")
    else:
        print("\n".join(LG.status_lines(root, idea)))
    return 0


def cmd_hash(argv):
    root, proc, idea = _root_and_proc()
    if idea is None or not argv:
        return 1
    h = section_hash(idea, argv[0])
    print(h or "none")
    return 0 if h else 1


def cmd_rubric(argv):
    root = find_root(os.getcwd())
    proc = load_process(root) if root else json.loads((PLUGIN_ROOT / "process" / "process.json").read_text())
    if not argv:
        print("Usage: gate.py rubric <step>", file=sys.stderr)
        return 1
    s = step_by_id(proc, argv[0])
    if not s:
        print(f"No step {argv[0]!r}.", file=sys.stderr)
        return 1
    print(f"Step {s['id']} {s['name']} | owner {s['owner']} | reviewer {', '.join(s.get('reviewer') or []) or 'none'} | accepter {s['accepter']}")
    print("Entry: " + "; ".join(s.get("entry") or []))
    print("Exit list (every line must hold):")
    for e in s.get("exit") or []:
        print(f"  [{e['check']}] {e['text']}")
    print("Reject if: " + "; ".join(s.get("reject_if") or []))
    print(f"Output file: {s['output']}")
    return 0


def cmd_check(argv):
    root, proc, idea = _root_and_proc()
    if idea is None:
        return 1
    command = " ".join(argv[argv.index("--") + 1:]) if "--" in argv else opt("check_command", "")
    if not command:
        print("No check command. Set check_command in the plugin settings, or run: gate.py check -- <command>", file=sys.stderr)
        return 1
    r = subprocess.run(command, shell=True, cwd=str(root), capture_output=True, text=True, timeout=900)
    commit = git(root, "rev-parse", "HEAD") or "none"
    d = idea.dir / "checks"
    d.mkdir(exist_ok=True)
    f = d / (time.strftime("%Y%m%d-%H%M%S") + ".md")
    tail = "\n".join((r.stdout + r.stderr).splitlines()[-40:])
    f.write_text(f"command: {command}\ncommit: {commit}\nexit: {r.returncode}\n\n{tail}\n", encoding="utf-8")
    print(f"check exit {r.returncode} on commit {commit[:10]}; record {f.relative_to(root)}")
    return 0 if r.returncode == 0 else 1


def selftest(root=None):
    """List of (ok, message). Used by S1 and /doctor."""
    res = []
    res.append((sys.version_info >= (3, 8), f"python {sys.version.split()[0]} (needs 3.8 or newer)"))
    res.append((git(os.getcwd(), "--version") is not None, "git is available"))
    try:
        d = json.loads((PLUGIN_ROOT / "process" / "process.json").read_text())
        p = validate_process(d)
        res.append((not p, "the plugin's process file is valid" + ("" if not p else ": " + "; ".join(p[:2]))))
    except Exception as e:
        res.append((False, f"the plugin's process file cannot be read ({type(e).__name__})"))
    try:
        h = json.loads((PLUGIN_ROOT / "hooks" / "hooks.json").read_text())
        cmds = [x["command"] for ev in h["hooks"].values() for m in ev for x in m["hooks"]]
        res.append((bool(cmds) and all("gate.py" in c for c in cmds), f"hooks.json parses and runs gate.py ({len(cmds)} hooks)"))
    except Exception as e:
        res.append((False, f"hooks.json cannot be read ({type(e).__name__})"))
    if root:
        try:
            load_process(root)
            res.append((True, "this project's process/process.json is valid"))
        except Fatal as e:
            res.append((False, str(e)))
    return res


def cmd_selftest(argv):
    root = find_root(os.getcwd())
    bad = 0
    for ok, msg in selftest(root):
        print(("ok    " if ok else "FAIL  ") + msg)
        bad += 0 if ok else 1
    return 1 if bad else 0


COMMANDS = {"init": cmd_init, "line": cmd_line, "status": cmd_status, "hash": cmd_hash, "rubric": cmd_rubric,
            "check": cmd_check, "selftest": cmd_selftest}
