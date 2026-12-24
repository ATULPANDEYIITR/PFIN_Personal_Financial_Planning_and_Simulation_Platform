import { DEFAULT_PLAN, runSimulation } from "./simulation.js";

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

function setStatus(message, kind = "info") {
  status.textContent = message;
  status.dataset.kind = kind;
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

function renderResult(result, plan) {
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
  setStatus("Simulation complete. Results are calculated in this browser.", "success");
}

function runFromForm() {
  latestResult = null;
  exportButton.disabled = true;
  try {
    const plan = readPlan();
    renderResult(runSimulation(plan), plan);
  } catch (error) {
    setStatus(error.message || "The plan could not be simulated.", "error");
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  runFromForm();
});

sampleButton.addEventListener("click", () => {
  populate(DEFAULT_PLAN);
  runFromForm();
});

resetButton.addEventListener("click", () => {
  populate(DEFAULT_PLAN);
  try {
    localStorage.removeItem("pfin-plan-v1");
    setStatus("Sample assumptions restored. Saved browser data cleared.", "info");
  } catch {
    setStatus("Sample assumptions restored. Browser storage is unavailable.", "info");
  }
  runFromForm();
});

saveButton.addEventListener("click", () => {
  try {
    const plan = readPlan();
    runSimulation(plan);
    localStorage.setItem("pfin-plan-v1", JSON.stringify(plan));
    setStatus("Plan saved on this device only.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
});

exportButton.addEventListener("click", () => {
  if (!latestResult) return;
  const payload = { generatedAt: new Date().toISOString(), ...latestResult };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "pfin-simulation-report.json";
  link.click();
  URL.revokeObjectURL(url);
  setStatus("Simulation report exported as JSON.", "success");
});

try {
  const saved = localStorage.getItem("pfin-plan-v1");
  populate(saved ? { ...DEFAULT_PLAN, ...JSON.parse(saved) } : DEFAULT_PLAN);
} catch {
  populate(DEFAULT_PLAN);
}
runFromForm();
