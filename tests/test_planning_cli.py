"""Tests for the advanced planning JSON CLI."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pfin.planning_cli import calculate_advanced_plan


SAMPLE = {
    "goal": {
        "target_amount": 500000,
        "initial_balance": 10000,
        "years": 5,
        "annual_return": 0.05,
    },
    "emergency_fund": {
        "monthly_essential_expenses": 20000,
        "current_reserve": 40000,
        "target_months": 6,
        "monthly_contribution": 10000,
    },
}


class AdvancedPlanTests(unittest.TestCase):
    def test_multiple_tools_can_be_run_together(self):
        result = calculate_advanced_plan(SAMPLE)
        self.assertIn("goal", result)
        self.assertIn("emergency_fund", result)
        self.assertNotIn("debt_payoff", result)

    def test_debt_tool_requires_a_debt_list_for_extra_payment(self):
        with self.assertRaisesRegex(ValueError, "require a debts list"):
            calculate_advanced_plan({"goal": SAMPLE["goal"], "extra_monthly_payment": 1000})

    def test_unknown_top_level_fields_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown advanced plan field"):
            calculate_advanced_plan({"goal": SAMPLE["goal"], "api_key": "not-used"})

    def test_at_least_one_tool_is_required(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            calculate_advanced_plan({})

    def test_retirement_drawdown_can_run_from_advanced_json(self):
        result = calculate_advanced_plan({
            "retirement": {
                "initial_portfolio": 100000,
                "monthly_withdrawal": 0,
                "years": 1,
                "annual_return": 0,
                "annual_volatility": 0,
                "annual_fee": 0,
                "annual_inflation": 0,
                "simulations": 100,
            }
        })
        self.assertEqual(result["retirement"]["survival_probability"], 1.0)

    def test_debt_options_are_rejected_without_debts_even_with_retirement(self):
        with self.assertRaisesRegex(ValueError, "require a debts list"):
            calculate_advanced_plan({"retirement": {}, "months_limit": 12})


class AdvancedCliTests(unittest.TestCase):
    def test_cli_writes_json_report(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "advanced.json"
            output_path = Path(directory) / "report.json"
            input_path.write_text(json.dumps(SAMPLE), encoding="utf-8")
            process = subprocess.run(
                [sys.executable, "-m", "pfin.planning_cli", "--input", str(input_path),
                 "--output", str(output_path)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            report = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertIn("goal", report)
            self.assertEqual(report["emergency_fund"]["target_amount"], 120000)

    def test_cli_reports_missing_file(self):
        process = subprocess.run(
            [sys.executable, "-m", "pfin.planning_cli", "--input", "missing-advanced.json"],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )
        self.assertEqual(process.returncode, 2)
        self.assertIn("input file not found", process.stderr)


if __name__ == "__main__":
    unittest.main()
