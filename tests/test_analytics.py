import unittest
from datetime import date

from services.analytics import filter_projects, planned_end, summarize


class AnalyticsTests(unittest.TestCase):
    def test_planned_end_uses_stored_start_and_duration(self):
        self.assertEqual(
            planned_end({"starts_on": "2026-03-01", "duration_days": 10}),
            date(2026, 3, 10),
        )

    def test_filter_keeps_projects_overlapping_period(self):
        projects = [
            {"id": "a", "starts_on": "2026-03-01", "duration_days": 10},
            {"id": "b", "starts_on": "2026-04-01", "duration_days": 2},
            {"id": "c", "starts_on": None, "duration_days": 5},
        ]
        selected, missing = filter_projects(
            projects, period_start=date(2026, 3, 8), period_end=date(2026, 3, 12),
        )
        self.assertEqual([item["id"] for item in selected], ["a"])
        self.assertEqual(missing, 1)

    def test_summary_does_not_invent_progress_or_actual_spend(self):
        summary = summarize(
            [{"budget": 1200}, {"budget": None}],
            [
                {"probability": 3, "impact": 3, "status": "open"},
                {"criticality": 9, "status": "resolved"},
            ],
        )
        self.assertEqual(summary["project_count"], 2)
        self.assertEqual(summary["budget_planned"], 1200)
        self.assertEqual(summary["budget_recorded_count"], 1)
        self.assertEqual(summary["critical_open_risks"], 1)
        self.assertEqual(summary["risk_levels"]["Critique"], 2)


if __name__ == "__main__":
    unittest.main()
