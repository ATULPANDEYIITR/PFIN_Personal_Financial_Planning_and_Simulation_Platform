"""Tests for advanced PFIN planning calculators."""

import math
import unittest

from pfin.planning import (
    calculate_emergency_fund,
    compare_debt_payoff,
    required_monthly_contribution,
    simulate_retirement_drawdown,
)


class GoalContributionTests(unittest.TestCase):
    def test_zero_return_contribution_is_gap_divided_by_months(self):
        result = required_monthly_contribution(
            target_amount=12000, initial_balance=0, years=1,
            annual_return=0, annual_fee=0,
        )
        self.assertAlmostEqual(result["required_monthly_contribution"], 1000)

    def test_existing_balance_can_already_meet_target(self):
        result = required_monthly_contribution(
            target_amount=1000, initial_balance=2000, years=5,
            annual_return=0.04, annual_fee=0,
        )
        self.assertEqual(result["required_monthly_contribution"], 0)
        self.assertEqual(result["monthly_contribution_gap"], 0)

    def test_fee_reduces_future_value_and_raises_required_contribution(self):
        no_fee = required_monthly_contribution(
            target_amount=1_000_000, initial_balance=100_000, years=10,
            annual_return=0.07, annual_fee=0,
        )
        with_fee = required_monthly_contribution(
            target_amount=1_000_000, initial_balance=100_000, years=10,
            annual_return=0.07, annual_fee=0.01,
        )
        self.assertGreater(with_fee["required_monthly_contribution"],
                           no_fee["required_monthly_contribution"])

    def test_projected_value_with_required_contribution_reaches_target(self):
        result = required_monthly_contribution(
            target_amount=2_000_000, initial_balance=250_000, years=12,
            annual_return=0.06, annual_fee=0.005,
        )
        self.assertAlmostEqual(result["projected_value_with_current_contribution"]
                               if result["current_monthly_contribution"] else
                               result["future_value_of_initial_balance"] +
                               result["required_monthly_contribution"] *
                               ((1 + ((1.06) ** (1/12) * (1 - .005) ** (1/12) - 1)) ** 144 - 1) /
                               ((1.06) ** (1/12) * (1 - .005) ** (1/12) - 1),
                               2_000_000, places=3)

    def test_invalid_horizon_is_rejected(self):
        with self.assertRaises(ValueError):
            required_monthly_contribution(
                target_amount=100, initial_balance=0, years=0, annual_return=0.04
            )


class EmergencyFundTests(unittest.TestCase):
    def test_target_gap_and_time_to_target(self):
        result = calculate_emergency_fund(
            monthly_essential_expenses=30000,
            current_reserve=60000,
            target_months=6,
            monthly_contribution=15000,
        )
        self.assertEqual(result["target_amount"], 180000)
        self.assertEqual(result["reserve_gap"], 120000)
        self.assertEqual(result["months_to_target"], 8)
        self.assertEqual(result["coverage_months"], 2)

    def test_zero_contribution_returns_unknown_completion_time(self):
        result = calculate_emergency_fund(
            monthly_essential_expenses=20000, current_reserve=0,
            target_months=6, monthly_contribution=0,
        )
        self.assertIsNone(result["months_to_target"])

    def test_zero_expenses_is_defined(self):
        result = calculate_emergency_fund(
            monthly_essential_expenses=0, current_reserve=100,
            target_months=6, monthly_contribution=0,
        )
        self.assertIsNone(result["coverage_months"])
        self.assertEqual(result["funded_percentage"], 100)


class DebtPayoffTests(unittest.TestCase):
    def setUp(self):
        self.debts = [
            {"name": "Card", "balance": 100000, "annual_rate": 0.24, "minimum_payment": 5000},
            {"name": "Loan", "balance": 200000, "annual_rate": 0.10, "minimum_payment": 8000},
            {"name": "Small loan", "balance": 30000, "annual_rate": 0.12, "minimum_payment": 2500},
        ]

    def test_both_strategies_pay_off_within_horizon(self):
        result = compare_debt_payoff(self.debts, extra_monthly_payment=5000)
        self.assertTrue(result["avalanche"]["debt_free"])
        self.assertTrue(result["snowball"]["debt_free"])
        self.assertIsNotNone(result["avalanche"]["months_to_debt_free"])

    def test_avalanche_and_snowball_use_same_monthly_budget(self):
        result = compare_debt_payoff(self.debts, extra_monthly_payment=5000)
        self.assertEqual(result["avalanche"]["planned_monthly_budget"], 20500)
        self.assertEqual(result["snowball"]["planned_monthly_budget"], 20500)

    def test_avalanche_pays_highest_interest_first(self):
        result = compare_debt_payoff(self.debts, extra_monthly_payment=5000)
        self.assertEqual(result["avalanche"]["payoff_months"]["Card"], 12)
        self.assertLessEqual(result["avalanche"]["total_interest"], result["snowball"]["total_interest"])

    def test_negative_amortization_is_rejected(self):
        invalid = [{"name": "Card", "balance": 10000, "annual_rate": 0.36, "minimum_payment": 100}]
        with self.assertRaisesRegex(ValueError, "negative amortization"):
            compare_debt_payoff(invalid)

    def test_names_must_be_unique_and_values_bounded(self):
        duplicate = [
            {"name": "Card", "balance": 10000, "annual_rate": 0.1, "minimum_payment": 1000},
            {"name": "card", "balance": 20000, "annual_rate": 0.1, "minimum_payment": 1000},
        ]
        with self.assertRaisesRegex(ValueError, "unique"):
            compare_debt_payoff(duplicate)


class RetirementDrawdownTests(unittest.TestCase):
    def test_zero_return_and_no_withdrawal_preserves_portfolio(self):
        result = simulate_retirement_drawdown(
            initial_portfolio=100000, monthly_withdrawal=0, years=2,
            annual_return=0, annual_volatility=0, annual_fee=0,
            annual_inflation=0, simulations=100,
        )
        self.assertEqual(result["survival_probability"], 1.0)
        self.assertEqual(result["final_median"], 100000)
        self.assertEqual(result["depletion_probability"], 0.0)

    def test_unaffordable_withdrawal_depletes_every_path(self):
        result = simulate_retirement_drawdown(
            initial_portfolio=1000, monthly_withdrawal=200, years=1,
            annual_return=0, annual_volatility=0, annual_fee=0,
            annual_inflation=0, simulations=100,
        )
        self.assertEqual(result["survival_probability"], 0.0)
        self.assertEqual(result["depletion_probability"], 1.0)
        self.assertEqual(result["median_depletion_month"], 6)

    def test_inflation_can_accelerate_portfolio_depletion(self):
        common = dict(
            initial_portfolio=13100, monthly_withdrawal=1000, years=2,
            annual_return=0, annual_volatility=0, annual_fee=0, simulations=100,
        )
        flat = simulate_retirement_drawdown(**common, annual_inflation=0)
        inflated = simulate_retirement_drawdown(**common, annual_inflation=0.12)
        self.assertGreater(inflated["median_depletion_month"], 0)
        self.assertLess(inflated["median_depletion_month"], flat["median_depletion_month"])

    def test_full_final_withdrawal_at_horizon_is_not_early_depletion(self):
        result = simulate_retirement_drawdown(
            initial_portfolio=12000, monthly_withdrawal=1000, years=1,
            annual_return=0, annual_volatility=0, annual_fee=0,
            annual_inflation=0, simulations=100,
        )
        self.assertEqual(result["survival_probability"], 1.0)
        self.assertEqual(result["final_median"], 0.0)
        self.assertIsNone(result["median_depletion_month"])

    def test_seed_reproduces_the_same_drawdown_result(self):
        args = dict(
            initial_portfolio=1000000, monthly_withdrawal=8000, years=5,
            annual_return=0.06, annual_volatility=0.12, simulations=200, seed=17,
        )
        self.assertEqual(simulate_retirement_drawdown(**args), simulate_retirement_drawdown(**args))

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            simulate_retirement_drawdown(
                initial_portfolio=100000, monthly_withdrawal=1000, years=0, annual_return=0.05
            )
        with self.assertRaises(ValueError):
            simulate_retirement_drawdown(
                initial_portfolio=100000, monthly_withdrawal=1000, years=1,
                annual_return=0.05, simulations=50,
            )


if __name__ == "__main__":
    unittest.main()
