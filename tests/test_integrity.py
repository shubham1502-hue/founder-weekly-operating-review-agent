from dataclasses import replace
from pathlib import Path
import unittest
from founder_weekly_review.analysis import analyze
from founder_weekly_review.metrics import load_metrics, validate_weeks

ROOT = Path(__file__).resolve().parents[1]

class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.rows = load_metrics(ROOT / "examples/weekly_metrics.csv")

    def test_thresholds_change_risk(self):
        self.assertIn("cash", [r["area"] for r in analyze(self.rows)["risks"]])
        self.assertNotIn("cash", [r["area"] for r in analyze(self.rows, thresholds={"runway_months": 0})["risks"]])

    def test_invalid_thresholds(self):
        for config in ({"typo": 1}, {"churn_rate": 2}, {"nps": True}, {"support_growth": float("nan")}, []):
            with self.subTest(config=config), self.assertRaises(ValueError):
                analyze(self.rows, thresholds=config)

    def test_gap_duplicate_and_wrong_window(self):
        for rows in ([self.rows[0], self.rows[2]], [self.rows[0], self.rows[0]]):
            with self.assertRaisesRegex(ValueError, "consecutive"):
                analyze(rows)
        with self.assertRaisesRegex(ValueError, "expected reporting window"):
            validate_weeks(self.rows, "2026-W01", "2026-W07")

    def test_zero_denominators(self):
        rows = [replace(self.rows[-2], mrr=0, pipeline_value=0, support_tickets_open=0), self.rows[-1]]
        result = analyze(rows)
        for key in ("mrr_growth", "churn_rate", "pipeline_growth", "support_ticket_growth", "burn_multiple"):
            self.assertIsNone(result["deltas"][key])

    def test_roll_forward_flagged(self):
        result = analyze(self.rows)
        self.assertTrue(result["data_quality_notes"])
        self.assertIn("data quality", [r["area"] for r in result["risks"]])

    def test_invalid_numeric(self):
        with self.assertRaises(ValueError):
            analyze([replace(self.rows[-2], activation_rate=1.5), self.rows[-1]])
