"""PFIN: Personal Financial Planning and Simulation Platform."""

from .models import FinancialPlan
from .planning import calculate_emergency_fund, compare_debt_payoff, required_monthly_contribution, simulate_retirement_drawdown
from .simulator import SimulationResult, run_simulation

__all__ = [
    "FinancialPlan",
    "SimulationResult",
    "run_simulation",
    "required_monthly_contribution",
    "calculate_emergency_fund",
    "compare_debt_payoff",
    "simulate_retirement_drawdown",
]
__version__ = "1.1.1"
