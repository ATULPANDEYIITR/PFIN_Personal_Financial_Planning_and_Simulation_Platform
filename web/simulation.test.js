import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_PLAN, runSimulation, validatePlan } from "./simulation.js";

function smallPlan(overrides = {}) {
  return { ...DEFAULT_PLAN, years: 3, simulations: 250, ...overrides };
}

test("same seed returns identical simulation output", () => {
  assert.deepEqual(runSimulation(smallPlan()), runSimulation(smallPlan()));
});

test("zero return and zero volatility produce the expected balance", () => {
  const result = runSimulation(smallPlan({
    initialBalance: 1000,
    monthlyContribution: 100,
    annualReturn: 0,
    annualVolatility: 0,
    annualFee: 0,
    years: 2,
    targetAmount: 5000,
  }));
  assert.equal(result.finalMedian, 3400);
  assert.equal(result.totalContributions, 2400);
  assert.equal(result.goalProbability, 0);
});

test("percentile ranges are ordered at every checkpoint", () => {
  const result = runSimulation(smallPlan());
  for (const row of result.projections) {
    assert.ok(row.percentile10 <= row.median);
    assert.ok(row.median <= row.percentile90);
  }
});

test("invalid money values and out-of-range assumptions are rejected", () => {
  assert.throws(() => validatePlan(smallPlan({ monthlyContribution: -1 })), /monthlyContribution/);
  assert.throws(() => validatePlan(smallPlan({ annualVolatility: 1.5 })), /annualVolatility/);
  assert.throws(() => validatePlan(smallPlan({ simulations: 99 })), /simulations/);
  assert.throws(() => validatePlan(smallPlan({ years: 0 })), /years/);
});

test("zero income has a null savings rate", () => {
  const result = runSimulation(smallPlan({ monthlyIncome: 0, monthlyExpenses: 0 }));
  assert.equal(result.savingsRate, null);
});
