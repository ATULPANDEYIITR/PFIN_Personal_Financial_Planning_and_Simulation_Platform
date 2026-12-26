const MAX_MONEY = 1e15;

function finiteNonnegative(name, value, maximum = MAX_MONEY) {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > maximum) {
    throw new Error(`${name} must be a finite number between 0 and ${maximum}.`);
  }
  return value;
}

function rate(name, value, minimum = 0, maximum = 1) {
  if (typeof value !== "number" || !Number.isFinite(value) || value < minimum || value > maximum) {
    throw new Error(`${name} must be between ${minimum} and ${maximum}.`);
  }
  return value;
}

export function requiredMonthlyContribution({
  targetAmount, initialBalance, years, annualReturn, annualFee = 0, currentMonthlyContribution = 0,
}) {
  const target = finiteNonnegative("targetAmount", targetAmount);
  const initial = finiteNonnegative("initialBalance", initialBalance);
  const current = finiteNonnegative("currentMonthlyContribution", currentMonthlyContribution);
  const annual = rate("annualReturn", annualReturn, -0.95, 1);
  const fee = rate("annualFee", annualFee, 0, 0.1);
  if (!Number.isInteger(years) || years < 1 || years > 60) {
    throw new Error("years must be a whole number between 1 and 60.");
  }

  const months = years * 12;
  const monthlyFactor = (1 + annual) ** (1 / 12) * (1 - fee) ** (1 / 12);
  if (!Number.isFinite(monthlyFactor) || monthlyFactor <= 0) throw new Error("Invalid monthly growth factor.");
  const grownInitial = initial * (monthlyFactor ** months);
  const gap = Math.max(0, target - grownInitial);
  const monthlyRate = monthlyFactor - 1;
  const annuityFactor = Math.abs(monthlyRate) < 1e-12
    ? months
    : Math.expm1(months * Math.log(monthlyFactor)) / monthlyRate;
  if (!Number.isFinite(annuityFactor) || annuityFactor <= 0) {
    throw new Error("Unable to calculate a finite contribution for these assumptions.");
  }
  const required = gap / annuityFactor;
  return {
    years,
    months,
    futureValueOfInitialBalance: grownInitial,
    targetGapAfterInitialGrowth: gap,
    requiredMonthlyContribution: required,
    currentMonthlyContribution: current,
    projectedValueWithCurrentContribution: grownInitial + current * annuityFactor,
    monthlyContributionGap: Math.max(0, required - current),
    totalRequiredContributions: required * months,
  };
}

export function calculateEmergencyFund({
  monthlyEssentialExpenses, currentReserve, targetMonths = 6, monthlyContribution = 0,
}) {
  const expenses = finiteNonnegative("monthlyEssentialExpenses", monthlyEssentialExpenses);
  const reserve = finiteNonnegative("currentReserve", currentReserve);
  const contribution = finiteNonnegative("monthlyContribution", monthlyContribution);
  if (!Number.isInteger(targetMonths) || targetMonths < 1 || targetMonths > 24) {
    throw new Error("targetMonths must be a whole number between 1 and 24.");
  }
  const targetAmount = expenses * targetMonths;
  if (!Number.isFinite(targetAmount) || targetAmount > MAX_MONEY) throw new Error("Reserve target exceeds the supported range.");
  const reserveGap = Math.max(0, targetAmount - reserve);
  const monthsRatio = contribution > 0 ? reserveGap / contribution : null;
  if (monthsRatio !== null && !Number.isFinite(monthsRatio)) {
    throw new Error("Monthly contribution is too small to estimate months to target.");
  }
  const monthsToTarget = reserveGap === 0 ? 0 : (contribution > 0 ? Math.ceil(monthsRatio) : null);
  return {
    targetAmount,
    currentReserve: reserve,
    reserveGap,
    coverageMonths: expenses > 0 ? reserve / expenses : null,
    fundedPercentage: targetAmount > 0 ? Math.min(100, reserve / targetAmount * 100) : 100,
    monthlyContribution: contribution,
    monthsToTarget,
  };
}

function normalizeDebts(debts) {
  if (!Array.isArray(debts) || debts.length < 1 || debts.length > 20) {
    throw new Error("Provide between 1 and 20 debts.");
  }
  const names = new Set();
  return debts.map((debt, index) => {
    if (!debt || typeof debt !== "object" || Array.isArray(debt)) throw new Error(`Debt ${index + 1} must be an object.`);
    const allowed = new Set(["name", "balance", "annualRate", "minimumPayment"]);
    const unknown = Object.keys(debt).filter((key) => !allowed.has(key));
    if (unknown.length) throw new Error(`Debt ${index + 1} contains unknown field(s): ${unknown.join(", ")}.`);
    if (typeof debt.name !== "string" || !debt.name.trim() || debt.name.trim().length > 60) {
      throw new Error(`Debt ${index + 1} needs a name between 1 and 60 characters.`);
    }
    const name = debt.name.trim();
    if (names.has(name.toLowerCase())) throw new Error(`Debt names must be unique: ${name}.`);
    names.add(name.toLowerCase());
    const balance = finiteNonnegative(`${name}.balance`, debt.balance);
    if (balance <= 0) throw new Error(`${name}.balance must be greater than zero.`);
    const annualRate = rate(`${name}.annualRate`, debt.annualRate, 0, 1);
    const minimumPayment = finiteNonnegative(`${name}.minimumPayment`, debt.minimumPayment);
    const firstInterest = balance * annualRate / 12;
    if (minimumPayment <= firstInterest) {
      throw new Error(`${name}.minimumPayment must exceed first month's interest (${firstInterest.toFixed(2)}) to avoid negative amortization.`);
    }
    return { name, balance, annualRate, minimumPayment };
  });
}

function runDebtStrategy(debts, extraMonthlyPayment, strategy, monthsLimit) {
  const working = debts.map((debt) => ({ ...debt }));
  const baseMinimums = working.reduce((sum, debt) => sum + debt.minimumPayment, 0);
  const monthlyBudget = baseMinimums + extraMonthlyPayment;
  const payoffMonths = Object.fromEntries(working.map((debt) => [debt.name, null]));
  const schedule = [];
  let totalInterest = 0;
  let totalPaid = 0;

  for (let month = 1; month <= monthsLimit; month += 1) {
    let interestThisMonth = 0;
    for (const debt of working) {
      const interest = debt.balance * debt.annualRate / 12;
      debt.balance += interest;
      interestThisMonth += interest;
    }
    totalInterest += interestThisMonth;

    let minimumsPaid = 0;
    for (const debt of working) {
      if (debt.balance <= 0) continue;
      const payment = Math.min(debt.balance, debt.minimumPayment);
      debt.balance = Math.max(0, debt.balance - payment);
      minimumsPaid += payment;
      if (debt.balance === 0 && payoffMonths[debt.name] === null) payoffMonths[debt.name] = month;
    }

    let remainingBudget = Math.max(0, monthlyBudget - minimumsPaid);
    const active = working.filter((debt) => debt.balance > 0);
    active.sort(strategy === "avalanche"
      ? (a, b) => b.annualRate - a.annualRate || a.balance - b.balance || a.name.localeCompare(b.name)
      : (a, b) => a.balance - b.balance || b.annualRate - a.annualRate || a.name.localeCompare(b.name));

    for (const debt of active) {
      if (remainingBudget <= 0) break;
      const payment = Math.min(debt.balance, remainingBudget);
      debt.balance = Math.max(0, debt.balance - payment);
      remainingBudget -= payment;
      if (debt.balance === 0 && payoffMonths[debt.name] === null) payoffMonths[debt.name] = month;
    }

    const monthlyPaid = monthlyBudget - remainingBudget;
    totalPaid += monthlyPaid;
    const remainingBalance = working.reduce((sum, debt) => sum + debt.balance, 0);
    schedule.push({ month, payment: monthlyPaid, interest: interestThisMonth, remainingBalance });
    if (remainingBalance <= 1e-8) break;
  }

  const remainingDebts = working.filter((debt) => debt.balance > 1e-8)
    .map((debt) => ({ name: debt.name, balance: debt.balance }));
  const debtFree = remainingDebts.length === 0;
  return {
    strategy,
    debtFree,
    monthsToDebtFree: debtFree ? schedule.length : null,
    totalInterest,
    totalPaid,
    initialDebt: debts.reduce((sum, debt) => sum + debt.balance, 0),
    baseMonthlyMinimums: baseMinimums,
    extraMonthlyPayment,
    plannedMonthlyBudget: monthlyBudget,
    payoffMonths,
    remainingDebts,
    schedule,
  };
}

export function compareDebtPayoff(debts, extraMonthlyPayment = 0, monthsLimit = 600) {
  const extra = finiteNonnegative("extraMonthlyPayment", extraMonthlyPayment);
  if (!Number.isInteger(monthsLimit) || monthsLimit < 1 || monthsLimit > 1200) {
    throw new Error("monthsLimit must be a whole number between 1 and 1200.");
  }
  const normalized = normalizeDebts(debts);
  const avalanche = runDebtStrategy(normalized, extra, "avalanche", monthsLimit);
  const snowball = runDebtStrategy(normalized, extra, "snowball", monthsLimit);
  const fasterStrategy = avalanche.monthsToDebtFree !== null
    && (snowball.monthsToDebtFree === null || avalanche.monthsToDebtFree <= snowball.monthsToDebtFree)
    ? "avalanche" : snowball.monthsToDebtFree !== null ? "snowball" : null;
  return {
    assumptions: {
      extraMonthlyPayment: extra,
      monthsLimit,
      debtCount: normalized.length,
      initialDebt: normalized.reduce((sum, debt) => sum + debt.balance, 0),
    },
    avalanche,
    snowball,
    interestDifference: snowball.totalInterest - avalanche.totalInterest,
    fasterStrategy,
  };
}


function retirementRandomGenerator(seed) {
  let state = seed >>> 0;
  return function random() {
    state += 0x6D2B79F5;
    let value = state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function retirementNormalGenerator(random) {
  let spare = null;
  return function normal() {
    if (spare !== null) {
      const value = spare;
      spare = null;
      return value;
    }
    let first = 0;
    while (first === 0) first = random();
    const second = random();
    const magnitude = Math.sqrt(-2 * Math.log(first));
    const angle = 2 * Math.PI * second;
    spare = magnitude * Math.sin(angle);
    return magnitude * Math.cos(angle);
  };
}

function retirementQuantile(sortedValues, probability) {
  const position = (sortedValues.length - 1) * probability;
  const lower = Math.floor(position);
  const upper = Math.ceil(position);
  if (lower === upper) return sortedValues[lower];
  const fraction = position - lower;
  return sortedValues[lower] * (1 - fraction) + sortedValues[upper] * fraction;
}

export function simulateRetirementDrawdown({
  initialPortfolio,
  monthlyWithdrawal,
  years,
  annualReturn,
  annualVolatility = 0.10,
  annualInflation = 0.04,
  annualFee = 0.005,
  simulations = 2000,
  seed = 42,
}) {
  const initial = finiteNonnegative("initialPortfolio", initialPortfolio);
  const withdrawal = finiteNonnegative("monthlyWithdrawal", monthlyWithdrawal);
  const annual = rate("annualReturn", annualReturn, -0.95, 1);
  const volatility = rate("annualVolatility", annualVolatility, 0, 1);
  const inflation = rate("annualInflation", annualInflation, 0, 0.5);
  const fee = rate("annualFee", annualFee, 0, 0.1);
  if (!Number.isInteger(years) || years < 1 || years > 60) throw new Error("years must be a whole number between 1 and 60.");
  if (!Number.isInteger(simulations) || simulations < 100 || simulations > 50000) {
    throw new Error("simulations must be a whole number between 100 and 50000.");
  }
  if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff) {
    throw new Error("seed must be a whole number between 0 and 4294967295.");
  }

  const random = retirementRandomGenerator(seed);
  const normal = retirementNormalGenerator(random);
  const monthlyMean = (1 + annual) ** (1 / 12) - 1;
  const monthlyVolatility = volatility / Math.sqrt(12);
  const monthlyFeeFactor = (1 - fee) ** (1 / 12);
  const checkpoints = Array.from({ length: years }, () => []);
  const endingBalances = [];
  const depletionMonths = [];
  const months = years * 12;

  for (let path = 0; path < simulations; path += 1) {
    let balance = initial;
    let depletionMonth = null;
    for (let month = 1; month <= months; month += 1) {
      const sampledReturn = Math.max(-0.95, monthlyMean + (monthlyVolatility ? monthlyVolatility * normal() : 0));
      balance *= (1 + sampledReturn) * monthlyFeeFactor;
      const scheduledWithdrawal = withdrawal * ((1 + inflation) ** Math.floor((month - 1) / 12));
      if (balance + 1e-10 < scheduledWithdrawal) {
        balance = 0;
        if (depletionMonth === null) depletionMonth = month;
      } else {
        balance = Math.max(0, balance - scheduledWithdrawal);
      }
      if (!Number.isFinite(balance) || balance > MAX_MONEY * 1000) {
        throw new Error("Retirement projection exceeded the supported numeric range.");
      }
      if (month % 12 === 0) {
        // Month 12 is the first year-end checkpoint, so its array index is zero.
        const yearIndex = month / 12 - 1;
        checkpoints[yearIndex].push(balance);
      }
    }
    if (depletionMonth !== null) depletionMonths.push(depletionMonth);
    endingBalances.push(balance);
  }

  endingBalances.sort((a, b) => a - b);
  depletionMonths.sort((a, b) => a - b);
  const projections = checkpoints.map((values, index) => {
    values.sort((a, b) => a - b);
    return {
      year: index + 1,
      percentile10: retirementQuantile(values, 0.1),
      median: retirementQuantile(values, 0.5),
      percentile90: retirementQuantile(values, 0.9),
    };
  });
  return {
    assumptions: {
      initialPortfolio: initial,
      monthlyWithdrawal: withdrawal,
      years,
      annualReturn: annual,
      annualVolatility: volatility,
      annualInflation: inflation,
      annualFee: fee,
      simulations,
      seed,
    },
    survivalProbability: (simulations - depletionMonths.length) / simulations,
    depletionProbability: depletionMonths.length / simulations,
    medianDepletionMonth: depletionMonths.length ? retirementQuantile(depletionMonths, 0.5) : null,
    finalMean: endingBalances.reduce((sum, value) => sum + value / endingBalances.length, 0),
    finalMedian: retirementQuantile(endingBalances, 0.5),
    finalPercentile10: retirementQuantile(endingBalances, 0.1),
    finalPercentile90: retirementQuantile(endingBalances, 0.9),
    projections,
  };
}
