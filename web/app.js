import { DEFAULT_PLAN, validatePlan } from "./simulation.js";
import { calculateEmergencyFund, compareDebtPayoff } from "./planning.js";
import { runWorkerTask } from "./worker-runtime.js";
import { initializeAuthentication } from "./auth.js";

const currency = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 0,
});
const number = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });
const form = document.querySelector("#plan-form");
const status = document.querySelector("#status-message");
const sampleButton = document.querySelector("#load-sample");
const resetButton = document.querySelector("#reset-plan");
const saveButton = document.querySelector("#save-plan");
const exportButton = document.querySelector("#export-report");
const tableBody = document.querySelector("#projection-rows");
let latestResult = null;
let advancedResults = {};
let planRequestId = 0;
let retirementRequestId = 0;
let nextWorkerRequestId = 0;
let calculationWorker = null;
const pendingWorkerRequests = new Map();
const submitButton = form.querySelector('button[type="submit"]');

try {
  if (typeof Worker !== "undefined") {
    calculationWorker = new Worker(new URL("./simulation.worker.js", import.meta.url), { type: "module" });
    calculationWorker.addEventListener("message", ({ data }) => {
      const pending = pendingWorkerRequests.get(data?.id);
      if (!pending) return;
      pendingWorkerRequests.delete(data.id);
      if (data.ok) pending.resolve(data.result);
      else pending.reject(new Error(data.error || "The calculation could not be completed."));
    });
    calculationWorker.addEventListener("error", () => {
      for (const pending of pendingWorkerRequests.values()) {
        pending.reject(new Error("The background calculation worker stopped unexpectedly."));
      }
      pendingWorkerRequests.clear();
      calculationWorker?.terminate();
      calculationWorker = null;
    });
  }
} catch {
  calculationWorker = null;
}

function runBackgroundTask(task) {
  if (!calculationWorker) return Promise.resolve().then(() => runWorkerTask(task));
  return new Promise((resolve, reject) => {
    const id = ++nextWorkerRequestId;
    pendingWorkerRequests.set(id, { resolve, reject });
    try {
      calculationWorker.postMessage({ id, task });
    } catch (error) {
      pendingWorkerRequests.delete(id);
      reject(error);
    }
  });
}

function readPlan() {
  const data = new FormData(form);
  const plan = {};
  for (const [name, value] of data.entries()) {
    if (String(value).trim() === "") throw new Error(`${name} is required.`);
    const numericValue = Number(value);
    plan[name] = ["annualReturn", "annualVolatility", "annualInflation", "annualFee"].includes(name)
      ? numericValue / 100 : numericValue;
  }
  return plan;
}

function populate(plan) {
  for (const [name, value] of Object.entries(plan)) {
    const input = form.elements.namedItem(name);
    if (input) input.value = String(["annualReturn", "annualVolatility", "annualInflation", "annualFee"].includes(name) ? value * 100 : value);
  }
}

function setStatus(element, message, kind = "info") {
  element.textContent = message;
  element.dataset.kind = kind;
}

function drawChart(projections) {
  const svg = document.querySelector("#projection-chart");
  const width = 760;
  const height = 260;
  const padding = { top: 18, right: 18, bottom: 34, left: 92 };
  const maxValue = Math.max(1, ...projections.map((row) => row.percentile90));
  const x = (index) => padding.left + index * (width - padding.left - padding.right) / Math.max(1, projections.length - 1);
  const y = (value) => height - padding.bottom - value / maxValue * (height - padding.top - padding.bottom);
  const makePath = (field) => projections.map((row, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(2)},${y(row[field]).toFixed(2)}`).join(" ");
  const upper = projections.map((row, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(2)},${y(row.percentile90).toFixed(2)}`).join(" ");
  const lower = [...projections].reverse().map((row, reverseIndex) => {
    const index = projections.length - 1 - reverseIndex;
    return `L${x(index).toFixed(2)},${y(row.percentile10).toFixed(2)}`;
  }).join(" ");
  svg.replaceChildren();
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  const namespace = "http://www.w3.org/2000/svg";
  const append = (tag, attributes) => {
    const element = document.createElementNS(namespace, tag);
    for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, String(value));
    svg.append(element);
    return element;
  };
  for (let tick = 0; tick <= 4; tick += 1) {
    const value = maxValue * tick / 4;
    const tickY = y(value);
    append("line", { x1: padding.left, x2: width - padding.right, y1: tickY, y2: tickY, class: "chart-grid" });
    const label = append("text", { x: padding.left - 10, y: tickY + 4, "text-anchor": "end", class: "chart-label" });
    label.textContent = currency.format(value);
  }
  append("path", { d: `${upper} ${lower} Z`, class: "chart-band" });
  append("path", { d: makePath("median"), class: "chart-median" });
  projections.forEach((row, index) => {
    const label = append("text", { x: x(index), y: height - 10, "text-anchor": "middle", class: "chart-label" });
    label.textContent = `Y${row.year}`;
  });
}

function renderAdvancedResults(goal, scenarioResults) {
  document.querySelector("#required-contribution").textContent = currency.format(goal.requiredMonthlyContribution);
  document.querySelector("#contribution-gap").textContent = currency.format(goal.monthlyContributionGap);
  document.querySelector("#current-contribution-value").textContent = currency.format(goal.projectedValueWithCurrentContribution);
  setStatus(document.querySelector("#goal-planner-status"),
    "Deterministic benchmark using the current return and fee assumptions. It does not include return volatility.", "info");

  const body = document.querySelector("#scenario-rows");
  body.replaceChildren();
  for (const scenario of scenarioResults) {
    const row = document.createElement("tr");
    const values = [
      scenario.name,
      `${number.format(scenario.annualReturn * 100)}%`,
      currency.format(scenario.finalMedian),
      `${number.format(scenario.goalProbability * 100)}%`,
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    body.append(row);
  }
  advancedResults.goalContribution = goal;
  advancedResults.scenarios = scenarioResults;
}

function renderResult(result, plan, advanced) {
  latestResult = { assumptions: plan, ...result };
  exportButton.disabled = false;
  document.querySelector("#goal-probability").textContent = `${number.format(result.goalProbability * 100)}%`;
  document.querySelector("#median-balance").textContent = currency.format(result.finalMedian);
  document.querySelector("#real-balance").textContent = currency.format(result.inflationAdjustedMedian);
  document.querySelector("#contributions-total").textContent = currency.format(result.totalContributions);
  document.querySelector("#range-label").textContent = `${currency.format(result.finalPercentile10)} – ${currency.format(result.finalPercentile90)}`;
  document.querySelector("#savings-rate").textContent = result.savingsRate === null ? "Not available" : `${number.format(result.savingsRate * 100)}%`;
  tableBody.replaceChildren();
  for (const row of result.projections) {
    const tr = document.createElement("tr");
    const values = [row.year, currency.format(row.percentile10), currency.format(row.median), currency.format(row.percentile90)];
    for (const value of values) {
      const td = document.createElement("td");
      td.textContent = String(value);
      tr.append(td);
    }
    tableBody.append(tr);
  }
  drawChart(result.projections);
  renderAdvancedResults(advanced.goalContribution, advanced.scenarios);
  setStatus(status, "Simulation complete. Results are calculated in this browser.", "success");
}

async function runFromForm() {
  const requestId = ++planRequestId;
  latestResult = null;
  exportButton.disabled = true;
  submitButton.disabled = true;
  setStatus(status, "Running simulations in the background. You can continue using the page.", "info");

  try {
    const plan = readPlan();
    const output = await runBackgroundTask({ type: "dashboard", plan });
    if (requestId !== planRequestId) return;
    renderResult(output.simulation, plan, output);
  } catch (error) {
    if (requestId === planRequestId) {
      setStatus(status, error.message || "The plan could not be simulated.", "error");
    }
  } finally {
    if (requestId === planRequestId) submitButton.disabled = false;
  }
}

function runEmergencyPlanner() {
  const output = document.querySelector("#emergency-status");
  try {
    const result = calculateEmergencyFund({
      monthlyEssentialExpenses: Number(document.querySelector("#emergency-expenses").value),
      currentReserve: Number(document.querySelector("#emergency-reserve").value),
      targetMonths: Number(document.querySelector("#emergency-months").value),
      monthlyContribution: Number(document.querySelector("#emergency-contribution").value),
    });
    document.querySelector("#emergency-target").textContent = currency.format(result.targetAmount);
    document.querySelector("#emergency-gap").textContent = currency.format(result.reserveGap);
    document.querySelector("#emergency-coverage").textContent = result.coverageMonths === null
      ? "Not applicable" : `${number.format(result.coverageMonths)} months`;
    document.querySelector("#emergency-timeline").textContent = result.monthsToTarget === null
      ? "No allocation" : result.monthsToTarget === 0 ? "Target met" : `${result.monthsToTarget} months`;
    advancedResults.emergencyFund = result;
    setStatus(output, "Reserve target and runway calculated from the assumptions entered.", "success");
  } catch (error) {
    setStatus(output, error.message, "error");
  }
}

async function runRetirementPlanner() {
  const requestId = ++retirementRequestId;
  const output = document.querySelector("#retirement-status");
  const button = document.querySelector("#calculate-retirement");
  button.disabled = true;
  setStatus(output, "Running the retirement stress test in the background…", "info");
  try {
    const inputs = {
      initialPortfolio: Number(document.querySelector("#retirement-portfolio").value),
      monthlyWithdrawal: Number(document.querySelector("#retirement-withdrawal").value),
      years: Number(document.querySelector("#retirement-years").value),
      annualReturn: Number(document.querySelector("#retirement-return").value) / 100,
      annualVolatility: Number(document.querySelector("#retirement-volatility").value) / 100,
      annualInflation: Number(document.querySelector("#retirement-inflation").value) / 100,
      annualFee: Number(document.querySelector("#retirement-fee").value) / 100,
      simulations: Number(document.querySelector("#retirement-simulations").value),
      seed: Number(document.querySelector("#retirement-seed").value),
    };
    const result = await runBackgroundTask({ type: "retirement", inputs });
    if (requestId !== retirementRequestId) return;
    document.querySelector("#retirement-survival").textContent = `${number.format(result.survivalProbability * 100)}%`;
    document.querySelector("#retirement-depletion").textContent = `${number.format(result.depletionProbability * 100)}%`;
    document.querySelector("#retirement-depletion-month").textContent = result.medianDepletionMonth === null
      ? "Not observed" : `Month ${number.format(result.medianDepletionMonth)}`;
    document.querySelector("#retirement-ending").textContent = currency.format(result.finalMedian);
    const body = document.querySelector("#retirement-rows");
    body.replaceChildren();
    for (const rowData of result.projections) {
      const row = document.createElement("tr");
      const values = [
        rowData.year,
        currency.format(rowData.percentile10),
        currency.format(rowData.median),
        currency.format(rowData.percentile90),
      ];
      for (const value of values) {
        const cell = document.createElement("td");
        cell.textContent = String(value);
        row.append(cell);
      }
      body.append(row);
    }
    advancedResults.retirement = result;
    setStatus(output, "Withdrawal stress test completed. Survival means every scheduled withdrawal was fully funded.", "success");
  } catch (error) {
    if (requestId === retirementRequestId) {
      setStatus(output, error.message || "The retirement stress test could not be completed.", "error");
    }
  } finally {
    if (requestId === retirementRequestId) button.disabled = false;
  }
}

function runDebtPlanner() {
  const output = document.querySelector("#debt-status");
  try {
    const debts = [
      { prefix: "one", name: "debt-one-name", balance: "debt-one-balance", rate: "debt-one-rate", minimum: "debt-one-minimum" },
      { prefix: "two", name: "debt-two-name", balance: "debt-two-balance", rate: "debt-two-rate", minimum: "debt-two-minimum" },
      { prefix: "three", name: "debt-three-name", balance: "debt-three-balance", rate: "debt-three-rate", minimum: "debt-three-minimum" },
    ].map((fields) => ({
      name: document.getElementById(fields.name).value,
      balance: Number(document.getElementById(fields.balance).value),
      annualRate: Number(document.getElementById(fields.rate).value) / 100,
      minimumPayment: Number(document.getElementById(fields.minimum).value),
    }));
    const result = compareDebtPayoff(debts, Number(document.querySelector("#debt-extra").value));
    const body = document.querySelector("#debt-rows");
    body.replaceChildren();
    for (const method of [result.avalanche, result.snowball]) {
      const row = document.createElement("tr");
      const priority = method.strategy === "avalanche"
        ? [...debts].sort((a, b) => b.annualRate - a.annualRate).map((debt) => debt.name)
        : [...debts].sort((a, b) => a.balance - b.balance).map((debt) => debt.name);
      const values = [
        method.strategy === "avalanche" ? "Avalanche · highest rate first" : "Snowball · smallest balance first",
        method.debtFree ? `${method.monthsToDebtFree} months` : "Not within 600 months",
        currency.format(method.totalInterest),
        priority.join(" → "),
      ];
      for (const value of values) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      body.append(row);
    }
    advancedResults.debtPayoff = result;
    const difference = result.interestDifference;
    const message = difference > 0.005
      ? `With these inputs, avalanche incurs ${currency.format(difference)} less interest.`
      : difference < -0.005
        ? `With these inputs, snowball incurs ${currency.format(Math.abs(difference))} less interest.`
        : "Both strategies have effectively equal modeled interest costs.";
    setStatus(output, message, "success");
  } catch (error) {
    setStatus(output, error.message, "error");
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  runFromForm();
});

form.addEventListener("input", () => {
  planRequestId += 1;
  latestResult = null;
  exportButton.disabled = true;
  submitButton.disabled = false;
  setStatus(status, "Assumptions changed. Run the simulation to refresh the report.", "info");
});

sampleButton.addEventListener("click", () => {
  populate(DEFAULT_PLAN);
  runFromForm();
});

resetButton.addEventListener("click", () => {
  populate(DEFAULT_PLAN);
  try {
    localStorage.removeItem("pfin-plan-v1");
    setStatus(status, "Sample assumptions restored. Saved browser data cleared.", "info");
  } catch {
    setStatus(status, "Sample assumptions restored. Browser storage is unavailable.", "info");
  }
  runFromForm();
});

saveButton.addEventListener("click", () => {
  try {
    const plan = readPlan();
    validatePlan(plan);
    localStorage.setItem("pfin-plan-v1", JSON.stringify(plan));
    setStatus(status, "Plan saved on this device only.", "success");
  } catch (error) {
    setStatus(status, error.message, "error");
  }
});

document.querySelector("#calculate-emergency").addEventListener("click", runEmergencyPlanner);
document.querySelector("#calculate-debt").addEventListener("click", runDebtPlanner);
document.querySelector("#calculate-retirement").addEventListener("click", runRetirementPlanner);

for (const selector of ["#emergency-expenses", "#emergency-reserve", "#emergency-months", "#emergency-contribution"]) {
  document.querySelector(selector).addEventListener("input", () => { delete advancedResults.emergencyFund; });
}
for (const selector of [
  "#debt-one-name", "#debt-one-balance", "#debt-one-rate", "#debt-one-minimum",
  "#debt-two-name", "#debt-two-balance", "#debt-two-rate", "#debt-two-minimum",
  "#debt-three-name", "#debt-three-balance", "#debt-three-rate", "#debt-three-minimum", "#debt-extra",
]) {
  document.querySelector(selector).addEventListener("input", () => { delete advancedResults.debtPayoff; });
}
for (const selector of [
  "#retirement-portfolio", "#retirement-withdrawal", "#retirement-years", "#retirement-return",
  "#retirement-volatility", "#retirement-inflation", "#retirement-fee", "#retirement-simulations", "#retirement-seed",
]) {
  document.querySelector(selector).addEventListener("input", () => {
    retirementRequestId += 1;
    delete advancedResults.retirement;
    document.querySelector("#calculate-retirement").disabled = false;
  });
}

exportButton.addEventListener("click", () => {
  if (!latestResult) return;
  const payload = {
    generatedAt: new Date().toISOString(),
    ...latestResult,
    advanced: advancedResults,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "pfin-advanced-planning-report.json";
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  setStatus(status, "Advanced planning report exported as JSON.", "success");
});

try {
  const saved = localStorage.getItem("pfin-plan-v1");
  populate(saved ? { ...DEFAULT_PLAN, ...JSON.parse(saved) } : DEFAULT_PLAN);
} catch {
  populate(DEFAULT_PLAN);
}
const installButton = document.querySelector("#install-app");
let deferredInstallPrompt = null;

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  deferredInstallPrompt = event;
  installButton.hidden = false;
});

installButton.addEventListener("click", async () => {
  if (!deferredInstallPrompt) return;
  const promptEvent = deferredInstallPrompt;
  deferredInstallPrompt = null;
  installButton.hidden = true;
  try {
    await promptEvent.prompt();
    await promptEvent.userChoice;
  } catch {
    setStatus(status, "The browser could not start the installation prompt.", "error");
  }
});

window.addEventListener("appinstalled", () => {
  setStatus(status, "PFIN has been installed on this device.", "success");
});

if ("serviceWorker" in navigator && location.protocol !== "file:") {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./service-worker.js").catch(() => {
      // Offline support is an enhancement; the online application remains usable.
    });
  });
}

initializeAuthentication();
runFromForm();
runEmergencyPlanner();
runDebtPlanner();
runRetirementPlanner();
