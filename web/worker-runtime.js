import { runSimulation } from "./simulation.js";
import {
  requiredMonthlyContribution,
  simulateRetirementDrawdown,
} from "./planning.js";

function calculateDashboard(plan) {
  const simulation = runSimulation(plan);
  const goalContribution = requiredMonthlyContribution({
    targetAmount: plan.targetAmount,
    initialBalance: plan.initialBalance,
    years: plan.years,
    annualReturn: plan.annualReturn,
    annualFee: plan.annualFee,
    currentMonthlyContribution: plan.monthlyContribution,
  });

  const scenarios = [
    { name: "Conservative", annualReturn: Math.max(-0.949, plan.annualReturn - 0.02) },
    { name: "Base case", annualReturn: plan.annualReturn },
    { name: "Higher return", annualReturn: Math.min(1, plan.annualReturn + 0.02) },
  ].map((scenario) => {
    const result = runSimulation({ ...plan, annualReturn: scenario.annualReturn });
    return {
      name: scenario.name,
      annualReturn: scenario.annualReturn,
      goalProbability: result.goalProbability,
      finalMean: result.finalMean,
      finalMedian: result.finalMedian,
      finalPercentile10: result.finalPercentile10,
      finalPercentile90: result.finalPercentile90,
      inflationAdjustedMedian: result.inflationAdjustedMedian,
      totalContributions: result.totalContributions,
      savingsRate: result.savingsRate,
    };
  });

  return { simulation, goalContribution, scenarios };
}

/**
 * Pure task dispatcher shared by the browser worker and Node regression tests.
 * No browser globals, network access, persistence, or external dependencies.
 */
export function runWorkerTask(task) {
  if (!task || typeof task !== "object" || Array.isArray(task)) {
    throw new TypeError("A calculation task object is required.");
  }

  if (task.type === "dashboard") {
    return calculateDashboard(task.plan);
  }

  if (task.type === "retirement") {
    return simulateRetirementDrawdown(task.inputs);
  }

  throw new Error(`Unsupported calculation task: ${String(task.type)}`);
}
