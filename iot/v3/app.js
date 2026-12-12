import { paths, components, scenarios, researchBase, studies } from "./catalog.js";

const groups = [
  ["Vehicle", [["overview", "Vehicle overview"], ["twin", "Digital twin"]]],
  ["Systems", Object.entries(components).map(([id, item]) => [id, item.title])],
  ["Intelligence", [["predictions", "Predictions"], ["assistant", "AI assistant"], ["alerts", "Advisory history"], ["research", "Original research"]]],
  ["Manage", [["sources", "Data sources"], ["settings", "Vehicle settings"]]],
];
const titles = Object.fromEntries(groups.flatMap(([, links]) => links));
const activeStatuses = new Set(["target_below", "warning", "forecast_warning"]);
const sourceNames = {bench: "Synthetic telemetry", gateway: "External gateway", replay: "Historical replay"};
const statusNames = {
  target_below: "Below charge target",
  within_target: "Meets charge target",
  warning: "Outside configured range",
  forecast_warning: "Experimental trend warning",
  within_range: "Within configured range",
  stale: "Stale reading",
  unconfigured: "No advisory rule",
  research_only: "Historical measurement",
  experimental_forecast: "Experimental forecast",
  collecting: "Collecting history",
  baseline_not_beaten: "Baseline retained",
  unsupported_cadence: "Unsupported cadence",
  irregular_sampling: "Irregular sampling",
  out_of_bounds: "Estimate out of bounds",
  unsupported_source: "Historical source",
  invalid_history: "Invalid history",
};
const $ = (id) => document.getElementById(id);
const escape = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[character]);
const icon = (name) => `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name] || ""}</svg>`;
const dot = (kind = "") => `<span class="dot ${kind}" aria-hidden="true"></span>`;
const number = (value, digits = 1) => Number.isFinite(value) ? new Intl.NumberFormat("en", {maximumFractionDigits: digits}).format(value) : "—";
const units = (value, unit, digits = 1) => Number.isFinite(value) ? `${number(value, digits)} ${escape(unit)}` : "—";
const time = (ts, mode) => Number.isFinite(ts)
  ? mode === "replay" ? `+${number(ts, 0)} s` : new Date(ts * 1000).toLocaleTimeString("en", {hour12: false})
  : "—";
const date = (ts) => Number.isFinite(ts) ? new Date(ts * 1000).toLocaleString("en", {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"}) : "—";
const status = (key) => statusNames[key] || "Unavailable";
const assetKey = (asset) => asset ? `${asset.mode}/${asset.asset}` : "";
const assetTitle = (asset) => asset ? scenarios[asset.asset]?.title && asset.mode === "bench" ? scenarios[asset.asset].title : asset.asset : "No source";
const badge = (label, tone = "") => `<span class="badge ${tone}">${escape(label)}</span>`;
const link = (target, label, style = "text-link") => `<a class="${style}" href="#${target}">${escape(label)} ${icon("arrow")}</a>`;
const empty = (title, detail, target) => `<div class="empty"><strong>${escape(title)}</strong><p>${escape(detail)}</p>${target ? link(target, "Manage data sources") : ""}</div>`;

let state = null;
let notifications = null;
let research = null;
let issues = {};
let selected = localStorage.getItem("healthcar-v3-source") || "";
let page = "";
let selectedTwin = "battery";
let paused = false;
let polling = false;
let pollTimer;
let settingContext = "";
let settingRevision = 0;
let assistantTopic = "summary";

function currentAsset() {
  return state?.assets.find((asset) => assetKey(asset) === selected) ?? null;
}

function selectOptions(entries) {
  return entries.map(([key, label]) => `<option value="${escape(key)}">${escape(label)}</option>`).join("");
}

function updateRegion(id, content) {
  const el = $(id);
  if (!el || el.dataset.rendered === content) return;
  el.innerHTML = content;
  el.dataset.rendered = content;
}

function title(head, sub, right = "") {
  return `<div class="page-heading"><div><h1>${escape(head)}</h1><p>${escape(sub)}</p></div>${right}</div>`;
}

function panelTitle(head, sub = "", right = "") {
  return `<header class="panel-title"><div><h2>${escape(head)}</h2>${sub ? `<p>${escape(sub)}</p>` : ""}</div>${right}</header>`;
}

function control(id, label, options) {
  return `<label class="control"><span id="${id}-label">${label}</span><select id="${id}" aria-labelledby="${id}-label">${selectOptions(options)}</select></label>`;
}

function dataUnavailable() {
  if (issues.state && !state) return empty("Local API unavailable", "Check the HealthCar server, then refresh the connection.", "sources");
  if (!state) return empty("Loading telemetry", "Contacting the local HealthCar server.");
  const detail = state.gateway_only ? "Start an authorized external exporter to receive measurements."
    : "Waiting for an authorized external gateway or a running synthetic bench.";
  return empty("No telemetry received", detail, "sources");
}

function sourceStatus(asset) {
  if (issues.state) return ["API unavailable", "amber"];
  if (asset?.mode === "replay") return ["Historical replay", "quiet"];
  if (!asset) return ["Waiting for telemetry", "quiet"];
  if (!asset.receiving) return ["Source disconnected", "amber"];
  return asset.signals.some((signal) => !signal.stale) ? ["Receiving samples", "green"] : ["Stale source data", "amber"];
}

function signalFor(asset, component) {
  const signals = asset?.signals.filter((signal) => signal.component === component) || [];
  const fresh = signals.filter((signal) => !signal.stale && asset.mode !== "replay");
  return fresh.find((signal) => signal.channel === components[component].signal) || fresh[0]
    || signals.find((signal) => signal.channel === components[component].signal) || signals[0];
}

function sourceControls() {
  return `<div class="heading-action"><label class="control source-control"><span>Active source</span><select id="active-source" aria-label="Active source"></select></label></div>`;
}

function syncHeader(asset) {
  const mode = state?.gateway_only ? "Gateway only"
    : asset ? sourceNames[asset.mode] : state ? "Local pilot" : "Connecting";
  updateRegion("mode", `${dot(state?.gateway_only || issues.state ? "amber" : "blue")} <span>${mode}</span>`);
  $("crumb").textContent = titles[page] || titles.overview;
  const selector = $("active-source");
  if (selector) {
    const entries = (state?.assets || []).slice().sort((a, b) => {
      const order = [ "bench-healthcar", "bench-fast-charge" ];
      return (order.indexOf(a.asset) + 2) % 3 - (order.indexOf(b.asset) + 2) % 3;
    }).map((item) => [assetKey(item), `${assetTitle(item)} · ${sourceNames[item.mode]}`]);
    updateRegion("active-source", selectOptions(entries.length ? entries : [["", "No source available"]]));
    if (selector.value !== assetKey(asset)) selector.value = assetKey(asset);
    selector.disabled = !entries.length;
  }
  const messages = Object.entries(issues).map(([id, message]) => `${({state: "Telemetry", notifications: "Advisories", research: "Research"})[id]}: ${message}`);
  if (paused) messages.unshift("Updates paused in this browser. Ingestion can continue.");
  $("connection-banner").hidden = !messages.length;
  $("connection-banner").textContent = messages.join(" · ");
}

function visual(detail = false) {
  const spots = Object.entries(components).map(([id, component]) => {
    const attributes = `class="hotspot hotspot-${id}" style="--x:${component.x}%;--y:${component.y}%" aria-label="${component.title} hotspot"`;
    return detail
      ? `<button type="button" ${attributes} data-action="hotspot" data-component="${id}" aria-pressed="false"><span></span></button>`
      : `<a ${attributes} href="#${id}"><span></span></a>`;
  }).join("");
  return `<section class="vehicle-stage ${detail ? "wide-stage" : ""}">
    <div class="stage-header">
      <div><div class="eyebrow stage-kicker">${icon("twin")} VEHICLE DIGITAL TWIN</div><strong id="stage-name">Vehicle cutaway</strong></div>
      ${detail ? badge("Illustrative cutaway", "blue") : link("twin", "Open digital twin", "button subtle")}
    </div>
    <div class="vehicle-art">
      <img src="./electric-twin.webp" width="1280" height="644" alt="Illustrative EV cutaway showing the battery pack and front drive electronics" fetchpriority="high">
      ${spots}
    </div>
    <div class="stage-footer"><span>${dot("blue")} ${detail ? "Select a component hotspot" : "Explore the component hotspots"}</span><span id="stage-status"></span></div>
  </section>`;
}

function advisoryTone(row) {
  if (row.lifecycle === "resolved") return ["check", "green", "Resolved"];
  if (row.status === "target_below") return ["target", "blue", "Charge target"];
  return ["alert", "amber", row.status === "forecast_warning" ? "Trend advisory" : "Range advisory"];
}

function alertList(rows, compact = false) {
  if (!rows.length) return empty("No matching advisories", "Advisories appear when received measurements meet a configured rule.");
  return rows.map((row) => {
    const [symbol, tone, label] = advisoryTone(row);
    const heading = state?.settings_catalog.find((entry) => entry.channel === row.channel)?.label || components[row.component]?.title || row.channel;
    if (compact) return `<a class="summary-advisory" href="#alerts"><span class="alert-icon ${tone}">${icon(symbol)}</span>
      <span><strong>${escape(heading)}</strong><small>${escape(label)}</small></span>${icon("chevron")}</a>`;
    return `<article class="advisory-row" data-episode="${row.id}"><span class="alert-icon ${tone}">${icon(symbol)}</span><div>
      <h3>${escape(heading)} ${badge(label, tone)}</h3>
      <p>${escape(row.opening_evidence?.comment)}</p>
      <details><summary>Episode details</summary><dl class="facts">
        <div><dt>Opened</dt><dd>${date(row.opened_at)}</dd></div><div><dt>Updated</dt><dd>${date(row.updated_at)}</dd></div>
        <div><dt>Resolved</dt><dd>${date(row.closed_at)}</dd></div><div><dt>Asset</dt><dd>${escape(row.asset)} · ${escape(sourceNames[row.mode])}</dd></div>
      </dl><p>${escape(row.evidence?.comment)}</p></details>
      </div></article>`;
  }).join("");
}

function assetAlerts(asset) {
  return asset && notifications ? notifications.filter((row) => row.asset === asset.asset && row.mode === asset.mode) : [];
}

function spark(signal) {
  const points = signal?.history ?? [];
  if (points.length < 2) return "";
  const sample = points.slice(-28);
  const min = Math.min(...sample.map((point) => point[1]));
  const span = Math.max(...sample.map((point) => point[1])) - min || 1;
  const line = sample.map((point, index) => `${(index * 84 / (sample.length - 1)).toFixed(1)},${(23 - (point[1] - min) * 19 / span).toFixed(1)}`).join(" ");
  return `<svg class="spark" viewBox="0 0 84 26" aria-hidden="true"><polyline points="${line}" fill="none" stroke="currentColor" stroke-width="1.3" vector-effect="non-scaling-stroke"/></svg>`;
}

function overview(asset) {
  const [connection, tone] = sourceStatus(asset);
  updateRegion("stage-name", asset?.mode === "bench" ? "HealthCar EV" : "Vehicle cutaway");
  updateRegion("stage-status", `${dot(tone)} ${connection}`);
  const episodes = assetAlerts(asset).filter((row) => row.lifecycle === "open");
  const activeCount = issues.notifications || !asset || !notifications ? "—" : number(episodes.length, 0);
  updateRegion("overview-advisories", `
    <div class="advisory-count"><strong>${activeCount}</strong><span>Open advisories</span></div>
    <div class="summary-list">${issues.notifications ? empty("History unavailable", issues.notifications)
      : asset ? alertList(episodes.slice(0, 3), true) : empty("Waiting for a source", "Advisories will appear after telemetry arrives.")}</div>`);
  updateRegion("overview-systems", Object.entries(components).map(([id, {title: name}]) => {
    const signal = signalFor(asset, id);
    const warn = activeStatuses.has(signal?.assessment?.status);
    const caption = !signal ? "Waiting for signal" : issues.state ? "Last received"
      : asset.mode === "replay" ? "Historical" : signal.stale ? "Stale reading" : signal.label;
    return `<a class="system-tile" href="#${id}"><div class="tile-top"><span class="component-icon">${icon(id)}</span>${icon("chevron")}</div>
      <h3>${name}</h3><div class="tile-value"><strong>${number(signal?.value, id === "motor" ? 0 : 1)}</strong><span>${escape(signal?.unit)}</span></div>
      <div class="tile-bottom"><span>${dot(warn && !issues.state ? "amber" : signal && !signal.stale && !issues.state && asset.mode !== "replay" ? "blue" : "quiet")} ${escape(caption)}</span>${spark(signal)}</div></a>`;
  }).join(""));
}

function twin(asset) {
  const [connection, tone] = sourceStatus(asset);
  updateRegion("stage-name", asset?.mode === "bench" ? "HealthCar EV" : "Vehicle cutaway");
  updateRegion("stage-status", `${dot(tone)} ${connection}`);
  const component = components[selectedTwin];
  const signal = signalFor(asset, selectedTwin);
  const sampleState = signal && (issues.state ? "Last received" : signal.stale ? "Stale reading" : asset.mode === "replay" ? "Historical replay" : signal.label);
  document.querySelectorAll("[data-action=hotspot]").forEach((button) => button.setAttribute("aria-pressed", button.dataset.component === selectedTwin));
  updateRegion("twin-detail", `<span class="component-icon">${icon(selectedTwin)}</span><h2>${component.title}</h2><p>${component.description}</p>
    ${signal ? `<div class="large-reading">${units(signal.value, signal.unit)}</div><p>${escape(sampleState)}</p>` : empty("No measurement", "This source has not supplied the signal.")}
    ${link(selectedTwin, `Open ${component.title.toLowerCase()} monitoring`, "button primary")}`);
}

function setOptions(id, rows) {
  const selector = $(id);
  const old = selector.value;
  updateRegion(id, selectOptions(rows));
  if (selector.value !== old && rows.some(([key]) => key === old)) selector.value = old;
  selector.disabled = !rows.length;
}

function plotPoints(signal) {
  const all = signal?.history ?? [];
  const window = $("range").value;
  return window === "all" || !all.length ? all : all.filter(([timestamp]) => timestamp >= all.at(-1)[0] - Number(window));
}

function chart(points, signal, asset) {
  const values = points.map((point) => point[1]);
  const maximum = Math.max(...values);
  const minimum = Math.min(...values);
  const average = values.reduce((sum, value) => sum + value, 0) / values.length;
  const yPadding = (maximum - minimum) * .1 || Math.max(Math.abs(minimum) * .02, .1);
  const first = points[0][0];
  const last = points.at(-1)[0];
  const displayMin = minimum - yPadding;
  const displayMax = maximum + yPadding;
  const ySpan = displayMax - displayMin;
  const x = (t) => (t - first) / (last - first || 1) * 800;
  const y = (value) => 200 - (value - displayMin) / ySpan * 200;
  let trace = "";
  points.forEach(([t, value], index) => {
    const gap = index && t - points[index - 1][0] > 60;
    trace += `${index && !gap ? "L" : "M"}${x(t).toFixed(2)} ${y(value).toFixed(2)} `;
  });
  const rows = [...points].reverse().map(([t, value]) => `<tr><td>${time(t, asset.mode)}</td><td>${units(value, signal.unit, 4)}</td></tr>`).join("");
  return `<div class="chart-metrics">
    <div><span>Latest</span><strong>${units(values.at(-1), signal.unit)}</strong></div>
    <div><span>Minimum</span><strong>${units(minimum, signal.unit)}</strong></div>
    <div><span>Maximum</span><strong>${units(maximum, signal.unit)}</strong></div>
    <div><span>Average</span><strong>${units(average, signal.unit)}</strong></div></div>
    <div class="plot-shell"><div class="y-axis">${[1, .75, .5, .25, 0].map((fraction) => `<span>${number(displayMin + ySpan * fraction, 3)}</span>`).join("")}</div>
      <div class="plot-area"><svg viewBox="0 0 800 200" preserveAspectRatio="none" role="img" aria-label="${escape(signal.label)} over time">
        <path class="plot-grid" d="M0 0H800M0 50H800M0 100H800M0 150H800M0 200H800"/>
        <path class="plot-line" d="${trace}"/>
        ${points.map(([t, value]) => `<circle class="plot-point" cx="${x(t)}" cy="${y(value)}" r="5"><title>${time(t, asset.mode)} · ${units(value, signal.unit, 4)}</title></circle>`).join("")}
      </svg><div class="x-axis"><span>${time(first, asset.mode)}</span><span>${time(last, asset.mode)}</span></div></div>
    </div>
    <details id="sample-details"><summary>${points.length} samples · View data table</summary><div class="sample-table"><table><thead><tr><th>Source time</th><th>${escape(signal.label)}</th></tr></thead><tbody>${rows}</tbody></table></div></details>`;
}

function monitor(asset) {
  const signals = asset?.signals.filter((entry) => entry.component === page) || [];
  const preferred = components[page].signal;
  signals.sort((a, b) => Number(b.channel === preferred) - Number(a.channel === preferred));
  setOptions("signal", signals.map((entry) => [entry.channel, entry.label]));
  const signal = signals.find((entry) => entry.channel === $("signal").value);
  const points = plotPoints(signal);
  $("export").disabled = !points.length;
  $("range").disabled = !signal;
  const detailsOpen = $("sample-details")?.open;
  updateRegion("chart", points.length ? chart(points, signal, asset) : asset
    ? empty("No signal history", "The selected source has no measurements for this system.") : dataUnavailable());
  if (detailsOpen && $("sample-details")) $("sample-details").open = true;
  updateRegion("signal-details", signal ? `<div class="detail-item"><h3>Source and freshness</h3>
    <p>${escape(sourceNames[asset.mode])} · ${escape(sourceStatus(asset)[0])} · ${time(signal.source_time, asset.mode)}</p>
    <p>${issues.state ? "Last successful snapshot. Current freshness is unknown." : signal.stale ? "Last received value. The reading is stale." : ""}</p></div>
    <div class="detail-item"><h3>${escape(status(signal.assessment?.status))}</h3><p>${escape(signal.assessment?.comment)}</p>
    ${link("assistant", "Explore the advisory context")}</div>` : empty("No assessment", "Assessment requires received telemetry."));
}

function exportCsv() {
  const asset = currentAsset();
  const signal = asset?.signals.find((entry) => entry.channel === $("signal").value);
  const rows = plotPoints(signal);
  if (!signal || !rows.length) return;
  const quote = (item) => '"' + String(item).replaceAll('"', '""') + '"';
  const alias = /^[=+\-@]/.test(asset.asset) ? "'" + asset.asset : asset.asset;
  const lines = [["asset", "mode", "channel", "unit", "source_time_seconds", "source_clock", "value"],
    ...rows.map(([t, value]) => [alias, asset.mode, signal.channel, signal.unit, t, asset.mode === "replay" ? "elapsed" : "utc_unix", value])];
  const url = URL.createObjectURL(new Blob([lines.map((row) => row.map(quote).join(",")).join("\r\n")], {type: "text/csv;charset=utf-8"}));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `healthcar-${asset.mode}-${signal.channel}.csv`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function prediction(asset) {
  const filter = $("prediction-filter").value;
  const entries = asset?.signals.filter((row) => !filter || row.component === filter) ?? [];
  updateRegion("predictions-data", !asset ? dataUnavailable() : !entries.length ? empty("No predictions for this system", "The active source has not supplied the needed channels.")
    : `<div class="table-scroll"><table><thead><tr><th>Signal</th><th>30 s temperature trend</th><th>30 s shadow regression</th><th>Rolling MAE / persistence</th></tr></thead><tbody>
      ${entries.map((signal) => {
        const model = signal.ml_shadow || {};
        const available = !issues.state && !signal.stale && asset.mode !== "replay";
        return `<tr><th scope="row">${escape(signal.label)}<small>${escape(components[signal.component]?.title)}</small></th>
          <td>${available && signal.forecast ? units(signal.forecast.value, signal.unit, 2) : "—"}</td>
          <td>${available ? model.status === "experimental_forecast" ? units(model.value, signal.unit, 2) : escape(status(model.status)) : "Unavailable"}</td>
          <td>${available && Number.isFinite(model.mae) ? `${units(model.mae, signal.unit, 3)} / ${units(model.baseline_mae, signal.unit, 3)}<small>${number(model.evaluation_count, 0)} recent origins</small>` : "—"}</td></tr>`;
      }).join("")}</tbody></table></div>`);
}

function assistant(asset) {
  document.querySelectorAll("[data-action=ask]").forEach((button) => button.setAttribute("aria-pressed", button.dataset.topic === assistantTopic));
  if (!asset || issues.state) {
    updateRegion("assistant-answer", issues.state ? empty("Telemetry unavailable", "Reconnect to refresh the assistant’s evidence.", "sources") : dataUnavailable());
    return;
  }
  const topic = assistantTopic;
  const evidence = asset.agent_summary?.components || [];
  function signalResponse(signal) {
    const context = signal.agent_context;
    const change = context?.history;
    const model = context?.model;
    return `<article class="answer-item"><h3>${escape(signal.label)} ${badge(status(context?.status))}</h3><p>${escape(context?.recommendation)}</p>
      ${change ? `<p class="secondary">Recent change · ${units(change.change, change.unit, 2)} across ${number(change.elapsed_seconds, 0)} s (${number(change.samples, 0)} samples)</p>` : ""}
      ${Number.isFinite(model?.estimate) ? `<p class="secondary">Shadow estimate in ${number(model.horizon_seconds, 0)} s · ${units(model.estimate, signal.unit, 2)} · Evidence only</p>` : ""}</article>`;
  }
  if (topic === "summary") {
    const advisories = evidence.reduce((sum, item) => sum + item.advisories, 0);
    const summary = evidence.map((item) => `<div><dt>${escape(components[item.component]?.title)}</dt><dd>${item.fresh} fresh / ${item.observed} observed</dd></div>`).join("");
    const active = asset.signals.filter((signal) => activeStatuses.has(signal.assessment?.status));
    updateRegion("assistant-answer", `<h2>What stands out</h2><p>${escape(assetTitle(asset))} · ${escape(sourceNames[asset.mode])} · ${advisories} current rule advisories</p>
      <dl class="facts">${summary}</dl>${active.map(signalResponse).join("")}`);
  } else {
    const signals = asset.signals.filter((signal) => signal.component === topic);
    updateRegion("assistant-answer", signals.length ? `<h2>${components[topic].title} evidence</h2>${signals.map(signalResponse).join("")}`
      : empty("No evidence for this system", "The current source does not supply these measurements."));
  }
}

function alerts(asset) {
  const lifecycle = $("lifecycle").value;
  const component = $("alerts-filter").value;
  const rows = assetAlerts(asset).filter((row) => (!lifecycle || row.lifecycle === lifecycle) && (!component || row.component === component));
  const expanded = [...document.querySelectorAll(".advisory-row details[open]")].map((node) => node.closest("[data-episode]").dataset.episode);
  updateRegion("alerts-data", issues.notifications ? empty("Advisory history unavailable", issues.notifications)
    : !asset ? dataUnavailable() : notifications ? alertList(rows) : empty("Loading advisory history", "Contacting the local HealthCar server."));
  document.querySelectorAll(".advisory-row details").forEach((node) => {
    if (expanded.includes(node.closest("[data-episode]").dataset.episode)) node.open = true;
  });
}

function settings(asset) {
  const available = Boolean(state?.settings_enabled && !issues.state && asset && asset.mode !== "replay");
  $("settings-form").hidden = !available;
  $("settings-unavailable").hidden = available;
  if (!available) {
    updateRegion("settings-unavailable", empty("Settings unavailable", issues.state ? "Reconnect to the API before changing an advisory rule."
      : !asset ? "Select a normalized telemetry source to configure a rule."
      : asset.mode === "replay" ? "Historical replay uses its archived research protocol." : "Public demo: advisory rules are read-only to keep the shared simulation consistent for every visitor."));
    return;
  }
  setOptions("setting-channel", state.settings_catalog.map((item) => [item.channel, `${components[item.component]?.title} · ${item.label}`]));
  const field = state.settings_catalog.find((item) => item.channel === $("setting-channel").value);
  const rule = asset.limits[field.channel] || {};
  const context = `${assetKey(asset)}:${field.channel}:${JSON.stringify(rule)}`;
  if (context === settingContext) return;
  settingContext = context;
  settingRevision += 1;
  updateRegion("settings-fields", field.fields.map((key) => `<label class="control"><span>${({target_min: "Minimum charge target", min: "Minimum", max: "Maximum"})[key]} (${escape(field.unit)})</span>
    <input type="number" step="any" min="${field.minimum}" max="${field.maximum}" name="${key}" value="${rule[key] ?? ""}"></label>`).join(""));
}

async function saveSetting(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const asset = currentAsset();
  if (!asset || issues.state || !state?.settings_enabled) return;
  const formData = new FormData(form);
  const rule = {};
  for (const [key, value] of formData) {
    if (key !== "token" && value !== "") rule[key] = Number(value);
  }
  const output = $("setting-result");
  if (!Object.keys(rule).length) {
    output.textContent = "Enter at least one advisory limit.";
    return;
  }
  const button = $("save-setting");
  const revision = settingRevision;
  button.disabled = true;
  try {
    await api("settings", {
      method: "POST", headers: {"Content-Type": "application/json", Authorization: `Bearer ${formData.get("token")}`},
      body: JSON.stringify({asset: asset.asset, mode: asset.mode, channel: $("setting-channel").value, rule}),
    });
    output.textContent = "Rule saved. Advisory history is evaluated on the next measurement.";
    if (form.isConnected && settingRevision === revision) $("settings-token").value = "";
    await refresh(true);
  } catch (error) {
    output.textContent = `Could not save: ${error.message}`;
  } finally {
    button.disabled = false;
  }
}

function sources(asset) {
  const [connection, tone] = sourceStatus(asset);
  updateRegion("connection-state", `<div class="connection-state"><span class="component-icon">${icon("sources")}</span><div>
    <h2>${escape(connection)}</h2><p>${asset ? `${escape(assetTitle(asset))} · ${sourceNames[asset.mode]} · ${number(asset.count, 0)} received frames`
      : state?.gateway_only ? "Gateway-only session. Awaiting an authorized exporter." : "Connect to the local pilot to load sources."}</p></div>${badge(connection, tone)}</div>`);
  updateRegion("sources-data", state?.assets.length ? [...state.assets].sort((a, b) => assetKey(a).localeCompare(assetKey(b))).map((item) => `
    <article class="source-row"><div><h3>${escape(assetTitle(item))} ${badge(sourceNames[item.mode], item.mode === "bench" ? "blue" : "")}</h3>
    <p>${escape(scenarios[item.asset]?.detail && item.mode === "bench" ? scenarios[item.asset].detail : item.asset)}</p></div>
    <button type="button" data-action="select-source" data-key="${escape(assetKey(item))}" class="button ${assetKey(item) === selected ? "subtle" : "primary"}" ${assetKey(item) === selected ? 'disabled aria-current="true"' : ""}>
      ${assetKey(item) === selected ? "Selected" : "Select source"}</button></article>`).join("") : dataUnavailable());
  updateRegion("pause-feed", `${icon(paused ? "play" : "pause")} ${paused ? "Resume updates" : "Pause updates"}`);
}

function courseEvidence(course) {
  if (!course) return "";
  const counts = course.receipts;
  const complete = course.verified === true;
  const stages = ["event", "decision", "action", "approval_request", "approved_action"];
  return `<h3>Historical MQTT course evidence</h3>
    <p>${escape(course.scope)}</p>
    <p>${escape(complete ? "Verified local course replay" : course.status === "course_prefix_passed" ? "Acceptance evidence incomplete" : course.status || "Run in progress / final summary unavailable")}</p>
    ${counts ? `<p>${stages.map(stage => `${escape(stage)}: ${number(counts[stage] || 0, 0)}`).join(" · ")}</p>` : "<p>Receiver evidence not available yet.</p>"}
    ${complete ? `<p>ACK before replay ended: ${course.live_ack_before_replay_end ? "verified" : "not verified"} · Inference restart parity: ${course.inference_restart_parity ? "verified" : "not verified"} · Delivery retry parity: ${course.delivery_retry_parity ? "verified" : "not verified"}</p>` : ""}
    ${(course.actions || []).length ? `<h3>Agent action proposals</h3><div class="table-scroll"><table><thead><tr><th>Risk / stage</th><th>Recommendation</th><th>Review</th></tr></thead><tbody>${course.actions.map(action => {
      const review = (course.reviews || []).find(row => row.action_id === action.action_id);
      const status = review ? `${review.decision} · ${review.executed ? "simulated execution recorded" : "not executed"}` : action.stage === "approval_request" ? "Pending / no decision recorded" : "Advisory receipt";
      return `<tr><td>${escape(action.risk || "Unknown")} · ${escape(action.stage)}</td><td>${escape(action.message || action.tool || "No message")}${review ? `<small>${escape(review.reason || "")}</small>` : ""}</td><td>${escape(status)}</td></tr>`;
    }).join("")}</tbody></table></div>` : ""}
    ${course.status === "manual_ready" ? `<p><a href="/v3/review/">Open local human review</a> · Manual rehearsal, not automated acceptance.</p>` : "<p>Approval execution in automated acceptance is a test fixture, not a human decision.</p>"}
    <p>Official classroom contract is not verified.</p>
    ${course.run_id ? `<p>Run ID: ${escape(course.run_id)}</p>` : ""}`;
}

function researchDetails() {
  const filter = $("research-filter").value;
  const rows = studies.filter(([, component]) => !filter || component === filter);
  const open = new Set([...document.querySelectorAll(".study[open]")].map((row) => row.dataset.source));
  updateRegion("studies", rows.map(([id, component, source, task, cohort, metrics]) => {
    const run = research?.sources.find((entry) => entry.source === id);
    const stateLabel = issues.research ? "Runtime API unavailable" : run?.status || (research?.enabled ? "Waiting for run output" : "Published evidence · local runtime");
    const samples = run?.recent || [];
    return `<details class="study" data-source="${id}" ${open.has(id) ? "open" : ""}><summary>
      <span class="component-icon">${icon(component)}</span><span><strong>${source}</strong><small>${task}</small></span>
      ${badge(stateLabel, (run?.status === "computed" || (run?.status === "course_prefix_passed" && run?.course?.verified === true)) && !issues.research ? "green" : "")}</summary>
      <div class="study-body"><p>${cohort}</p>
      <div class="table-scroll"><table><thead><tr><th>Held-out metric</th><th>Result</th><th>Comparator / scope</th></tr></thead><tbody>
      ${metrics.map(([metric, value, limit]) => `<tr><th scope="row">${metric}</th><td>${value}</td><td>${limit}</td></tr>`).join("")}</tbody></table></div>
      ${run && !issues.research ? `<h3>Bounded historical run</h3><p>${escape(run.error || "")}</p>
        <p>${number(run.received, 0)} inputs · ${number(run.results, 0)} results · ${number(run.notifications, 0)} model notifications</p>
        ${courseEvidence(run.course)}
        ${samples.length ? `<details><summary>Inspect ${samples.length} recent model results</summary><pre>${escape(JSON.stringify(samples, null, 2))}</pre></details>` : ""}` : ""}
      </div></details>`;
  }).join(""));
}

function paint() {
  const asset = currentAsset();
  syncHeader(asset);
  if (page === "overview") overview(asset);
  else if (page === "twin") twin(asset);
  else if (components[page]) monitor(asset);
  else if (page === "predictions") prediction(asset);
  else if (page === "assistant") assistant(asset);
  else if (page === "alerts") alerts(asset);
  else if (page === "settings") settings(asset);
  else if (page === "sources") sources(asset);
  else if (page === "research") researchDetails();
}

const filters = [["", "All systems"], ...Object.entries(components).map(([key, entry]) => [key, entry.title])];
const scopeNote = (heading, body) => `<div class="scope-note"><span class="component-icon">${icon("research")}</span><div><strong>${heading}</strong><p>${body}</p></div></div>`;

function pageContent(id) {
  if (id === "overview") return `${title("Vehicle overview", "Monitor your electric vehicle’s telemetry and advisories.", sourceControls())}
    <div class="hero-layout">${visual()}<section class="panel advisories-panel">${panelTitle("Advisories", "", icon("alerts"))}<div id="overview-advisories"></div>
    ${link("alerts", "View advisory history", "button subtle full")}</section></div>
    <div class="section-heading"><div><h2>Vehicle systems</h2><p>Latest measurements by component</p></div>${link("sources", "Data sources")}</div>
    <div class="system-tiles" id="overview-systems"></div>`;
  if (id === "twin") return `${title("Digital twin", "Explore the EV cutaway and inspect its five monitored systems.", sourceControls())}
    <div class="hero-layout">${visual(true)}<section class="panel twin-detail" id="twin-detail" aria-live="polite"></section></div>`;
  if (components[id]) return `${title(components[id].title, components[id].description, sourceControls())}
    <section class="panel">${panelTitle("Telemetry history", "Source measurements · up to 60 recent samples")}
    <div class="toolbar">${control("signal", "Signal", [])}${control("range", "Time window", [["all", "All samples"], ["30", "Last 30 seconds"], ["60", "Last minute"], ["120", "Last two minutes"]])}
    <button type="button" id="export" data-action="export" class="button subtle">${icon("download")} Export CSV</button></div><div id="chart"></div></section>
    <section class="panel" id="signal-details"></section>`;
  if (id === "predictions") return `${title("Predictions", "Short-horizon estimates and the evidence behind them.", sourceControls())}
    ${scopeNote("Experimental telemetry forecasts", "The temperature trend can inform configured temperature advisories. Shadow regression is evaluated against last-value persistence and does not trigger advisories. Its recent rolling errors are not independent validation.")}
    <section class="panel">${panelTitle("Forecast availability", "30-second horizon · normalized telemetry", control("prediction-filter", "System", filters))}<div id="predictions-data"></div></section>
    ${link("research", "View held-out historical evidence")}`;
  if (id === "assistant") return `${title("HealthCar AI assistant", "Ask about received measurements, configured rules and recent changes.", sourceControls())}
    <section class="panel assistant-panel">${panelTitle("Explore your telemetry", "Rule-based explanations from the local HealthCar agent.")}
    <div class="prompt-list" aria-label="Questions">
    ${[["summary", "What stands out?"], ...Object.entries(components).map(([key, item]) => [key, `Review ${item.title.toLowerCase()}`])]
      .map(([key, label]) => `<button class="button subtle" type="button" data-action="ask" data-topic="${key}" aria-pressed="false">${label}</button>`).join("")}</div>
    <div class="assistant-answer" id="assistant-answer" aria-live="polite"></div></section>`;
  if (id === "alerts") return `${title("Advisory history", "Review open and resolved rule-based episodes for the selected source.", sourceControls())}
    <section class="panel">${panelTitle("Advisory episodes", "Up to 200 episodes across the local pilot.")}
    <div class="toolbar">${control("lifecycle", "Status", [["", "All statuses"], ["open", "Open"], ["resolved", "Resolved"]])}${control("alerts-filter", "System", filters)}</div>
    <div id="alerts-data"></div></section>`;
  if (id === "settings") return `${title("Vehicle settings", "Set source-specific advisory thresholds and charging preferences.", sourceControls())}
    <section class="panel settings-panel">${panelTitle("Advisory rules", "Settings affect analysis and notifications only.")}
      <div id="settings-unavailable"></div><form id="settings-form" hidden>
        ${control("setting-channel", "Measurement", [])}
        <div class="settings-fields" id="settings-fields"></div>
        <label class="control token-control"><span>Local operator token</span><input id="settings-token" name="token" type="password" autocomplete="off" required></label>
        <p class="secondary">Use the token from the simulation launcher or your authorized gateway session.</p>
        <button type="submit" class="button primary" id="save-setting">Save advisory rule</button>
        <div id="setting-result" role="status"></div>
      </form></section>`;
  if (id === "sources") return `${title("Data sources", "Choose a telemetry source and inspect its connection.")}
    <section class="panel"><div class="connection-top"><div id="connection-state"></div>
    <div class="button-group"><button type="button" class="button subtle" id="pause-feed" data-action="pause"></button>
      <button type="button" class="button primary" data-action="refresh">${icon("refresh")} Refresh connection</button></div></div></section>
    <section class="panel">${panelTitle("Available sources", "Select a simulation scenario or a received exporter stream.")}<div id="sources-data"></div></section>
    ${scopeNote("External telemetry", "Gateway-only mode starts from the launcher and waits for an authorized local exporter. Received labels are source assertions; physical connectivity is unverified.")}
    <a class="text-link" href="${researchBase}iot/VEHICLE_PREFLIGHT.md" target="_blank" rel="noopener">Exporter requirements ${icon("classic")}</a>`;
  return `${title("Original research", "Inspect the source-specific models, held-out results and bounded historical runs.")}
    ${scopeNote("Historical evidence", "Each study uses its own assets, target and validation design. Gateway and synthetic telemetry are kept outside these research models.")}
    <section class="panel">${panelTitle("Run a research experiment", "Open the public BDAPP model workspace. Historical model inference is separate from the synthetic cockpit.")}
    <p><a class="text-link" href="https://healthcar-studio.onrender.com/driver">Battery SoH prediction &amp; baseline comparison ↗</a></p>
    <p><a class="text-link" href="https://healthcar-studio.onrender.com/ml">Source-specific ML experiments ↗</a></p>
    <p><a class="text-link" href="https://healthcar-studio.onrender.com/models">Model registry &amp; validation scope ↗</a></p>
    <p><a class="text-link" href="./drive/#demo">Recorded MQTT course walkthrough ↗</a></p></section>
    <section class="panel">${panelTitle("Research library", "Eight historical feeds across five vehicle systems.", control("research-filter", "System", filters))}
    <div id="studies"></div></section>
    <a class="text-link" href="${researchBase}iot/COURSE_EVALUATION.md" target="_blank" rel="noopener">Published evaluation and provenance ${icon("classic")}</a>`;
}

async function api(endpoint, options = {}) {
  const response = await fetch(`/api/${endpoint}`, {cache: "no-store", signal: AbortSignal.timeout(4500), ...options});
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body.error) message = body.error;
    } catch { /* Keep the HTTP status for non-JSON failures. */ }
    throw new Error(message);
  }
  return response.json();
}

async function refresh(force = false) {
  clearTimeout(pollTimer);
  if (paused && !force) return;
  if (polling) {
    if (force) pollTimer = setTimeout(() => refresh(true), 150);
    return;
  }
  polling = true;
  const endpoints = ["state", "notifications", ...(page === "research" ? ["research"] : [])];
  await Promise.all(endpoints.map(async (endpoint) => {
    try {
      const result = await api(endpoint);
      if (endpoint === "state") {
        if (!Array.isArray(result.assets) || !Array.isArray(result.settings_catalog)) throw new Error("Unexpected telemetry response");
        state = result;
        if (!currentAsset()) {
          const defaultBench = state.assets.find((asset) => asset.mode === "bench" && asset.asset === "bench-healthcar");
          selected = assetKey(defaultBench || state.assets[0]);
        }
      } else if (endpoint === "notifications") {
        if (!Array.isArray(result.notifications)) throw new Error("Unexpected advisory response");
        notifications = result.notifications;
      } else {
        if (!Array.isArray(result.sources)) throw new Error("Unexpected research response");
        research = result;
      }
      delete issues[endpoint];
    } catch (error) {
      issues[endpoint] = error.message || "Connection failed";
    }
  }));
  polling = false;
  paint();
  if (!paused) pollTimer = setTimeout(refresh, 3500);
}

function route(focus = true) {
  const id = location.hash.slice(1);
  if (id === "workspace" && page) return;
  page = Object.hasOwn(titles, id) ? id : "overview";
  document.title = `${titles[page]} · HealthCar`;
  $("workspace").innerHTML = pageContent(page);
  document.querySelectorAll("#navigation a").forEach((anchor) => {
    if (anchor.hash === `#${page}`) anchor.setAttribute("aria-current", "page");
    else anchor.removeAttribute("aria-current");
  });
  settingContext = "";
  $("settings-form")?.addEventListener("submit", saveSetting);
  toggleMenu(false);
  paint();
  if (focus) {
    $("workspace").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
  if (page === "research") refresh(true);
}

function theme(themeName) {
  document.documentElement.dataset.theme = themeName;
  localStorage.setItem("healthcar-v3-theme", themeName);
  const light = themeName === "light";
  $("theme").innerHTML = icon(light ? "moon" : "sun");
  $("theme").setAttribute("aria-label", light ? "Switch to dark mode" : "Switch to light mode");
  $("theme").title = $("theme").getAttribute("aria-label");
  document.querySelector('meta[name="theme-color"]').content = light ? "#f5f7fa" : "#0b1018";
}

function toggleMenu(open) {
  document.body.classList.toggle("menu-open", open);
  $("mobile-scrim").hidden = !open;
  const toggle = $("menu-toggle");
  toggle.setAttribute("aria-expanded", String(open));
  toggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
  toggle.innerHTML = icon(open ? "close" : "menu");
}

function selectSource(key) {
  if (!state?.assets.some((asset) => assetKey(asset) === key)) return;
  selected = key;
  localStorage.setItem("healthcar-v3-source", key);
  if ($("setting-result")) $("setting-result").textContent = "";
  if ($("settings-token")) $("settings-token").value = "";
  paint();
}

$("navigation").innerHTML = groups.map(([group, pages]) => `<div class="nav-group"><div class="nav-heading">${group}</div>
  ${pages.map(([id, label]) => `<a href="#${id}">${icon(id)}<span>${label}</span></a>`).join("")}</div>`).join("");
$("classic").innerHTML = `${icon("classic")} ML experiments (BDAPP)`;
$("classic").href = "https://healthcar-studio.onrender.com/ml";
$("menu-toggle").addEventListener("click", () => toggleMenu(!document.body.classList.contains("menu-open")));
$("mobile-scrim").addEventListener("click", () => toggleMenu(false));
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && document.body.classList.contains("menu-open")) {
    toggleMenu(false);
    $("menu-toggle").focus();
  }
});
$("theme").addEventListener("click", () => theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
document.addEventListener("change", (event) => {
  if (event.target.id === "active-source") selectSource(event.target.value);
  else if (event.target.matches("#signal, #range, #prediction-filter, #lifecycle, #alerts-filter, #setting-channel, #research-filter")) paint();
});
document.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const {action, component, topic, key} = button.dataset;
  if (action === "hotspot") { selectedTwin = component; twin(currentAsset()); }
  else if (action === "ask") { assistantTopic = topic; assistant(currentAsset()); }
  else if (action === "export") exportCsv();
  else if (action === "select-source") selectSource(key);
  else if (action === "refresh") refresh(true);
  else if (action === "pause") {
    paused = !paused;
    if (paused) clearTimeout(pollTimer);
    else refresh();
    paint();
  }
});
window.addEventListener("hashchange", () => route());
theme(localStorage.getItem("healthcar-v3-theme") === "light" ? "light" : "dark");
route(false);
refresh();
