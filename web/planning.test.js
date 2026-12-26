import test from "node:test";
import assert from "node:assert/strict";
import {
  calculateEmergencyFund,
  compareDebtPayoff,
  requiredMonthlyContribution,
  simulateRetirementDrawdown,
} from "./planning.js";

const sampleDebts = [
  { name: "Card", balance: 100000, annualRate: 0.24, minimumPayment: 5000 },
  { name: "Loan", balance: 200000, annualRate: 0.10, minimumPayment: 8000 },
  { name: "Small loan", balance: 30000, annualRate: 0.12, minimumPayment: 2500 },
];

test("goal planner handles a zero return and zero fee", () => {
  const result = requiredMonthlyContribution({
    targetAmount: 12000, initialBalance: 0, years: 1, annualReturn: 0,
  });
  assert.equal(result.requiredMonthlyContribution, 1000);
});

test("goal planner accounts for fees and existing contributions", () => {
  const noFee = requiredMonthlyContribution({
    targetAmount: 1000000, initialBalance: 100000, years: 10, annualReturn: 0.07,
  });
  const fee = requiredMonthlyContribution({
    targetAmount: 1000000, initialBalance: 100000, years: 10, annualReturn: 0.07, annualFee: 0.01,
  });
  assert.ok(fee.requiredMonthlyContribution > noFee.requiredMonthlyContribution);
  assert.equal(fee.monthlyContributionGap, fee.requiredMonthlyContribution);
});

test("goal planner returns zero when current balance grows beyond target", () => {
  const result = requiredMonthlyContribution({
    targetAmount: 1000, initialBalance: 2000, years: 5, annualReturn: 0.04,
  });
  assert.equal(result.requiredMonthlyContribution, 0);
});

test("goal planner rejects invalid horizons and rates", () => {
  assert.throws(() => requiredMonthlyContribution({
    targetAmount: 100, initialBalance: 0, years: 0, annualReturn: 0.04,
  }), /years/);
  assert.throws(() => requiredMonthlyContribution({
    targetAmount: 100, initialBalance: 0, years: 1, annualReturn: -1,
  }), /annualReturn/);
});

test("emergency fund calculates target, runway and months to target", () => {
  const result = calculateEmergencyFund({
    monthlyEssentialExpenses: 30000, currentReserve: 60000, targetMonths: 6, monthlyContribution: 15000,
  });
  assert.equal(result.targetAmount, 180000);
  assert.equal(result.reserveGap, 120000);
  assert.equal(result.coverageMonths, 2);
  assert.equal(result.monthsToTarget, 8);
});

test("emergency fund handles zero contribution and zero expenses", () => {
  const result = calculateEmergencyFund({
    monthlyEssentialExpenses: 0, currentReserve: 0, targetMonths: 6, monthlyContribution: 0,
  });
  assert.equal(result.coverageMonths, null);
  assert.equal(result.monthsToTarget, 0);
  assert.equal(result.fundedPercentage, 100);
});

test("emergency fund validates the target period", () => {
  assert.throws(() => calculateEmergencyFund({
    monthlyEssentialExpenses: 1000, currentReserve: 0, targetMonths: 0,
  }), /targetMonths/);
});

test("debt comparison pays off debts using both strategies", () => {
  const result = compareDebtPayoff(sampleDebts, 5000);
  assert.equal(result.avalanche.debtFree, true);
  assert.equal(result.snowball.debtFree, true);
  assert.ok(result.avalanche.totalInterest <= result.snowball.totalInterest);
  assert.equal(result.avalanche.plannedMonthlyBudget, 20500);
  assert.equal(result.snowball.plannedMonthlyBudget, 20500);
});

test("avalanche directs extra payments to the highest rate debt", () => {
  const result = compareDebtPayoff(sampleDebts, 5000);
  assert.equal(result.avalanche.payoffMonths.Card, 12);
});

test("debt comparison rejects negative amortization", () => {
  assert.throws(() => compareDebtPayoff([
    { name: "Card", balance: 10000, annualRate: 0.36, minimumPayment: 100 },
  ]), /negative amortization/);
});

test("debt names are unique and input count is bounded", () => {
  assert.throws(() => compareDebtPayoff([
    { name: "Card", balance: 10000, annualRate: 0.1, minimumPayment: 1000 },
    { name: "card", balance: 20000, annualRate: 0.1, minimumPayment: 1000 },
  ]), /unique/);
  assert.throws(() => compareDebtPayoff([]), /between 1 and 20/);
});


test("retirement simulator preserves a no-withdrawal portfolio", () => {
  const result = simulateRetirementDrawdown({
    initialPortfolio: 100000, monthlyWithdrawal: 0, years: 2,
    annualReturn: 0, annualVolatility: 0, annualFee: 0, annualInflation: 0, simulations: 100,
  });
  assert.equal(result.survivalProbability, 1);
  assert.equal(result.finalMedian, 100000);
});

test("retirement simulator identifies an unaffordable withdrawal", () => {
  const result = simulateRetirementDrawdown({
    initialPortfolio: 1000, monthlyWithdrawal: 200, years: 1,
    annualReturn: 0, annualVolatility: 0, annualFee: 0, annualInflation: 0, simulations: 100,
  });
  assert.equal(result.survivalProbability, 0);
  assert.equal(result.depletionProbability, 1);
  assert.equal(result.medianDepletionMonth, 6);
});

test("inflation increases withdrawals and can accelerate depletion", () => {
  const common = {
    initialPortfolio: 13100, monthlyWithdrawal: 1000, years: 2,
    annualReturn: 0, annualVolatility: 0, annualFee: 0, simulations: 100,
  };
  const flat = simulateRetirementDrawdown({ ...common, annualInflation: 0 });
  const inflated = simulateRetirementDrawdown({ ...common, annualInflation: 0.12 });
  assert.ok(inflated.medianDepletionMonth < flat.medianDepletionMonth);
});

test("a final full withdrawal at the horizon is not early depletion", () => {
  const result = simulateRetirementDrawdown({
    initialPortfolio: 12000, monthlyWithdrawal: 1000, years: 1,
    annualReturn: 0, annualVolatility: 0, annualFee: 0, annualInflation: 0, simulations: 100,
  });
  assert.equal(result.survivalProbability, 1);
  assert.equal(result.finalMedian, 0);
  assert.equal(result.medianDepletionMonth, null);
});

test("retirement results are reproducible for a fixed seed", () => {
  const assumptions = {
    initialPortfolio: 1000000, monthlyWithdrawal: 8000, years: 5,
    annualReturn: 0.06, annualVolatility: 0.12, simulations: 200, seed: 17,
  };
  assert.deepEqual(
    simulateRetirementDrawdown(assumptions),
    simulateRetirementDrawdown(assumptions),
  );
});

test("retirement simulator rejects invalid input bounds", () => {
  assert.throws(() => simulateRetirementDrawdown({
    initialPortfolio: 100000, monthlyWithdrawal: 1000, years: 0, annualReturn: 0.05,
  }), /years/);
  assert.throws(() => simulateRetirementDrawdown({
    initialPortfolio: 100000, monthlyWithdrawal: 1000, years: 1, annualReturn: 0.05, simulations: 50,
  }), /simulations/);
});

test("both payoff strategies respect a configured simulation cap", () => {
  const result = compareDebtPayoff(sampleDebts, 0, 1);
  assert.equal(result.avalanche.debtFree, false);
  assert.equal(result.snowball.debtFree, false);
  assert.equal(result.avalanche.schedule.length, 1);
});

test("retirement simulator records every annual checkpoint", () => {
  const result = simulateRetirementDrawdown({
    initialPortfolio: 250000,
    monthlyWithdrawal: 0,
    years: 3,
    annualReturn: 0,
    annualVolatility: 0,
    annualFee: 0,
    annualInflation: 0,
    simulations: 100,
  });

  assert.deepEqual(result.projections.map((row) => row.year), [1, 2, 3]);
  assert.deepEqual(result.projections.map((row) => row.median), [250000, 250000, 250000]);
  for (const row of result.projections) {
    assert.ok(row.percentile10 <= row.median);
    assert.ok(row.median <= row.percentile90);
  }
});
