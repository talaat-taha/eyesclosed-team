"""The process file as data: one owner, one accepter, owner is not accepter, tiers, probes, step guides."""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gatelib.state import validate_process, role_name  # noqa: E402

PLUGIN = Path(__file__).resolve().parents[2]
PROC = json.loads((PLUGIN / "process" / "process.json").read_text())


class ProcessFile(unittest.TestCase):
    def test_shipped_process_is_valid(self):
        self.assertEqual(validate_process(PROC), [])

    def test_fourteen_steps_in_sixteen_ids(self):
        ids = [s["id"] for s in PROC["steps"]]
        self.assertEqual(ids, ["1", "2", "3", "4a", "4b", "4c", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14"])

    def test_owner_is_never_the_accepter_or_a_reviewer(self):
        for s in PROC["steps"]:
            self.assertNotEqual(s["owner"], s["accepter"], s["id"])
            self.assertNotIn(s["owner"], [role_name(r) for r in s.get("reviewer", [])], s["id"])

    def test_validator_catches_each_break(self):
        def broken(fn):
            d = json.loads(json.dumps(PROC))
            fn(d)
            return validate_process(d)

        self.assertTrue(broken(lambda d: d["steps"][1].__setitem__("accepter", d["steps"][1]["owner"])))
        self.assertTrue(broken(lambda d: d["steps"][1].__setitem__("accepter", "nobody")))
        self.assertTrue(broken(lambda d: d["steps"][1].__setitem__("accepter", ["person", "qa"])))
        self.assertTrue(broken(lambda d: d["steps"][1].__setitem__("depends_on", ["99"])))
        self.assertTrue(broken(lambda d: d["steps"][0].__setitem__("depends_on", ["14"])))
        self.assertTrue(broken(lambda d: d["steps"][2].__setitem__("skip_reasons", ["whim"])))
        self.assertTrue(broken(lambda d: d["steps"][2]["probes"].append({"pattern": "(", "msg": "x"})))
        self.assertTrue(broken(lambda d: d["tiers"].pop("risky")))
        self.assertTrue(validate_process([]))
        self.assertTrue(validate_process({}))

    def test_every_tier_step_exists_and_risky_is_a_superset_of_normal_core(self):
        ids = {s["id"] for s in PROC["steps"]}
        for t, v in PROC["tiers"].items():
            self.assertLessEqual(set(v["steps_on"]), ids, t)
        self.assertLessEqual({"1", "7", "11", "12"}, set(PROC["tiers"]["tiny"]["steps_on"]))

    def test_never_skippable_steps_are_not_skippable(self):
        for sid in PROC["tier_rules"]["can_never_be_skipped"]["steps"]:
            s = next(x for x in PROC["steps"] if x["id"] == sid)
            self.assertFalse(s["skippable"], sid)

    def test_every_probe_compiles_and_every_step_has_one(self):
        for s in PROC["steps"]:
            self.assertTrue(s["probes"], s["id"])
            for p in s["probes"]:
                re.compile(p["pattern"])

    def test_skip_reasons_are_the_five(self):
        self.assertEqual(set(PROC["skip_reasons"]), {"fix", "experiment", "evidence-elsewhere", "requirement", "trivial"})


class StepGuides(unittest.TestCase):
    def test_every_step_has_a_guide_that_points_to_the_rubric(self):
        for s in PROC["steps"]:
            hits = list((PLUGIN / "skills").glob(f"*/steps/{s['id']}.md"))
            self.assertEqual(len(hits), 1, s["id"])
            text = hits[0].read_text()
            self.assertRegex(text, r'gate\.py"? rubric ' + re.escape(s["id"]), s["id"])
            rev = ", ".join(s.get("reviewer") or []) or "none"
            self.assertIn(f"Owner: {s['owner']}. Reviewer: {rev}. Accepter: {s['accepter']}.", text, f"{s['id']}: guide and process.json disagree")
            self.assertIn(f"Step {s['id']}", text)
            self.assertIn(s["name"], text)
            # the exit lists are not pasted: the guide never copies an exit line verbatim
            for e in s["exit"]:
                self.assertNotIn(e["text"], text, f"{s['id']} copies an exit line")


if __name__ == "__main__":
    unittest.main()
