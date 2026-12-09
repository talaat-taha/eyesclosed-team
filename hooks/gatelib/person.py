"""U1: the person's own typed commands. The only source of the person's words. Nothing a model writes counts."""
import re
from pathlib import Path

from . import lines as L
from .state import (NAME, TIER_ORDER, Idea, Refuse, csv, current_idea, dirty_paths, git_user, section_hash,
                    split_header, step_by_id, tree_hash)

CMD = re.compile(r"^\s*/(?:" + re.escape(NAME) + r":)?(accept|skip|spend|release|consent|tier|team|kill)\b(.*)$", re.S | re.I)

USAGE = {
    "accept": "/accept <step>  |  /accept decision <number>  |  /accept loop <step>",
    "skip": "/skip <step> <fix|experiment|evidence-elsewhere|requirement|trivial> <your own words>",
    "spend": "/spend yes <row> <amount>",
    "release": "/release yes",
    "consent": "/consent <who you will talk to, and what about>",
    "tier": "/tier raise <tiny|small|normal|risky>",
    "team": "/team add|remove <role> <why>",
    "kill": "/kill <why>",
}


def set_header(path, updates):
    text = Path(path).read_text(encoding="utf-8")
    lines = text.split("\n")
    n = 0
    while n < len(lines) and re.match(r"^[a-z_0-9]+:", lines[n]):
        n += 1
    hdr = lines[:n]
    for k, v in updates.items():
        for i, ln in enumerate(hdr):
            if ln.startswith(k + ":"):
                hdr[i] = f"{k}: {v}"
                break
        else:
            hdr.append(f"{k}: {v}")
    Path(path).write_text("\n".join(hdr + lines[n:]), encoding="utf-8")


def not_skippable(idea, s):
    for tok in s.get("not_skippable_if") or []:
        if tok.startswith("type:"):
            if idea.header.get("type") == tok[5:]:
                return tok
        elif tok == "trigger_fired":
            if idea.flag("trust_boundary") or idea.flag("spends_money"):
                return tok
        elif idea.flag({"spend": "spends_money"}.get(tok, tok)):
            return tok
    return None


def handle(root, proc, prompt):
    """Return the text to show the model, or None when the prompt is not a person-only command. Raises Refuse."""
    m = CMD.match(prompt or "")
    if not m:
        return None
    cmd = m.group(1).lower()
    rest = m.group(2).strip()
    toks = rest.split()
    usage = "Usage: " + USAGE[cmd]
    idea = current_idea(root, proc)
    if idea is None:
        raise Refuse("U1", "Blocked: there is no open idea here. Run /start first. " + usage, True)
    lines = L.load(idea)
    who = git_user(root)
    fn = globals()["_" + cmd]
    return fn(root, proc, idea, lines, toks, rest, who, usage)


def _accept(root, proc, idea, lines, toks, rest, who, usage):
    if not toks:
        raise Refuse("U1", "Blocked: accept what? " + usage, True)
    if toks[0] == "decision":
        if len(toks) < 2 or not re.fullmatch(r"[\w-]+", toks[1]):
            raise Refuse("U1", "Blocked: " + usage, True)
        return "Recorded by the gate: " + L.append(idea, "YES", "-", "person", "-", " ".join(toks[2:]) or f"{who} accepts decision {toks[1]}",
                                                   scope="decision", ref=toks[1], who=who)
    if toks[0] == "loop":
        if len(toks) < 2 or not step_by_id(proc, toks[1]):
            raise Refuse("U1", "Blocked: " + usage, True)
        sid = toks[1]
        st = L.step_state(lines, sid, section_hash(idea, sid))
        if st["fails"] == 0:
            raise Refuse("U1", f"Blocked: step {sid} has no failed round to extend.", True)
        return "Recorded by the gate: " + L.append(idea, "YES", sid, "person", "-", " ".join(toks[2:]) or f"{who} allows another round",
                                                   scope="loop", who=who)
    sid = toks[0]
    s = step_by_id(proc, sid)
    if not s:
        raise Refuse("U1", f"Blocked: there is no step {sid!r}. " + usage, True)
    acc = L.accepter_role(idea, sid)
    if acc != "person":
        raise Refuse("U1", f"Blocked: step {sid} is accepted by the {acc} role, not by typing. Run /next and the {acc} will review it.", True)
    sids = [sid]
    if idea.tier == "tiny" and sid == "1" and idea.step_on("7"):
        sids.append("7")  # at tiny the person accepts the goal and the spec together
    for x in sids:
        bl = L.accept_blockers(idea, lines, x, True)
        if bl:
            raise Refuse("U1", f"Blocked: step {x} cannot be accepted yet: " + "; ".join(bl[:4]) + ". Run /next.", True)
    why = " ".join(toks[1:]) or f"{who} accepts step {sid}"
    out = []
    for x in sids:
        out.append(L.append(idea, "ACCEPT", x, "person", section_hash(idea, x), why, who=who))
    return "Recorded by the gate:\n" + "\n".join(out)


def _skip(root, proc, idea, lines, toks, rest, who, usage):
    if len(toks) < 3:
        raise Refuse("U1", "Blocked: a skip needs the step, one allowed reason and your own words. " + usage, True)
    sid, reason, words = toks[0], toks[1], " ".join(toks[2:])
    s = step_by_id(proc, sid)
    if not s:
        raise Refuse("U1", f"Blocked: there is no step {sid!r}. " + usage, True)
    if not idea.step_on(sid):
        raise Refuse("U1", f"Blocked: step {sid} is already off for this idea.", True)
    never = (proc.get("tier_rules") or {}).get("can_never_be_skipped", {}).get("steps", [])
    if sid in never or not s.get("skippable"):
        raise Refuse("U1", f"Blocked: step {sid} can never be skipped.", True)
    if reason not in (s.get("skip_reasons") or []):
        raise Refuse("U1", f"Blocked: {reason!r} is not an allowed reason for step {sid}. Allowed: {', '.join(s.get('skip_reasons') or [])}.", True)
    ns = not_skippable(idea, s)
    if ns:
        raise Refuse("U1", f"Blocked: step {sid} cannot be skipped here ({ns}).", True)
    return "Recorded by the gate: " + L.append(idea, "SKIP", sid, "person", "-", words, reason=reason, who=who)


def _spend(root, proc, idea, lines, toks, rest, who, usage):
    if len(toks) < 3 or toks[0] != "yes":
        raise Refuse("U1", "Blocked: " + usage, True)
    return "Recorded by the gate: " + L.append(idea, "YES", "-", "person", "-", f"{who} says yes to spend {toks[2]} on {toks[1]}",
                                               scope="spend", ref=toks[1], amount=toks[2], who=who)


def _release(root, proc, idea, lines, toks, rest, who, usage):
    if toks != ["yes"]:
        raise Refuse("U1", "Blocked: " + usage, True)
    d = dirty_paths(root)
    th = tree_hash(root)
    if th is None:
        raise Refuse("U1", "Blocked: the gate cannot read the git tree. Is this a git repository with a commit?", True)
    if d:
        raise Refuse("U1", f"Blocked: the tree is not clean ({d[0]} has uncommitted changes). Commit first, then the compliance review, then /release yes.", True)
    if idea.on("compliance") and not any(x.get("kind") == "PASS" and x.get("by") == "compliance" and x.get("tree") == th for x in lines):
        raise Refuse("U1", "Blocked: there is no compliance PASS for this exact tree. Run /review 13 first.", True)
    return "Recorded by the gate: " + L.append(idea, "YES", "13", "person", "-", f"{who} says yes to release tree {th}",
                                               scope="release", tree=th, who=who)


def _consent(root, proc, idea, lines, toks, rest, who, usage):
    if len(rest) < 5:
        raise Refuse("U1", "Blocked: say who you will talk to and about what. " + usage, True)
    return "Recorded by the gate: " + L.append(idea, "CONSENT", "-", "person", "-", rest, who=who)


def _tier(root, proc, idea, lines, toks, rest, who, usage):
    if len(toks) != 2 or toks[0] != "raise" or toks[1] not in TIER_ORDER:
        raise Refuse("U1", "Blocked: " + usage, True)
    cur = max(TIER_ORDER.index(idea.tier), max([TIER_ORDER.index(d["to"]) for d in lines if d.get("kind") == "TIER-RAISE" and d.get("to") in TIER_ORDER] or [0]))
    new = TIER_ORDER.index(toks[1])
    if new <= cur:
        raise Refuse("U1", f"Blocked: the tier can only go up. It is {TIER_ORDER[cur]} now.", True)
    steps = set(idea.steps) | set((proc["tiers"][toks[1]]).get("steps_on", []))
    order = [s["id"] for s in proc["steps"]]
    roles = set(idea.roles) | set((proc.get("tier_roles") or {}).get(toks[1], []))
    set_header(idea.dir / "idea.md", {"tier": toks[1], "steps": ",".join(sorted(steps, key=order.index)),
                                      "roles_on": ",".join(sorted(roles))})
    return "Recorded by the gate: " + L.append(idea, "TIER-RAISE", "1", "person", "-", f"{who} raises the tier to {toks[1]}",
                                               to=toks[1], frm=TIER_ORDER[cur], who=who)


def _team(root, proc, idea, lines, toks, rest, who, usage):
    if len(toks) < 3 or toks[0] not in ("add", "remove"):
        raise Refuse("U1", "Blocked: a team change needs add or remove, a role and a reason. " + usage, True)
    act, role = toks[0], toks[1]
    allowed = set(proc["roles"]) - {"person", "orchestrator"}
    if role not in allowed:
        raise Refuse("U1", f"Blocked: {role!r} is not a role. Roles: {', '.join(sorted(allowed))}.", True)
    roles = set(idea.roles)
    if act == "remove":
        if role in ("reviewer", "qa"):
            raise Refuse("U1", f"Blocked: the {role} role is never off.", True)
        if role in ("security", "compliance") and idea.tier == "risky":
            raise Refuse("U1", f"Blocked: {role} stays on at the risky tier.", True)
        roles.discard(role)
    else:
        roles.add(role)
    set_header(idea.dir / "idea.md", {"roles_on": ",".join(sorted(roles))})
    return "Recorded by the gate: " + L.append(idea, "TEAM", "-", "person", "-", " ".join(toks[2:]), action=act, role=role, who=who)


def _kill(root, proc, idea, lines, toks, rest, who, usage):
    if not rest:
        raise Refuse("U1", "Blocked: say why. " + usage, True)
    return "Recorded by the gate: " + L.append(idea, "STOP", "-", "person", "-", rest, who=who)
