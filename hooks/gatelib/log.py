"""log.jsonl (every allow and refusal), REOPEN detection and the one-screen status."""
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from . import lines as L
from .state import (TIER_ORDER, Idea, ideas_dirname, section_hash, step_by_id)


def log_path(root, idea):
    base = Path(root) / ideas_dirname()
    return (idea.dir if idea else base) / "log.jsonl"


def log_event(root, idea, **kw):
    kw = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **kw}
    p = log_path(root, idea)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(kw, ensure_ascii=False)[:2000] + "\n")
    except OSError as e:
        sys.stderr.write(f"eyesclosed-team: WARNING: could not write the log ({type(e).__name__}). A refusal still holds; the record of it is lost.\n")


def read_log(root, idea):
    out = []
    try:
        for ln in log_path(root, idea).read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def detect_reopen(idea):
    """P1: a step that was accepted and whose output changed gets a REOPEN line. Returns the steps reopened."""
    lines = L.load(idea)
    done = []
    for sid in sorted(idea.steps):
        h = section_hash(idea, sid)
        if h is None:
            continue
        st = L.step_state(lines, sid, h)
        la = st["last_accept"]
        if la and not st["reopened"] and la.get("h") != h:
            L.append(idea, "REOPEN", sid, "gate", h, f"output changed after accept (was {la.get('h')})")
            done.append(sid)
            lines = L.load(idea)
    return done


def read_text(p):
    try:
        return Path(p).read_text(encoding="utf-8")
    except OSError:
        return ""


def days_since(date):
    try:
        t = time.mktime(time.strptime(date, "%Y-%m-%d"))
        return int((time.time() - t) // 86400)
    except (ValueError, TypeError):
        return None


def status_lines(root, idea):
    proc = idea.proc
    lines = L.load(idea)
    out = []
    day = days_since(idea.header.get("start"))
    box = idea.header.get("time_box_days")
    tb = ""
    if day is not None and box and box.isdigit():
        b = int(box)
        tb = f" | day {day} of {b}" + (" (time box passed, ask the person)" if day >= 2 * b else " (time box reached)" if day >= b else "")
    out.append(f"Idea {idea.id} | tier {idea.tier} | type {idea.header.get('type', '?')}{tb}")
    best = max([TIER_ORDER.index(idea.tier)] + [TIER_ORDER.index(d["to"]) for d in lines if d.get("kind") == "TIER-RAISE" and d.get("to") in TIER_ORDER])
    if best > TIER_ORDER.index(idea.tier):
        out.append(f"CHECK: the tier line says {idea.tier}, but the ledger shows it was raised to {TIER_ORDER[best]}. The tier was lowered by hand. "
                   f"The gate follows the line (it now applies {idea.tier} rules); put the tier back, or ask for /tier raise again.")
    waiting = []
    nxt = None
    out.append("step  state")
    for s in proc["steps"]:
        sid = s["id"]
        if not idea.step_on(sid):
            continue
        h = section_hash(idea, sid)
        st = L.step_state(lines, sid, h)
        fold = ((proc.get("tiers") or {}).get(idea.tier) or {}).get("fold") or {}
        if sid in fold:
            state = f"folded into {fold[sid]}"
        elif st["skipped"]:
            state = "skipped"
        elif st["accepted"]:
            state = "accepted"
        elif h is None:
            state = "not started"
        elif "<fill" in read_text(idea.out_path(sid)):
            state = "template, not filled in yet"
        elif st["reopened"]:
            state = "reopened, needs a new review"
        else:
            req = L.required_pass_roles(idea, sid)
            ok = [r for r in req if st["verdicts"].get(r, ("", ""))[0] == "PASS" and st["verdicts"][r][1] == h]
            fl = [r for r, v in st["verdicts"].items() if v[0] == "FAIL"]
            if fl:
                state = "FAIL from " + ", ".join(fl)
            elif req and len(ok) == len(req):
                state = "reviewed, waiting for accept"
            else:
                state = "written, in review"
        out.append(f"{sid:<5} {s['name']:<18} {state}")
        done = state in ("accepted", "skipped") or state.startswith("folded")
        if not done and nxt is None and not L.unmet_deps(idea, lines, sid):
            nxt = sid
            if L.accepter_role(idea, sid) == "person" and (state.startswith("reviewed") or (not s.get("reviewer") and h)):
                waiting.append(f"/accept {sid}")
    out.append("Waiting on the person: " + (", ".join(waiting) if waiting else "nothing"))
    out.append("Next: " + (f"step {nxt}. Run /next." if nxt else "nothing open. Run /next to check."))
    skips = Counter(d.get("reason", "?") for d in lines if d.get("kind") == "SKIP")
    if skips:
        out.append("Skips: " + ", ".join(f"{k} {v}" for k, v in sorted(skips.items())))
    spend = sum(1 for d in lines if d.get("kind") == "YES" and d.get("scope") == "spend")
    if spend:
        out.append(f"Spend yes lines: {spend}")
    ev = read_log(root, idea)
    ref = Counter(e.get("rule", "?") for e in ev if e.get("decision") == "refuse")
    wr = sum(1 for e in ev if e.get("decision") == "would-refuse")
    if ref or wr:
        out.append("Refusals by rule: " + ", ".join(f"{k} {v}" for k, v in sorted(ref.items())) + (f" | WOULD-REFUSE {wr}" if wr else ""))
    if lines and not L.chain_ok(lines):
        out.append("CHECK: the review file's chain hash does not match. Someone edited it by hand.")
    return out[:25]


def write_status(root, idea):
    text = "\n".join(status_lines(root, idea)) + "\n"
    p = idea.dir / "status.md"
    p.write_text(text, encoding="utf-8")
    return text
