"""The checklist for missing parts: in the process file, in the guides, and pointed to by the roles that need it."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2]
PROC = json.loads((PLUGIN / "process" / "process.json").read_text(encoding="utf-8"))
STEP = {s["id"]: s for s in PROC["steps"]}
REF = "skills/build/refs/missing-parts.md"


def probe_hits(sid, text):
    return [bool(re.search(p["pattern"], text, re.M)) for p in STEP[sid]["probes"]]


class MissingParts(unittest.TestCase):
    def test_step_9_asks_for_each_part(self):
        text = " ".join(e["text"] for e in STEP["9"]["exit"]).lower()
        for part in ("data", "interfaces", "running it", "load", "outside limits", "growth", "cost per user", "costly-to-change"):
            self.assertIn(part, text)

    def test_a_tech_design_with_only_a_heading_no_longer_passes_the_probes(self):
        self.assertFalse(all(probe_hits("9", "# Tech design\nLooks finished.\n")))
        self.assertTrue(all(probe_hits("9", "# Tech design\nparts: data in data.md; growth not needed, one user\n")))
        self.assertTrue(all(probe_hits("9", "# Tech design\n## 3. Parts\n\n| Part | Where |\n")))
        self.assertTrue(all(probe_hits("9", "# Tech design\n**Parts:** data: none\n")))
        self.assertTrue(all(probe_hits("9", "# Tech design\n**Parts**: data: none\n")))
        self.assertTrue(all(probe_hits("9", "# Tech design\n## Parts\n\n### Data\n\nOne table.\n")))
        for empty in ("## Parts\n", "## Parts\n\n### Data\n", "## Parts\n\n### Data\n\n## Rollback\noff\n", "## Parts not covered\n", "parts:\nRollback: off\n", "## Parts\n\n## Rollback\noff\n"):
            self.assertFalse(all(probe_hits("9", "# Tech design\n" + empty)), empty)

    def test_an_empty_outline_is_refused_quickly(self):
        # In a process of its own: a pattern that hangs cannot be stopped from inside.
        code = ("import json,re,sys; p=json.load(open(sys.argv[1], encoding='utf-8')); "
                "s=[x for x in p['steps'] if x['id']=='9'][0]; "
                "t='# Tech design\\n## Parts\\n'+'#### Empty\\n'*300+'## Rollback\\noff\\n'; "
                "print(all(re.search(q['pattern'], t, re.M) for q in s['probes']))")
        r = subprocess.run([sys.executable, "-c", code, str(PLUGIN / "process" / "process.json")],
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(r.stdout.strip(), "False", r.stderr)

    def test_a_design_with_nothing_to_look_at_no_longer_passes_the_probes(self):
        self.assertFalse(all(probe_hits("8", "# Design\nWords only.\n")))
        self.assertFalse(all(probe_hits("8", "# Design\npreview:\n")))
        self.assertFalse(all(probe_hits("8", "# Design\npreview:\n\nNext text\n")))
        self.assertTrue(all(probe_hits("8", "# Design\nlook: B\n**Preview:** preview/a.svg\n")))
        self.assertTrue(all(probe_hits("8", "# Design\nlook: B\n**Preview**: preview/a.svg\n")))
        self.assertTrue(all(probe_hits("8", "# Design\n**Look**: B\npreview: preview/index.html; sign-in is not drawn\n")))

    def test_cost_per_user_is_asked_early_and_credits_are_not_a_price(self):
        self.assertTrue(any("cost per user" in e["text"] for e in STEP["4a"]["exit"]))
        self.assertTrue(any("credits" in r for r in STEP["4a"]["reject_if"]))

    def test_the_roles_and_guides_point_to_the_list(self):
        self.assertTrue((PLUGIN / REF).is_file())
        for f in ("agents/reviewer.md", "agents/psychologist.md", "agents/tech-lead.md", "agents/qa.md", "skills/build/SKILL.md", "skills/build/steps/7.md", "skills/build/steps/9.md"):
            self.assertIn(REF, (PLUGIN / f).read_text(encoding="utf-8"), f)

    def test_step_9_is_on_for_a_new_product_with_code(self):
        whens = [w for t in PROC["tiers"].values() for w in [json.dumps(t)] if "is a new product with code" in w]
        self.assertTrue(whens)
        self.assertIn("is a new product with code", " ".join(STEP["9"]["entry"]))

    def test_the_summary_comes_before_the_command_on_both_ways_in(self):
        for f in ("skills/next/SKILL.md", "skills/review/SKILL.md"):
            self.assertIn("before-you-accept.md", (PLUGIN / f).read_text(encoding="utf-8"), f)

    def test_next_shows_what_an_accept_settles_and_checks_the_brief(self):
        text = (PLUGIN / "skills/next/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("refs/before-you-accept.md", text)
        self.assertIn("brief file is really there", text)
        self.assertIn("stand in the project's root folder", text)
        self.assertTrue((PLUGIN / "skills/next/refs/before-you-accept.md").is_file())


if __name__ == "__main__":
    unittest.main()
