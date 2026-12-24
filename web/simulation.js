/** Pure, dependency-free Monte Carlo functions shared by the browser interface and tests. */

const MAX_MONEY = 1e15;

export const DEFAULT_PLAN = Object.freeze({
  monthlyIncome: 100000,
  monthlyExpenses: 65000,
  initialBalance: 500000,
  monthlyContribution: 20000,
  targetAmount: 5000000,
  years: 15,
  annualReturn: 0.07,
  annualVolatility: 0.12,
  annualInflation: 0.04,
  annualFee: 0.005,
  simulations: 2000,
  seed: 42,
});

export function validatePlan(plan) {
  const money = ["monthlyIncome", "monthlyExpenses", "initialBalance", "monthlyContribution", "targetAmount"];
  for (const field of money) {
    const value = plan[field];
    if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > MAX_MONEY) {
      throw new Error(`${field} must be a finite number between 0 and ${MAX_MONEY}.`);
    }
  }
  const ranges = [
    ["annualReturn", -0.95, 1, false],
    ["annualVolatility", 0, 1, true],
    ["annualInflation", 0, 0.5, true],
    ["annualFee", 0, 0.1, true],
  ];
  for (const [field, minimum, maximum, inclusive] of ranges) {
    const value = plan[field];
    if (typeof value !== "number" || !Number.isFinite(value)
      || (inclusive ? value < minimum : value <= minimum) || value > maximum) {
      throw new Error(`${field} must be ${inclusive ? "at least" : "greater than"} ${minimum} and no more than ${maximum}.`);
    }
  }
  if (!Number.isInteger(plan.years) || plan.years < 1 || plan.years > 60) {
    throw new Error("years must be a whole number between 1 and 60.");
  }
  if (!Number.isInteger(plan.simulations) || plan.simulations < 100 || plan.simulations > 50000) {
    throw new Error("simulations must be a whole number between 100 and 50000.");
  }
  if (!Number.isInteger(plan.seed) || plan.seed < 0 || plan.seed > 0xffffffff) {
    throw new Error("seed must be a whole number between 0 and 4294967295.");
  }
}

function mulberry32(seed) {
  let state = seed >>> 0;
  return function random() {
    state += 0x6D2B79F5;
    let value = state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function createNormalGenerator(random) {
  let spare = null;
  return function normal() {
    if (spare !== null) {
      const value = spare;
      spare = null;
      return value;
    }
    let first = 0;
    let second = 0;
    while (first === 0) first = random();
    second = random();
    const magnitude = Math.sqrt(-2 * Math.log(first));
    const angle = 2 * Math.PI * second;
    spare = magnitude * Math.sin(angle);
    return magnitude * Math.cos(angle);
  };
}

function quantile(sortedValues, probability) {
  const position = (sortedValues.length - 1) * probability;
  const lower = Math.floor(position);
  const upper = Math.ceil(position);
  if (lower === upper) return sortedValues[lower];
  const fraction = position - lower;
  return sortedValues[lower] * (1 - fraction) + sortedValues[upper] * fraction;
}

export function runSimulation(plan) {
  validatePlan(plan);
  const random = mulberry32(plan.seed);
  const normal = createNormalGenerator(random);
  const monthlyMean = (1 + plan.annualReturn) ** (1 / 12) - 1;
  const monthlyVolatility = plan.annualVolatility / Math.sqrt(12);
  const monthlyFeeFactor = (1 - plan.annualFee) ** (1 / 12);
  const checkpoints = Array.from({ length: plan.years }, () => []);
  const finalValues = [];

  for (let path = 0; path < plan.simulations; path += 1) {
    let balance = plan.initialBalance;
    for (let month = 0; month < plan.years * 12; month += 1) {
      const sampledReturn = Math.max(-0.95, monthlyMean + monthlyVolatility * (monthlyVolatility ? normal() : 0));
      balance = balance * (1 + sampledReturn) * monthlyFeeFactor + plan.monthlyContribution;
      if (!Number.isFinite(balance) || balance > MAX_MONEY * 1000) {
        throw new Error("Projection exceeded the supported numeric range. Reduce balances or assumptions.");
      }
      if ((month + 1) % 12 === 0) checkpoints[Math.floor(month / 12)].push(balance);
    }
    finalValues.push(balance);
  }

  finalValues.sort((a, b) => a - b);
  const projections = checkpoints.map((values, index) => {
    values.sort((a, b) => a - b);
    return {
      year: index + 1,
      percentile10: quantile(values, 0.1),
      median: quantile(values, 0.5),
      percentile90: quantile(values, 0.9),
    };
  });
  const finalMean = finalValues.reduce((sum, value) => sum + value / finalValues.length, 0);
  const finalMedian = quantile(finalValues, 0.5);
  const successCount = finalValues.reduce((count, value) => count + (value >= plan.targetAmount ? 1 : 0), 0);

  return {
    projections,
    goalProbability: successCount / finalValues.length,
    finalMean,
    finalMedian,
    finalPercentile10: quantile(finalValues, 0.1),
    finalPercentile90: quantile(finalValues, 0.9),
    inflationAdjustedMedian: finalMedian / ((1 + plan.annualInflation) ** plan.years),
    totalContributions: plan.monthlyContribution * plan.years * 12,
    savingsRate: plan.monthlyIncome > 0 ? (plan.monthlyIncome - plan.monthlyExpenses) / plan.monthlyIncome : null,
  };
}
