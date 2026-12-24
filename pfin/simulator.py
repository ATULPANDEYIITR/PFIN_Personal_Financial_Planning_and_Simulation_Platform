"""Reproducible Monte Carlo savings projections."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import random
from typing import Any

from .models import FinancialPlan


@dataclass(frozen=True, slots=True)
class AnnualProjection:
    year: int
    percentile_10: float
    median: float
    percentile_90: float


@dataclass(frozen=True, slots=True)
class SimulationResult:
    assumptions: dict[str, Any]
    projections: list[AnnualProjection]
    goal_probability: float
    final_mean: float
    final_median: float
    final_percentile_10: float
    final_percentile_90: float
    inflation_adjusted_median: float
    total_contributions: float
    savings_rate: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "assumptions": self.assumptions,
            "projections": [asdict(row) for row in self.projections],
            "goal_probability": self.goal_probability,
            "final_mean": self.final_mean,
            "final_median": self.final_median,
            "final_percentile_10": self.final_percentile_10,
            "final_percentile_90": self.final_percentile_90,
            "inflation_adjusted_median": self.inflation_adjusted_median,
            "total_contributions": self.total_contributions,
            "savings_rate": self.savings_rate,
        }


def _quantile(sorted_values: list[float], probability: float) -> float:
    """Linearly interpolated quantile for an already sorted sequence."""
    if not sorted_values:
        raise ValueError("Cannot calculate a quantile from an empty sequence")
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    fraction = position - lower
    return sorted_values[lower] * (1.0 - fraction) + sorted_values[upper] * fraction


def run_simulation(plan: FinancialPlan) -> SimulationResult:
    """Run independent monthly paths and summarize annual percentiles.

    Monthly returns are sampled from a normal distribution using the annual
    effective return converted to a monthly rate and annual volatility scaled
    by sqrt(12). A monthly return is floored at -95% to keep balances bounded.
    Contributions are added at each month-end; fees are applied monthly.
    """
    plan.validate()
    rng = random.Random(plan.seed)
    monthly_mean = (1.0 + plan.annual_return) ** (1.0 / 12.0) - 1.0
    monthly_volatility = plan.annual_volatility / math.sqrt(12.0)
    monthly_fee_factor = (1.0 - plan.annual_fee) ** (1.0 / 12.0)
    months = plan.years * 12
    checkpoints: list[list[float]] = [[] for _ in range(plan.years)]
    final_values: list[float] = []

    for _ in range(plan.simulations):
        balance = float(plan.initial_balance)
        for month in range(months):
            sampled_return = rng.gauss(monthly_mean, monthly_volatility) if monthly_volatility else monthly_mean
            sampled_return = max(-0.95, sampled_return)
            balance = balance * (1.0 + sampled_return) * monthly_fee_factor + plan.monthly_contribution
            if not math.isfinite(balance) or balance > plan.MAX_MONEY * 1_000:
                raise ValueError("Projection exceeded the supported numeric range; reduce balances or assumptions")
            if (month + 1) % 12 == 0:
                checkpoints[month // 12].append(balance)
        final_values.append(balance)

    final_values.sort()
    projections: list[AnnualProjection] = []
    for year, values in enumerate(checkpoints, start=1):
        values.sort()
        projections.append(AnnualProjection(
            year=year,
            percentile_10=_quantile(values, 0.10),
            median=_quantile(values, 0.50),
            percentile_90=_quantile(values, 0.90),
        ))

    mean = math.fsum(final_values) / len(final_values)
    median = _quantile(final_values, 0.50)
    successful = sum(value >= plan.target_amount for value in final_values)
    savings_rate = None
    if plan.monthly_income > 0:
        savings_rate = (plan.monthly_income - plan.monthly_expenses) / plan.monthly_income

    return SimulationResult(
        assumptions=asdict(plan),
        projections=projections,
        goal_probability=successful / len(final_values),
        final_mean=mean,
        final_median=median,
        final_percentile_10=_quantile(final_values, 0.10),
        final_percentile_90=_quantile(final_values, 0.90),
        inflation_adjusted_median=median / ((1.0 + plan.annual_inflation) ** plan.years),
        total_contributions=plan.monthly_contribution * months,
        savings_rate=savings_rate,
    )
