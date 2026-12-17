import unittest

from services.risk_manager import (
    _extract_json,
    criticality,
    criticality_label,
    normalize_risk,
)
from services.plan import ensure_gantt, parse_gantt_tasks


class RiskManagerTests(unittest.TestCase):
    def test_criticality_scoring(self):
        self.assertEqual(criticality(2, 3), 6)
        self.assertEqual(criticality_label(6), "Critique")
        self.assertEqual(criticality_label(4), "Modéré")
        self.assertEqual(criticality_label(1), "Faible")

    def test_normalize_risk_calculates_score_and_defaults_status(self):
        risk = normalize_risk({
            "title": "Perte de données",
            "description": "Une sauvegarde peut échouer avant migration.",
            "category": "Technique",
            "probability": 2,
            "impact": 3,
        })
        self.assertEqual(risk["criticality"], 6)
        self.assertEqual(risk["status"], "open")
        self.assertEqual(risk["owner"], "À définir")

    def test_extract_json_accepts_fenced_json(self):
        result = _extract_json('```json\n{"risks": []}\n```')
        self.assertEqual(result, {"risks": []})

    def test_v_cycle_fallback_plan_uses_matching_test_phases(self):
        plan = ensure_gantt(
            {"markdown": "Plan de migration.", "sources": []},
            {
                "methodology": "Cycle en V",
                "starts_on": "2026-03-01",
                "duration_days": 30,
                "deliverables": ["migration"],
                "team": [{"name": "Amira", "role": "Architecte"}],
            },
        )
        tasks = parse_gantt_tasks(plan["markdown"])
        names = [task["task"] for task in tasks]
        self.assertEqual(len(tasks), 5)
        self.assertTrue(any("tests système" in name.lower() for name in names))
        self.assertTrue(any("recette utilisateur" in name.lower() for name in names))
        self.assertTrue(all(task["owner"] == "Amira (Architecte)" for task in tasks))


if __name__ == "__main__":
    unittest.main()
