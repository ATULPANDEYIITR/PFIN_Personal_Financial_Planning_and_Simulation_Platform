"""Unit and CLI tests for the PFIN simulation engine."""

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pfin.models import FinancialPlan
from pfin.simulator import _quantile, run_simulation


class FinancialPlanTests(unittest.TestCase):
    def test_defaults_validate(self):
        FinancialPlan().validate()

    def test_unknown_fields_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown plan field"):
            FinancialPlan.from_mapping({"monthly_income": 1, "secret_option": True})

    def test_nan_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "finite number"):
            FinancialPlan.from_mapping({"annual_return": math.nan})

    def test_boolean_is_not_accepted_as_money(self):
        with self.assertRaisesRegex(ValueError, "finite number"):
            FinancialPlan.from_mapping({"initial_balance": True})

    def test_bounds_are_enforced(self):
        for payload in (
            {"years": 0},
            {"years": 61},
            {"simulations": 99},
            {"annual_volatility": 1.1},
            {"annual_fee": 0.11},
            {"seed": -1},
            {"monthly_contribution": -1},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                FinancialPlan.from_mapping(payload)

    def test_non_object_plan_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            FinancialPlan.from_mapping([])


class SimulationTests(unittest.TestCase):
    def test_same_seed_produces_same_result(self):
        plan = FinancialPlan(simulations=250, years=5, seed=7)
        first = run_simulation(plan).to_dict()
        second = run_simulation(plan).to_dict()
        self.assertEqual(first, second)

    def test_zero_return_and_zero_volatility_matches_contributions(self):
        plan = FinancialPlan(
            initial_balance=1000,
            monthly_contribution=100,
            annual_return=0,
            annual_volatility=0,
            annual_fee=0,
            years=2,
            simulations=100,
        )
        result = run_simulation(plan)
        self.assertAlmostEqual(result.final_median, 3400.0)
        self.assertAlmostEqual(result.total_contributions, 2400.0)
        self.assertEqual(result.goal_probability, 0.0)

    def test_percentiles_are_ordered(self):
        result = run_simulation(FinancialPlan(simulations=300, years=3))
        for row in result.projections:
            self.assertLessEqual(row.percentile_10, row.median)
            self.assertLessEqual(row.median, row.percentile_90)

    def test_zero_income_has_no_savings_rate(self):
        result = run_simulation(FinancialPlan(monthly_income=0, monthly_expenses=0, simulations=100))
        self.assertIsNone(result.savings_rate)

    def test_inflation_adjustment_is_below_nominal_when_inflation_is_positive(self):
        result = run_simulation(FinancialPlan(simulations=100, years=5, annual_volatility=0))
        self.assertLess(result.inflation_adjusted_median, result.final_median)

    def test_quantile_interpolates(self):
        self.assertEqual(_quantile([0.0, 10.0, 20.0], 0.25), 5.0)

    def test_contributions_increase_the_projection(self):
        no_contribution = run_simulation(FinancialPlan(monthly_contribution=0, simulations=100, annual_volatility=0))
        with_contribution = run_simulation(FinancialPlan(monthly_contribution=1000, simulations=100, annual_volatility=0))
        self.assertGreater(with_contribution.final_median, no_contribution.final_median)


class CliTests(unittest.TestCase):
    def test_cli_writes_json_file(self):
        with tempfile.TemporaryDirectory() as directory:
            plan_path = Path(directory) / "plan.json"
            output_path = Path(directory) / "result.json"
            plan_path.write_text(json.dumps({"years": 1, "simulations": 100}), encoding="utf-8")
            process = subprocess.run(
                [sys.executable, "-m", "pfin", "--plan", str(plan_path), "--format", "json", "--output", str(output_path)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertIn("goal_probability", result)

    def test_cli_reports_missing_file_cleanly(self):
        process = subprocess.run(
            [sys.executable, "-m", "pfin", "--plan", "missing-plan.json"],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )
        self.assertEqual(process.returncode, 2)
        self.assertIn("Plan file not found", process.stderr)


if __name__ == "__main__":
    unittest.main()
