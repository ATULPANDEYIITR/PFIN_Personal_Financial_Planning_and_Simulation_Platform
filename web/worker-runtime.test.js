import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_PLAN } from "./simulation.js";
import { runWorkerTask } from "./worker-runtime.js";

const compactPlan = {
  ...DEFAULT_PLAN,
  years: 2,
  simulations: 100,
  annualVolatility: 0,
  annualReturn: 0,
  annualFee: 0,
  annualInflation: 0,
  initialBalance: 10000,
  monthlyContribution: 500,
  targetAmount: 25000,
};

test("dashboard task returns base, goal and sensitivity results", () => {
  const result = runWorkerTask({ type: "dashboard", plan: compactPlan });

  assert.equal(result.simulation.projections.length, 2);
  assert.equal(result.goalContribution.years, 2);
  assert.deepEqual(result.scenarios.map((row) => row.name), [
    "Conservative",
    "Base case",
    "Higher return",
  ]);
  assert.equal(result.scenarios[1].goalProbability, result.simulation.goalProbability);
});

test("dashboard task is reproducible for an unchanged seed", () => {
  assert.deepEqual(
    runWorkerTask({ type: "dashboard", plan: compactPlan }),
    runWorkerTask({ type: "dashboard", plan: compactPlan }),
  );
});

test("retirement task returns the requested year-end checkpoints", () => {
  const result = runWorkerTask({
    type: "retirement",
    inputs: {
      initialPortfolio: 120000,
      monthlyWithdrawal: 1000,
      years: 3,
      annualReturn: 0,
      annualVolatility: 0,
      annualInflation: 0,
      annualFee: 0,
      simulations: 100,
      seed: 9,
    },
  });

  assert.deepEqual(result.projections.map((row) => row.year), [1, 2, 3]);
  assert.equal(result.finalMedian, 84000);
  assert.equal(result.survivalProbability, 1);
});

test("worker runtime rejects malformed and unsupported tasks", () => {
  assert.throws(() => runWorkerTask(null), /task object/);
  assert.throws(() => runWorkerTask({ type: "unknown" }), /Unsupported calculation task/);
  assert.throws(() => runWorkerTask({ type: "dashboard", plan: { ...compactPlan, years: 0 } }), /years/);
});
