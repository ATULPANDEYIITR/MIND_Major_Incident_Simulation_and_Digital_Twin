"use strict";

const byId = (id) => document.getElementById(id);
const state = {
  scenarios: [],
  selectedScenario: null,
  runCount: 0,
  latestResult: null,
  latestRunId: null,
};
const svgNs = "http://www.w3.org/2000/svg";

async function requestJson(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { ...(options.headers || {}) } });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload?.error?.message || ("Request failed (" + response.status + ")"));
  }
  return payload;
}

function setStatus(message, tone = "neutral") {
  const element = byId("run-status");
  element.textContent = message;
  element.dataset.tone = tone;
}

function syncParameterLabels() {
  byId("delay-value").textContent = byId("response-delay").value + " min";
  byId("units-value").textContent = byId("response-units").value + " units";
  byId("intensity-value").textContent = Number(byId("intensity").value).toFixed(2) + "×";
}

function currentParameters() {
  return {
    response_delay_minutes: Number(byId("response-delay").value),
    response_units: Number(byId("response-units").value),
    intensity_multiplier: Number(byId("intensity").value),
    horizon_minutes: Number(byId("horizon").value),
  };
}

function renderScenario(scenario) {
  state.selectedScenario = scenario;
  byId("scenario-description").textContent = scenario.description;
  byId("asset-count").textContent = scenario.asset_count + " NODES";
  const list = byId("scenario-assets");
  list.replaceChildren();
  for (const asset of scenario.assets) {
    const item = document.createElement("li");
    item.textContent = asset.name;
    item.title = asset.category + " · criticality " + (asset.criticality * 100).toFixed(0) + "%";
    list.append(item);
  }
  byId("assets-caption").textContent = scenario.asset_count + " connected assets in network";
}

function svgElement(name, attributes = {}) {
  const element = document.createElementNS(svgNs, name);
  for (const [key, value] of Object.entries(attributes)) {
    element.setAttribute(key, String(value));
  }
  return element;
}

function renderChart(timeline, horizon) {
  const svg = byId("risk-chart");
  svg.replaceChildren();
  const plot = { left: 42, right: 704, top: 14, bottom: 188 };
  const x = (minute) => plot.left + (minute / horizon) * (plot.right - plot.left);
  const y = (score) => plot.bottom - (score / 100) * (plot.bottom - plot.top);
  const defs = svgElement("defs");
  const gradient = svgElement("linearGradient", { id: "risk-area", x1: "0", x2: "0", y1: "0", y2: "1" });
  gradient.append(svgElement("stop", { offset: "0%", "stop-color": "#52e0bd", "stop-opacity": ".22" }));
  gradient.append(svgElement("stop", { offset: "100%", "stop-color": "#52e0bd", "stop-opacity": "0" }));
  defs.append(gradient);
  svg.append(defs);
  for (const score of [0, 20, 40, 60, 80, 100]) {
    svg.append(svgElement("line", {
      x1: plot.left,
      x2: plot.right,
      y1: y(score),
      y2: y(score),
      class: score === 40 ? "chart-reference" : "chart-grid-line",
    }));
    const label = svgElement("text", {
      x: 30,
      y: y(score) + 3,
      "text-anchor": "end",
      class: "chart-axis-label",
    });
    label.textContent = String(score);
    svg.append(label);
  }
  const points = timeline.map((entry) => [x(entry.minute), y(entry.risk_score)]);
  const linePath = points
    .map((point, index) => (index ? "L" : "M") + point[0].toFixed(1) + "," + point[1].toFixed(1))
    .join(" ");
  const areaPath = linePath + " L" + plot.right + "," + plot.bottom + " L" + plot.left + "," + plot.bottom + " Z";
  svg.append(svgElement("path", { d: areaPath, class: "chart-area" }));
  svg.append(svgElement("path", { d: linePath, class: "chart-line" }));
  const last = points[points.length - 1];
  if (last) {
    svg.append(svgElement("circle", { cx: last[0], cy: last[1], r: 4.5, class: "chart-point" }));
  }
  byId("chart-mid-label").textContent = "+ " + horizon / 120 + " HOURS";
  byId("chart-end-label").textContent = "+ " + horizon / 60 + " HOURS";
  svg.setAttribute(
    "aria-label",
    "Risk index starts at " + timeline[0].risk_score + " and reaches a peak of " +
      Math.max(...timeline.map((item) => item.risk_score)) + " over " + horizon + " minutes",
  );
}

function formatPeople(value) {
  return new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value);
}

function renderAssets(items) {
  const container = byId("asset-results");
  container.replaceChildren();
  byId("asset-result-count").textContent = String(items.length).padStart(2, "0");
  for (const item of items) {
    const row = document.createElement("div");
    row.className = "asset-row";
    const name = document.createElement("span");
    name.className = "asset-name";
    name.textContent = item.name;
    const status = document.createElement("span");
    status.className = "asset-status";
    status.textContent = item.peak_impact.toFixed(1) + " · " + item.status;
    const track = document.createElement("div");
    track.className = "asset-progress";
    const fill = document.createElement("span");
    fill.style.width = Math.max(0, Math.min(100, item.peak_impact)) + "%";
    fill.dataset.level = item.peak_impact >= 60 ? "high" : item.peak_impact >= 30 ? "medium" : "low";
    track.append(fill);
    row.append(name, status, track);
    container.append(row);
  }
}

function renderCheckpoints(timeline, delay) {
  const indices = new Set([
    0,
    Math.min(timeline.length - 1, Math.round(delay / 15)),
    Math.floor((timeline.length - 1) / 2),
    timeline.length - 1,
  ]);
  const points = [...indices].sort((a, b) => a - b).map((index) => timeline[index]);
  const container = byId("checkpoint-list");
  container.replaceChildren();
  for (const point of points) {
    const row = document.createElement("div");
    row.className = "checkpoint";
    const time = document.createElement("span");
    time.className = "checkpoint-time";
    time.textContent = point.minute === 0
      ? "T+00"
      : "T+" + String(Math.floor(point.minute / 60)).padStart(2, "0") + ":" +
        String(point.minute % 60).padStart(2, "0");
    const copy = document.createElement("div");
    copy.className = "checkpoint-copy";
    const title = document.createElement("strong");
    title.textContent = point.risk_score.toFixed(1) + " risk index";
    const detail = document.createElement("small");
    detail.textContent = point.impacted_assets + " assets impacted · " +
      formatPeople(point.population_at_risk) + " exposure proxy";
    copy.append(title, detail);
    row.append(time, copy);
    container.append(row);
  }
}

function renderResult(result, runId) {
  state.latestResult = result;
  state.latestRunId = runId;
  const summary = result.summary;
  const riskValue = byId("risk-value");
  riskValue.replaceChildren(document.createTextNode(summary.peak_risk_score.toFixed(1)));
  const riskUnit = document.createElement("small");
  riskUnit.textContent = "/ 100";
  riskValue.append(riskUnit);
  byId("risk-caption").textContent = summary.severity + " modeled severity";
  byId("population-value").textContent = formatPeople(summary.peak_population_at_risk);
  const assetsValue = byId("assets-value");
  assetsValue.replaceChildren(document.createTextNode(String(summary.peak_impacted_assets)));
  const assetsUnit = document.createElement("small");
  assetsUnit.textContent = " / " + summary.asset_count;
  assetsValue.append(assetsUnit);
  byId("recovery-value").textContent = summary.recovery_minutes === null
    ? "Not reached"
    : summary.recovery_minutes + "m";
  byId("recovery-caption").textContent = summary.recovery_minutes === null
    ? "Low-impact threshold not reached"
    : "First modeled low-impact checkpoint";
  const badge = byId("result-badge");
  badge.dataset.state = summary.peak_risk_score >= 60 ? "warning" : "ready";
  badge.lastElementChild.textContent = summary.severity.toUpperCase() + " · COMPLETE";
  renderChart(result.timeline, summary.horizon_minutes);
  renderAssets(result.asset_results);
  renderCheckpoints(result.timeline, result.parameters.response_delay_minutes);
  state.runCount += 1;
  byId("run-count").textContent = state.runCount + " " + (state.runCount === 1 ? "run" : "runs") + " this session";
  byId("export-button").disabled = false;
  byId("compare-button").disabled = false;
  byId("comparison-results").replaceChildren();
  setStatus("Run complete · " + result.scenario_name + " · " + result.timeline.length + " time points.", "success");
}

async function runSimulation() {
  const button = byId("run-button");
  button.disabled = true;
  button.querySelector("span:nth-child(2)").textContent = "Running model…";
  setStatus("Evaluating asset dependencies and response assumptions…");
  const payload = { scenario_id: byId("scenario-select").value, ...currentParameters() };
  try {
    const response = await requestJson("/api/simulations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    renderResult(response.result, response.run_id);
  } catch (error) {
    setStatus(error.message || "The simulation could not be completed.", "error");
  } finally {
    button.disabled = false;
    button.querySelector("span:nth-child(2)").textContent = "Run simulation";
  }
}

function appendCell(row, value, className = "") {
  const cell = document.createElement("td");
  if (className) cell.className = className;
  cell.textContent = value;
  row.append(cell);
}

function renderComparison(comparison) {
  const container = byId("comparison-results");
  container.replaceChildren();
  const heading = document.createElement("div");
  heading.className = "comparison-heading";
  const title = document.createElement("h3");
  title.textContent = "Response plan comparison";
  const note = document.createElement("p");
  note.textContent = "Change versus " + comparison.baseline_label +
    " · negative risk deltas indicate a lower modeled score.";
  heading.append(title, note);
  const table = document.createElement("table");
  table.className = "comparison-table";
  const head = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const label of ["Plan", "Peak risk", "Δ risk", "Assets impacted", "Recovery"]) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = label;
    headRow.append(cell);
  }
  head.append(headRow);
  const body = document.createElement("tbody");
  for (const variant of comparison.variants) {
    const row = document.createElement("tr");
    appendCell(row, variant.label);
    appendCell(row, variant.summary.peak_risk_score.toFixed(1));
    const delta = variant.delta_vs_baseline.peak_risk_score;
    appendCell(row, (delta > 0 ? "+" : "") + delta.toFixed(1), "comparison-delta");
    appendCell(row, String(variant.summary.peak_impacted_assets));
    appendCell(
      row,
      variant.summary.recovery_minutes === null ? "Not reached" : variant.summary.recovery_minutes + " min",
    );
    body.append(row);
  }
  table.append(head, body);
  const disclaimer = document.createElement("p");
  disclaimer.className = "comparison-disclaimer";
  disclaimer.textContent = "Illustrative sensitivity analysis only. A lower model score is not a real-world response recommendation.";
  container.append(heading, table, disclaimer);
}

async function compareResponsePlans() {
  const button = byId("compare-button");
  button.disabled = true;
  setStatus("Comparing bounded response assumptions…");
  const current = currentParameters();
  const variants = [{ label: "Current plan", ...current }];
  if (current.response_delay_minutes > 0) {
    variants.push({
      label: "Earlier response",
      ...current,
      response_delay_minutes: Math.max(0, current.response_delay_minutes - 30),
    });
  }
  if (current.response_units < 20) {
    variants.push({
      label: "Higher capacity",
      ...current,
      response_units: Math.min(20, current.response_units + 4),
    });
  }
  if (variants.length === 1) {
    variants.push({
      label: "Intensity sensitivity",
      ...current,
      intensity_multiplier: current.intensity_multiplier >= 1.5
        ? 1.45
        : Math.min(1.5, current.intensity_multiplier + 0.05),
    });
  }
  try {
    const comparison = await requestJson("/api/simulations/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id: byId("scenario-select").value, runs: variants }),
    });
    renderComparison(comparison);
    setStatus("Comparison complete · " + comparison.variants.length + " bounded variants.", "success");
  } catch (error) {
    setStatus(error.message || "The comparison could not be completed.", "error");
  } finally {
    button.disabled = false;
  }
}

async function exportLatestRun() {
  if (!state.latestRunId) return;
  const button = byId("export-button");
  button.disabled = true;
  try {
    const response = await fetch("/api/simulations/" + encodeURIComponent(state.latestRunId) + "/export?format=csv");
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload?.error?.message || ("Export failed (" + response.status + ")"));
    }
    const csv = await response.blob();
    const url = URL.createObjectURL(csv);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "mind-" + state.latestRunId + ".csv";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
    setStatus("CSV export prepared for run " + state.latestRunId.slice(0, 8) + ".", "success");
  } catch (error) {
    setStatus(error.message || "The export could not be completed.", "error");
  } finally {
    button.disabled = false;
  }
}

async function loadApplication() {
  try {
    const [health, catalogue] = await Promise.all([requestJson("/api/health"), requestJson("/api/scenarios")]);
    state.scenarios = catalogue.scenarios;
    byId("engine-status").textContent = "Online · v" + health.version;
    byId("scenario-count").textContent = state.scenarios.length + " exercise models";
    const select = byId("scenario-select");
    select.replaceChildren();
    for (const scenario of state.scenarios) {
      const option = document.createElement("option");
      option.value = scenario.scenario_id;
      option.textContent = scenario.name;
      select.append(option);
    }
    select.disabled = false;
    byId("run-button").disabled = false;
    renderScenario(state.scenarios[0]);
    setStatus("Select assumptions, then run the exercise.");
  } catch (error) {
    byId("engine-status").textContent = "Unavailable";
    setStatus("Could not connect to the local engine: " + error.message, "error");
  }
}

byId("response-delay").addEventListener("input", syncParameterLabels);
byId("response-units").addEventListener("input", syncParameterLabels);
byId("intensity").addEventListener("input", syncParameterLabels);
byId("scenario-select").addEventListener("change", (event) => {
  const scenario = state.scenarios.find((item) => item.scenario_id === event.target.value);
  if (scenario) renderScenario(scenario);
});
byId("run-button").addEventListener("click", runSimulation);
byId("compare-button").addEventListener("click", compareResponsePlans);
byId("export-button").addEventListener("click", exportLatestRun);
syncParameterLabels();
loadApplication();
