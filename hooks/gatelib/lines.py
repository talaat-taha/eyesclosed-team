"""reviews.md: the one append-only ledger. Written only by the gate (typed lines by U1, review lines by `gate.py line`)."""
import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path

from .state import (ALWAYS_ON, ID_RE, TIER_ORDER, Refuse, role_name, section_hash, step_by_id)

HEADER = "# Reviews\n\nAppend-only. Written only by the gate. Do not edit by hand: the chain hash will show it.\n\n"
KINDS = ("PASS", "FAIL", "ACCEPT", "SKIP", "YES", "CONSENT", "TIER-RAISE", "TEAM", "STOP", "REOPEN")


def clean(v):
    return re.sub(r"\s+", "_", str(v).strip()) or "-"


def parse(text):
    out = []
    for ln in text.splitlines():
        if not ln.startswith("seq="):
            continue
        head, _, why = ln.partition(" :: ")
        d = {}
        for tok in head.split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                d[k] = v
        d["why"] = why
        d["raw"] = ln
        out.append(d)
    return out


def load(idea):
    try:
        return parse(idea.reviews_path().read_text(encoding="utf-8"))
    except OSError:
        return []


def chain_ok(lines):
    prev = "00000000"
    for d in lines:
        head = d["raw"].partition(" :: ")[0]
        body = re.sub(r" chain=\w+$", "", head)
        want = hashlib.sha256((prev + body + d["why"]).encode()).hexdigest()[:8]
        if d.get("chain") != want:
            return False
        prev = want
    return True


class _Lock:
    def __init__(self, path):
        self.lock = str(path) + ".lock"
        self.fd = None

    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                self.fd = os.open(self.lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                if time.time() - t0 > 4:
                    try:  # a stale lock from a crash: remove it once
                        if time.time() - os.path.getmtime(self.lock) > 10:
                            os.unlink(self.lock)
                            continue
                    except OSError:
                        pass
                    raise Refuse("W4", "the review file is locked by another writer. Try again in a moment.", True)
                time.sleep(0.05)

    def __exit__(self, *a):
        try:
            os.close(self.fd)
            os.unlink(self.lock)
        except OSError:
            pass


def append(idea, kind, step, by, h, why, **extras):
    assert kind in KINDS
    path = idea.reviews_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _Lock(path):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            text = HEADER
        lines = parse(text)
        seq = (int(lines[-1]["seq"]) + 1) if lines else 1
        prev = lines[-1].get("chain", "00000000") if lines else "00000000"
        why = re.sub(r"\s+", " ", why or "").strip()
        body = f"seq={seq} date={time.strftime('%Y-%m-%d')} kind={kind} step={clean(step)} by={clean(by)} h={h or '-'}"
        for k, v in extras.items():
            body += f" {k}={clean(v)}"
        chain = hashlib.sha256((prev + body + why).encode()).hexdigest()[:8]
        line = f"{body} chain={chain} :: {why}\n"
        if text and not text.endswith("\n"):
            text += "\n"
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text + line, encoding="utf-8")
        os.replace(str(tmp), str(path))  # a crash leaves the old ledger, never half of one
    return line.strip()


# ---------- derived state ----------

def step_state(lines, sid, cur_hash):
    """accepted (bool), skipped (bool), verdicts {role: (kind, h)}, fails (rounds since the last loop yes or accept)."""
    last_accept = None
    reopened_after = False
    verdicts = {}
    fails = 0
    skipped = False
    for d in lines:
        if d.get("step") != sid:
            continue
        k = d.get("kind")
        if k == "ACCEPT":
            last_accept = d
            reopened_after = False
            fails = 0
        elif k == "REOPEN":
            reopened_after = True
        elif k == "SKIP":
            skipped = True
        elif k in ("PASS", "FAIL"):
            verdicts[d.get("by")] = (k, d.get("h"))
            if k == "FAIL":
                fails += 1
        elif k == "YES" and d.get("scope") == "loop":
            fails = 0
    accepted = bool(last_accept and not reopened_after and cur_hash and last_accept.get("h") == cur_hash)
    return {"accepted": accepted, "skipped": skipped, "verdicts": verdicts, "fails": fails,
            "reopened": reopened_after, "last_accept": last_accept}


def accepter_role(idea, sid):
    proc = idea.proc
    s = step_by_id(proc, sid)
    per = ((proc.get("tier_rules") or {}).get("accepter_by_tier") or {}).get(sid) or {}
    a = per.get(idea.tier) or s.get("accepter")
    if a == "person":
        return "person"
    if not idea.on(a):
        return "reviewer"
    return a


def required_pass_roles(idea, sid):
    s = step_by_id(idea.proc, sid)
    listed = [role_name(r) for r in s.get("reviewer") or []]
    req = [r for r in listed if idea.on(r)]
    if idea.flag("trust_boundary") and sid in ("4c", "9") and "security" not in req and idea.on("security"):
        req.append("security")
    if not req and s.get("reviewer"):
        req = ["reviewer"]
    return req


def met(idea, lines, sid):
    """Is this step done for the purpose of the steps that depend on it?"""
    if not idea.step_on(sid):
        return True
    fold = ((idea.proc.get("tiers") or {}).get(idea.tier) or {}).get("fold") or {}
    if sid in fold:
        return True
    st = step_state(lines, sid, section_hash(idea, sid))
    return st["accepted"] or st["skipped"]


def unmet_deps(idea, lines, sid):
    s = step_by_id(idea.proc, sid)
    return [d for d in s.get("depends_on") or [] if not met(idea, lines, d)]


def probe_failures(idea, sid):
    """Messages for each form probe that fails on the step's output. Empty list means all pass."""
    proc = idea.proc
    s = step_by_id(proc, sid)
    p = idea.out_path(sid)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return [f"{p.name} does not exist yet"]
    probes = list(s.get("probes") or [])
    probes += (((proc.get("tier_probes") or {}).get(sid) or {}).get(idea.tier)) or []
    # at tiny and small, an output that lives in idea.md carries only its own probes, not step 1's
    msgs = []
    for pr in probes:
        if not re.search(pr["pattern"], text, re.I | re.M):
            msgs.append("missing: " + pr["msg"])
    for pr in proc.get("probes_global") or []:
        if re.search(pr["pattern"], text, re.I | re.M):
            msgs.append(pr["msg"])
    return msgs


def spend_unapproved(idea, lines, sid):
    try:
        text = idea.out_path(sid).read_text(encoding="utf-8")
    except OSError:
        return False
    named = re.search(r"^\s*[-*]?\s*spend:\s*(?!none\b|no\b|0\b|-|$)\S", text, re.I | re.M)
    if not named:
        return False
    return not any(d.get("kind") == "YES" and d.get("scope") == "spend" for d in lines)


def accept_blockers(idea, lines, sid, person_accept):
    """Why a step cannot be accepted yet. [] means it can."""
    out = []
    if not idea.step_on(sid):
        return [f"step {sid} is off for this idea"]
    um = unmet_deps(idea, lines, sid)
    if um:
        out.append("step(s) " + ", ".join(um) + " must be accepted or skipped first")
    h = section_hash(idea, sid)
    if h is None:
        return out + [f"{idea.out_path(sid).name} does not exist yet"]
    out += probe_failures(idea, sid)
    st = step_state(lines, sid, h)
    for role, (k, hh) in st["verdicts"].items():
        if k == "FAIL":
            out.append(f"an open FAIL from {role} (the owner revises, then {role} writes a new PASS)")
    for role in required_pass_roles(idea, sid):
        v = st["verdicts"].get(role)
        if not v or v[0] != "PASS" or v[1] != h:
            out.append(f"no current PASS from {role}")
    if spend_unapproved(idea, lines, sid):
        out.append("the output names a spend and there is no YES spend line")
    return out


# ---------- gate.py line: one parser, and one-shot tickets ----------
# The PreToolUse hook parses a role's `gate.py line` call with parse_line_argv, checks the caller, and writes a
# one-shot ticket (kind, step, by, why) under the idea folder. cmd_line writes a line only when it can consume a
# matching ticket. So a line is written only for a call the hook saw and allowed, whatever way the shell was
# asked to run it (a renamed script, a variable, an import of the gate's code).

TICKET_DIR = ".tickets"
TICKET_TTL = 600  # seconds between the hook allowing the call and the call running


class _LineParser(argparse.ArgumentParser):
    def error(self, message):
        raise Refuse("W4", "gate.py line: " + message + '. Usage: line PASS|FAIL|ACCEPT <step> --by <role> --why "one line" [--idea <id>].', True)


class LineArgs:
    def __init__(self, kind, step, by, why, idea):
        self.kind, self.step, self.by, self.why, self.idea = kind, step, by, why, idea


def parse_line_argv(argv):
    """Strict: no abbreviated options, no repeated option (the last one must not win quietly)."""
    ap = _LineParser(prog="gate.py line", allow_abbrev=False, add_help=False)
    ap.add_argument("kind")
    ap.add_argument("step")
    for f in ("--by", "--why", "--idea"):
        ap.add_argument(f, action="append", default=[])
    a = ap.parse_args(list(argv))
    for f in ("by", "why", "idea"):
        if len(getattr(a, f)) > 1:
            raise Refuse("W4", f"--{f} is given more than once. Give each option once.", True)
    one = lambda f: (getattr(a, f) or [""])[0]
    return LineArgs(a.kind, a.step, one("by"), one("why"), one("idea"))


def ticket_key(kind, step, by, why):
    return hashlib.sha256("\x1f".join([str(kind).upper(), str(step), str(by), str(why)]).encode()).hexdigest()[:24]


def ticket_dir(idea):
    return Path(idea.dir) / TICKET_DIR


def issue_ticket(idea, kind, step, by, why, role):
    """Called by the hook only, after it allowed the call."""
    d = ticket_dir(idea)
    d.mkdir(parents=True, exist_ok=True)
    now = time.time()
    for f in d.iterdir():  # expired tickets are swept
        try:
            if now - f.stat().st_mtime > TICKET_TTL:
                f.unlink()
        except OSError:
            pass
    rec = {"kind": str(kind).upper(), "step": str(step), "by": by, "why": why, "role": role, "time": now}
    (d / (ticket_key(kind, step, by, why) + ".json")).write_text(json.dumps(rec), encoding="utf-8")


def take_ticket(idea, kind, step, by, why):
    """Consume the matching ticket or raise Refuse."""
    f = ticket_dir(idea) / (ticket_key(kind, step, by, why) + ".json")
    miss = Refuse("W4", "no review line is written without the hook's ticket. A reviewer role writes its own line by running `gate.py line` "
                  "directly through the shell tool, as one plain command with the text written out. The main session never does.", True)
    try:
        rec = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise miss
    try:
        f.unlink()  # one shot: a second identical call needs a second ticket
    except OSError:
        raise miss
    ok = (isinstance(rec, dict) and rec.get("role") == by and rec.get("by") == by and rec.get("kind") == str(kind).upper()
          and rec.get("step") == str(step) and rec.get("why") == why)
    if not ok:
        raise miss
    try:
        fresh = time.time() - float(rec.get("time", 0)) <= TICKET_TTL
    except (TypeError, ValueError):
        fresh = False
    if not fresh:
        raise Refuse("W4", "the hook's ticket for this line has expired. Run the `gate.py line` command again.", True)


# ---------- gate.py line ----------

def cmd_line(idea, kind, sid, by, why):
    """Append a PASS, FAIL or ACCEPT line after every check. Raises Refuse. Returns the written line."""
    proc = idea.proc
    if kind not in ("PASS", "FAIL", "ACCEPT"):
        raise Refuse("W4", "gate.py line writes PASS, FAIL or ACCEPT only. Typed lines come from the person's own commands.", True)
    s = step_by_id(proc, sid)
    if not s:
        raise Refuse("W4", f"there is no step {sid!r}.", True)
    if not why or not why.strip():
        raise Refuse("W4", "a reason is needed: --why \"one line\".", True)
    roles = set(proc["roles"]) - {"person", "orchestrator"}
    if by not in roles:
        raise Refuse("W4", f"--by must be one of: {', '.join(sorted(roles))}.", True)
    if not idea.step_on(sid):
        raise Refuse("W4", f"step {sid} is off for this idea.", True)
    if by == s["owner"]:
        raise Refuse("G-self", f"{by} owns step {sid} and cannot judge it. A different role writes the line.", True)
    lines = load(idea)
    h = section_hash(idea, sid)
    if h is None:
        raise Refuse("W4", f"{idea.out_path(sid).name} does not exist yet, so there is nothing to judge.", True)
    st = step_state(lines, sid, h)
    if kind in ("PASS", "FAIL"):
        allowed = set(required_pass_roles(idea, sid)) | {role_name(r) for r in s.get("reviewer") or [] if idea.on(role_name(r))}
        if idea.flag("trust_boundary") and sid in ("4c", "9"):
            allowed.add("security")
        if by not in allowed:
            raise Refuse("W4", f"{by} is not a reviewer of step {sid}. Allowed: {', '.join(sorted(allowed)) or 'none'}.", True)
        if kind == "PASS":
            if st["verdicts"].get(by) == ("FAIL", h):
                raise Refuse("W4", f"{by} failed this exact text. A PASS comes after the owner changes the output, not before.", True)
            fails = probe_failures(idea, sid)
            if fails:
                raise Refuse("W4", "a PASS is refused while the form is incomplete: " + "; ".join(fails[:3]) + ".", True)
        if kind == "FAIL" and st["fails"] >= (s.get("loop_cap") or proc.get("default_loop_cap_review_rounds") or 2):
            raise Refuse("W4", f"step {sid} has failed {st['fails']} times. The person decides: type /accept loop {sid} to allow one more round, or /skip or /kill.", True)
        extra = {"round": st["fails"] + 1} if kind == "FAIL" else {}
        if sid in ("12", "13"):
            from .state import tree_hash
            th = tree_hash(idea.root)
            if th:
                extra["tree"] = th
        return append(idea, kind, sid, by, h, why, **extra)
    # ACCEPT
    acc = accepter_role(idea, sid)
    if acc == "person":
        raise Refuse("G-accept", f"step {sid} is accepted by the person, by typing /accept {sid}. A role cannot do it.", True)
    if by != acc:
        raise Refuse("G-accept", f"the accepter of step {sid} is {acc}, not {by}.", True)
    blockers = accept_blockers(idea, lines, sid, False)
    if blockers:
        raise Refuse("G-accept", f"step {sid} cannot be accepted yet: " + "; ".join(blockers[:4]) + ".", True)
    if idea.tier == "risky" and sid in ("4c", "9"):
        v = st["verdicts"].get("security")
        if not v or v[0] != "PASS" or v[1] != h:
            raise Refuse("G-accept", f"at the risky tier step {sid} needs a current PASS from security first.", True)
    return append(idea, "ACCEPT", sid, by, h, why)
