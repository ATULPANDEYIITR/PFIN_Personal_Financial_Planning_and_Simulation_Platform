"""Advanced goal, liquidity and debt planning calculators.

These tools model user-provided assumptions only. They do not recommend products,
set appropriate reserve levels, or replace individualized financial guidance.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

_MAX_MONEY = 1.0e15


def _finite_nonnegative(name: str, value: Any, *, maximum: float = _MAX_MONEY) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if value < 0 or value > maximum:
        raise ValueError(f"{name} must be between 0 and {maximum:g}")
    return float(value)


def _rate(name: str, value: Any, *, minimum: float = 0.0, maximum: float = 1.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if value < minimum or value > maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return float(value)


def required_monthly_contribution(
    *,
    target_amount: float,
    initial_balance: float,
    years: int,
    annual_return: float,
    annual_fee: float = 0.0,
    current_monthly_contribution: float = 0.0,
) -> dict[str, float | int]:
    """Calculate the month-end contribution for a deterministic target path.

    Annual return and annual fee are converted to monthly equivalent factors.
    The calculation assumes a constant rate and monthly contributions at month
    end. It is a benchmark, not a probability estimate.
    """
    target = _finite_nonnegative("target_amount", target_amount)
    initial = _finite_nonnegative("initial_balance", initial_balance)
    current = _finite_nonnegative("current_monthly_contribution", current_monthly_contribution)
    rate = _rate("annual_return", annual_return, minimum=-0.95)
    fee = _rate("annual_fee", annual_fee, maximum=0.10)
    if isinstance(years, bool) or not isinstance(years, int) or not 1 <= years <= 60:
        raise ValueError("years must be an integer between 1 and 60")

    months = years * 12
    monthly_factor = (1.0 + rate) ** (1.0 / 12.0) * (1.0 - fee) ** (1.0 / 12.0)
    if not math.isfinite(monthly_factor) or monthly_factor <= 0:
        raise ValueError("Combined monthly growth factor is invalid")
    grown_initial = initial * (monthly_factor ** months)
    gap = max(0.0, target - grown_initial)
    monthly_rate = monthly_factor - 1.0
    if abs(monthly_rate) < 1e-12:
        annuity_factor = float(months)
    else:
        annuity_factor = math.expm1(months * math.log(monthly_factor)) / monthly_rate
    if annuity_factor <= 0 or not math.isfinite(annuity_factor):
        raise ValueError("Unable to calculate a finite contribution for these assumptions")
    required = gap / annuity_factor
    projected_with_current = grown_initial + current * annuity_factor
    return {
        "years": years,
        "months": months,
        "future_value_of_initial_balance": grown_initial,
        "target_gap_after_initial_growth": gap,
        "required_monthly_contribution": required,
        "current_monthly_contribution": current,
        "projected_value_with_current_contribution": projected_with_current,
        "monthly_contribution_gap": max(0.0, required - current),
        "total_required_contributions": required * months,
    }


def calculate_emergency_fund(
    *,
    monthly_essential_expenses: float,
    current_reserve: float,
    target_months: int = 6,
    monthly_contribution: float = 0.0,
) -> dict[str, float | int | None]:
    """Estimate a cash-reserve target, coverage and time to target."""
    expenses = _finite_nonnegative("monthly_essential_expenses", monthly_essential_expenses)
    reserve = _finite_nonnegative("current_reserve", current_reserve)
    contribution = _finite_nonnegative("monthly_contribution", monthly_contribution)
    if isinstance(target_months, bool) or not isinstance(target_months, int) or not 1 <= target_months <= 24:
        raise ValueError("target_months must be an integer between 1 and 24")
    target = expenses * target_months
    if not math.isfinite(target) or target > _MAX_MONEY:
        raise ValueError("Emergency reserve target exceeds the supported range")
    gap = max(0.0, target - reserve)
    if gap == 0:
        months_needed = 0
    elif contribution == 0:
        months_needed = None
    else:
        months_ratio = gap / contribution
        if not math.isfinite(months_ratio):
            raise ValueError("Monthly contribution is too small to estimate months to target")
        months_needed = math.ceil(months_ratio)
    return {
        "target_amount": target,
        "current_reserve": reserve,
        "reserve_gap": gap,
        "coverage_months": (reserve / expenses if expenses > 0 else None),
        "funded_percentage": (min(100.0, reserve / target * 100.0) if target > 0 else 100.0),
        "monthly_contribution": contribution,
        "months_to_target": months_needed,
    }


def _normalize_debts(debts: Sequence[Mapping[str, Any]]) -> list[dict[str, float | str]]:
    if isinstance(debts, (str, bytes)) or not isinstance(debts, Sequence) or not debts:
        raise ValueError("debts must be a non-empty list")
    if len(debts) > 20:
        raise ValueError("At most 20 debts can be modeled at once")
    normalized: list[dict[str, float | str]] = []
    names: set[str] = set()
    for index, debt in enumerate(debts, start=1):
        if not isinstance(debt, Mapping):
            raise ValueError(f"Debt {index} must be an object")
        unknown = set(debt) - {"name", "balance", "annual_rate", "minimum_payment"}
        if unknown:
            raise ValueError(f"Debt {index} contains unknown fields: {', '.join(sorted(map(str, unknown)))}")
        name = debt.get("name", f"Debt {index}")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
            raise ValueError(f"Debt {index} name must contain 1 to 60 characters")
        name = name.strip()
        if name.casefold() in names:
            raise ValueError(f"Debt names must be unique: {name}")
        names.add(name.casefold())
        balance = _finite_nonnegative(f"{name}.balance", debt.get("balance"))
        if balance <= 0:
            raise ValueError(f"{name}.balance must be greater than zero")
        annual_rate = _rate(f"{name}.annual_rate", debt.get("annual_rate"), maximum=1.0)
        minimum = _finite_nonnegative(f"{name}.minimum_payment", debt.get("minimum_payment"))
        monthly_interest = balance * annual_rate / 12.0
        if minimum <= monthly_interest:
            raise ValueError(
                f"{name}.minimum_payment must exceed its first month's interest "
                f"({monthly_interest:.2f}) to avoid negative amortization"
            )
        normalized.append({
            "name": name,
            "balance": balance,
            "annual_rate": annual_rate,
            "minimum_payment": minimum,
        })
    return normalized


def _debt_payoff(
    debts: list[dict[str, float | str]],
    *,
    extra_monthly_payment: float,
    strategy: str,
    months_limit: int,
) -> dict[str, Any]:
    working = [dict(debt) for debt in debts]
    original_minimum_budget = math.fsum(float(debt["minimum_payment"]) for debt in working)
    monthly_budget = original_minimum_budget + extra_monthly_payment
    total_interest = 0.0
    total_paid = 0.0
    payoff_months: dict[str, int | None] = {str(debt["name"]): None for debt in working}
    schedule: list[dict[str, float | int]] = []

    for month in range(1, months_limit + 1):
        interest_this_month = 0.0
        for debt in working:
            balance = float(debt["balance"])
            interest = balance * float(debt["annual_rate"]) / 12.0
            debt["balance"] = balance + interest
            interest_this_month += interest
        total_interest += interest_this_month

        minimums_paid = 0.0
        for debt in working:
            balance = float(debt["balance"])
            if balance <= 0:
                continue
            payment = min(balance, float(debt["minimum_payment"]))
            debt["balance"] = max(0.0, balance - payment)
            minimums_paid += payment
            if float(debt["balance"]) == 0.0 and payoff_months[str(debt["name"])] is None:
                payoff_months[str(debt["name"])] = month

        remaining_budget = max(0.0, monthly_budget - minimums_paid)
        active = [debt for debt in working if float(debt["balance"]) > 0.0]
        if strategy == "avalanche":
            active.sort(key=lambda debt: (-float(debt["annual_rate"]), float(debt["balance"]), str(debt["name"])))
        else:
            active.sort(key=lambda debt: (float(debt["balance"]), -float(debt["annual_rate"]), str(debt["name"])))

        for debt in active:
            if remaining_budget <= 0:
                break
            balance = float(debt["balance"])
            payment = min(balance, remaining_budget)
            debt["balance"] = max(0.0, balance - payment)
            remaining_budget -= payment
            if float(debt["balance"]) == 0.0 and payoff_months[str(debt["name"])] is None:
                payoff_months[str(debt["name"])] = month

        monthly_paid = monthly_budget - remaining_budget
        total_paid += monthly_paid
        remaining_total = math.fsum(float(debt["balance"]) for debt in working)
        schedule.append({
            "month": month,
            "payment": monthly_paid,
            "interest": interest_this_month,
            "remaining_balance": remaining_total,
        })
        if remaining_total <= 1e-8:
            remaining_total = 0.0
            break

    debt_free = math.fsum(float(debt["balance"]) for debt in working) <= 1e-8
    remaining = [
        {"name": str(debt["name"]), "balance": float(debt["balance"])}
        for debt in working if float(debt["balance"]) > 1e-8
    ]
    return {
        "strategy": strategy,
        "debt_free": debt_free,
        "months_to_debt_free": (len(schedule) if debt_free else None),
        "total_interest": total_interest,
        "total_paid": total_paid,
        "initial_debt": math.fsum(float(debt["balance"]) for debt in debts),
        "base_monthly_minimums": original_minimum_budget,
        "extra_monthly_payment": extra_monthly_payment,
        "planned_monthly_budget": monthly_budget,
        "payoff_months": payoff_months,
        "remaining_debts": remaining,
        "schedule": schedule,
    }


def compare_debt_payoff(
    debts: Sequence[Mapping[str, Any]],
    *,
    extra_monthly_payment: float = 0.0,
    months_limit: int = 600,
) -> dict[str, Any]:
    """Compare avalanche (highest APR first) and snowball (lowest balance first).

    All minimum payments are paid first each month. The same fixed monthly
    budget (initial minimums plus extra payment) is then applied to the
    strategy's priority debt; unused minimum payment capacity rolls forward.
    """
    extra = _finite_nonnegative("extra_monthly_payment", extra_monthly_payment)
    if isinstance(months_limit, bool) or not isinstance(months_limit, int) or not 1 <= months_limit <= 1200:
        raise ValueError("months_limit must be an integer between 1 and 1200")
    normalized = _normalize_debts(debts)
    avalanche = _debt_payoff(
        normalized, extra_monthly_payment=extra, strategy="avalanche", months_limit=months_limit
    )
    snowball = _debt_payoff(
        normalized, extra_monthly_payment=extra, strategy="snowball", months_limit=months_limit
    )
    return {
        "assumptions": {
            "extra_monthly_payment": extra,
            "months_limit": months_limit,
            "debt_count": len(normalized),
            "initial_debt": math.fsum(float(debt["balance"]) for debt in normalized),
        },
        "avalanche": avalanche,
        "snowball": snowball,
        "interest_difference": snowball["total_interest"] - avalanche["total_interest"],
        "faster_strategy": (
            "avalanche" if avalanche["months_to_debt_free"] is not None
            and (snowball["months_to_debt_free"] is None
                 or avalanche["months_to_debt_free"] <= snowball["months_to_debt_free"])
            else "snowball" if snowball["months_to_debt_free"] is not None else None
        ),
    }


def simulate_retirement_drawdown(
    *,
    initial_portfolio: float,
    monthly_withdrawal: float,
    years: int,
    annual_return: float,
    annual_volatility: float = 0.10,
    annual_inflation: float = 0.04,
    annual_fee: float = 0.005,
    simulations: int = 2_000,
    seed: int = 42,
) -> dict[str, Any]:
    """Stress-test portfolio withdrawals under randomized monthly returns.

    Returns are applied first, the monthly fee factor is applied, and the
    inflation-stepped withdrawal is taken at month-end. A path is classified
    as depleted when it cannot fund the full scheduled withdrawal. This is a
    simplified sequence-of-returns model, not a retirement recommendation.
    """
    import random

    initial = _finite_nonnegative("initial_portfolio", initial_portfolio)
    withdrawal = _finite_nonnegative("monthly_withdrawal", monthly_withdrawal)
    rate = _rate("annual_return", annual_return, minimum=-0.95, maximum=1.0)
    volatility = _rate("annual_volatility", annual_volatility, maximum=1.0)
    inflation = _rate("annual_inflation", annual_inflation, maximum=0.5)
    fee = _rate("annual_fee", annual_fee, maximum=0.1)
    if isinstance(years, bool) or not isinstance(years, int) or not 1 <= years <= 60:
        raise ValueError("years must be an integer between 1 and 60")
    if isinstance(simulations, bool) or not isinstance(simulations, int) or not 100 <= simulations <= 50_000:
        raise ValueError("simulations must be an integer between 100 and 50000")
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2**32 - 1:
        raise ValueError("seed must be an integer between 0 and 4294967295")

    rng = random.Random(seed)
    monthly_mean = (1.0 + rate) ** (1.0 / 12.0) - 1.0
    monthly_volatility = volatility / math.sqrt(12.0)
    monthly_fee_factor = (1.0 - fee) ** (1.0 / 12.0)
    checkpoints: list[list[float]] = [[] for _ in range(years)]
    ending_balances: list[float] = []
    depletion_months: list[int] = []
    months = years * 12

    for _ in range(simulations):
        balance = initial
        depletion_month: int | None = None
        for month in range(1, months + 1):
            sampled_return = rng.gauss(monthly_mean, monthly_volatility) if monthly_volatility else monthly_mean
            sampled_return = max(-0.95, sampled_return)
            balance *= (1.0 + sampled_return) * monthly_fee_factor
            scheduled_withdrawal = withdrawal * ((1.0 + inflation) ** ((month - 1) // 12))
            if balance + 1e-10 < scheduled_withdrawal:
                balance = 0.0
                if depletion_month is None:
                    depletion_month = month
            else:
                balance = max(0.0, balance - scheduled_withdrawal)
            if not math.isfinite(balance) or balance > _MAX_MONEY * 1_000:
                raise ValueError("Retirement projection exceeded the supported numeric range")
            if month % 12 == 0:
                checkpoints[month // 12 - 1].append(balance)
        if depletion_month is not None:
            depletion_months.append(depletion_month)
        ending_balances.append(balance)

    ending_balances.sort()
    projections: list[dict[str, float | int]] = []
    for year, values in enumerate(checkpoints, start=1):
        values.sort()
        projections.append({
            "year": year,
            "percentile_10": _planning_quantile(values, 0.10),
            "median": _planning_quantile(values, 0.50),
            "percentile_90": _planning_quantile(values, 0.90),
        })
    depletion_months.sort()
    return {
        "assumptions": {
            "initial_portfolio": initial,
            "monthly_withdrawal": withdrawal,
            "years": years,
            "annual_return": rate,
            "annual_volatility": volatility,
            "annual_inflation": inflation,
            "annual_fee": fee,
            "simulations": simulations,
            "seed": seed,
        },
        "survival_probability": (simulations - len(depletion_months)) / simulations,
        "depletion_probability": len(depletion_months) / simulations,
        "median_depletion_month": (
            _planning_quantile([float(value) for value in depletion_months], 0.50)
            if depletion_months else None
        ),
        "final_mean": math.fsum(ending_balances) / len(ending_balances),
        "final_median": _planning_quantile(ending_balances, 0.50),
        "final_percentile_10": _planning_quantile(ending_balances, 0.10),
        "final_percentile_90": _planning_quantile(ending_balances, 0.90),
        "projections": projections,
    }


def _planning_quantile(sorted_values: list[float], probability: float) -> float:
    if not sorted_values:
        raise ValueError("Cannot calculate a quantile from an empty sequence")
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    fraction = position - lower
    return sorted_values[lower] * (1.0 - fraction) + sorted_values[upper] * fraction
