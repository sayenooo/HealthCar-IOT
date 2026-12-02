const el = (id) => document.getElementById(id);
const portable = location.protocol === "file:";
const scenarios = {"bench-healthcar": "Road drive", "bench-fast-charge": "DC fast charge"};
const modeLabels = {bench: "Synthetic telemetry", gateway: "External gateway", replay: "Historical replay"};
const alertTitles = {battery_soc_pct: "Below the charge target", coolant_temp_c: "Coolant temperature needs review", inverter_temp_c: "Inverter temperature needs review"};
const replay = [
  {
    title: "Reading received", heading: "Checking the motor reading",
    detail: "Historical Paderborn measurements stand in for a sensor. The recorded run received 30 inputs.",
    driver: "HealthCar received a lab bearing measurement for analysis."
  },
  {
    title: "Detector and agent", heading: "A bearing signal was flagged",
    detail: "The model flagged 2 results. The contextual agent chose an advisory and proposed simulated inspection requests.",
    driver: "Motor bearing signal flagged in the lab example. A technician can review the recorded result."
  },
  {
    title: "MQTT delivery", heading: "Advisory delivered",
    detail: "The receiver recorded 30 advisory action receipts. A delivery acknowledgement arrived before the replay finished.",
    driver: "HealthCar sent the advisory automatically. The receiver confirmed delivery."
  },
  {
    title: "Human decision", heading: "Simulated inspection reviewed",
    detail: "The operator approved one simulated request and its execution was acknowledged. The other request was rejected and never executed.",
    driver: "The simulated inspection request required an operator’s decision."
  }
];
let step = 0;
let selected = "";
let activeView;
let refreshTimer;
let updateVersion = 0;

function item(list, heading, text) {
  const row = document.createElement("li");
  const label = document.createElement("strong");
  const detail = document.createElement("span");
  label.textContent = heading;
  detail.textContent = text;
  row.append(label, detail);
  list.append(row);
}

function renderReplay() {
  const current = replay[step - 1];
  el("demo-status").textContent = current?.heading ?? "Ready to replay";
  el("demo-explanation").textContent = current?.driver ?? "See how a recorded lab measurement led to a driver advisory and a simulated inspection request.";
  el("demo-level").classList.toggle("warning", step === 2);
  el("records").replaceChildren();
  replay.slice(0, step).forEach((entry) => item(el("records"), entry.title, entry.detail));
  el("progress").textContent = step + " of " + replay.length + " steps";
  el("advance").textContent = ["Start replay", "Show agent decision", "Show delivery", "Show operator decision", "Replay again"][step];
  el("reset").hidden = step === 0 || step === replay.length;
  el("log-empty").hidden = step > 0;
  el("approval-note").hidden = step !== replay.length;
}

function driverMessage(level, heading, detail) {
  el("driver-level").textContent = level;
  el("driver-status").textContent = heading;
  el("driver-explanation").textContent = detail;
  el("driver-level").classList.toggle("warning", level === "ADVISORY");
}

function currentSource(state) {
  const options = state.assets.map((asset) => {
    const key = asset.mode + "/" + asset.asset;
    const label = asset.mode === "bench" ? scenarios[asset.asset] || asset.asset : asset.asset;
    return [key, label + " · " + modeLabels[asset.mode]];
  });
  const selector = el("sources");
  if (JSON.stringify(options) !== selector.dataset.options) {
    selector.replaceChildren(...options.map(([key, label]) => new Option(label, key)));
    selector.dataset.options = JSON.stringify(options);
  }
  if (!options.some(([key]) => key === selected)) {
    const road = options.find(([key]) => key === "bench/bench-healthcar");
    selected = road?.[0] || options[0]?.[0] || "";
  }
  if (selector.value !== selected) selector.value = selected;
  el("source-control").hidden = !options.length;
  return state.assets.find((asset) => asset.mode + "/" + asset.asset === selected);
}

function renderDriving(state, history) {
  const asset = currentSource(state);
  const rows = asset && history ? history.notifications.filter((row) => row.asset === asset.asset && row.mode === asset.mode) : [];
  const charge = asset?.signals.find((signal) => signal.channel === "battery_soc_pct");
  const current = asset && asset.receiving && asset.mode !== "replay" && asset.signals.some((signal) => !signal.stale);
  const signals = asset?.signals || [];
  const open = rows.filter((row) => row.lifecycle === "open" && signals.some((signal) => signal.channel === row.channel && !signal.stale));
  const primary = open.find((row) => row.status !== "target_below") || open[0];
  el("source-label").textContent = asset ? modeLabels[asset.mode] : state.gateway_only ? "Gateway only" : "Synthetic demo";
  el("driver-charge").hidden = !current || !charge || charge.stale;
  if (!el("driver-charge").hidden) el("driver-charge").textContent = "Charge " + Number(charge.value.toFixed(1)) + "%";
  if (!asset) driverMessage("CONNECTION", "Waiting for measurements", "Start a telemetry source to see its status and advisories here.");
  else if (!current) driverMessage("CONNECTION", "No current readings", "Check the selected source. Recent history can still be reviewed below.");
  else if (!history) driverMessage("CONNECTION", "Advisory history unavailable", "Readings are arriving. The local advisory service is currently unavailable.");
  else if (primary) driverMessage("ADVISORY", alertTitles[primary.channel] || "A vehicle reading needs review", primary.evidence?.comment || "Review the advisory history below.");
  else driverMessage("MONITORING", "No current advisories", "The selected source is sending readings. This status describes the configured advisory rules.");
  el("history-state").hidden = Boolean(rows.length);
  el("history-state").textContent = history ? "No advisories recorded for this source." : "Advisory history is unavailable.";
  el("advisories").replaceChildren();
  rows.slice(0, 4).forEach((row) => item(el("advisories"),
    (alertTitles[row.channel] || row.component) + (row.lifecycle === "resolved" ? " · Resolved" : " · Open"),
    row.opening_evidence?.comment || "Recorded advisory"));
}

async function read(endpoint) {
  const response = await fetch(endpoint, {cache: "no-store", signal: AbortSignal.timeout(4000)});
  if (!response.ok) throw new Error("Connection unavailable");
  return response.json();
}

async function refresh() {
  clearTimeout(refreshTimer);
  const version = ++updateVersion;
  const [state, history] = await Promise.allSettled([read("/api/state"), read("/api/notifications")]);
  if (version !== updateVersion || activeView !== "drive") return;
  if (state.status === "fulfilled") renderDriving(state.value, history.status === "fulfilled" ? history.value : null);
  else {
    driverMessage("CONNECTION", "HealthCar is offline", "Start the local server to see current vehicle readings.");
    el("source-label").textContent = "Telemetry unavailable";
    el("source-control").hidden = true;
    el("driver-charge").hidden = true;
    el("advisories").replaceChildren();
    el("history-state").hidden = false;
    el("history-state").textContent = "Advisory history is unavailable.";
  }
  refreshTimer = setTimeout(refresh, 3500);
}


let researchVersion = 0;
let researchTimer;
const researchLabels = {bmw:"BMW pack voltage",nasa:"NASA battery SOH",paderborn:"Paderborn bearing condition",pronostia:"PRONOSTIA vibration",igbt:"NASA IGBT",thermal_grid:"CUPRA Born thermal",charging_grid:"Charging current",session_risk:"Charging session code"};

async function refreshResearch() {
  clearTimeout(researchTimer);
  const version = ++researchVersion;
  const list = el("research-results");
  if (portable) {
    el("research-status").textContent = "Historical runtime requires the local server. The recorded walkthrough above remains available.";
    return;
  }
  try {
    const data = await read("/api/research");
    if (version !== researchVersion || activeView !== "demo") return;
    list.replaceChildren();
    if (!data.enabled) {
      el("research-status").textContent = "No historical runtime configured. Start HealthCar with a dedicated research directory to see computed results.";
    } else if (!data.sources?.length) {
      el("research-status").textContent = "Waiting for historical worker output.";
    } else {
      el("research-status").textContent = "Historical runtime output · separate assets, not live vehicle readings.";
      for (const source of data.sources) {
        const name = researchLabels[source.source] || source.source;
        const counts = Number.isInteger(source.results) ? " · " + source.results + " results · " + source.notifications + " model notification flags" : "";
        item(list, name, String(source.status) + counts);
        const recent = source.alerts?.[0] || source.recent?.[0];
        if (!recent) continue;
        const result = recent.result || {};
        const agent = recent.agent || {};
        const details = [];
        if (result.status) details.push("Result: " + result.status);
        if (result.observation?.value != null) details.push("Observation: " + result.observation.value + " " + (result.observation.unit || ""));
        if (result.decision?.notification === true) details.push("Model notification flag");
        if (agent.action) details.push("Agent: " + String(agent.action).replaceAll("_", " "));
        if (agent.recommendation) details.push(agent.recommendation);
        item(list, "Historical sample " + recent.sequence, details.join(" · ") || "No additional evidence fields available.");
      }
    }
  } catch {
    if (version !== researchVersion || activeView !== "demo") return;
    list.replaceChildren();
    el("research-status").textContent = "Historical runtime unavailable. No model or agent result can be inferred.";
  }
  researchTimer = setTimeout(refreshResearch, 5000);
}

function route() {
  activeView = location.hash === "#demo" || portable ? "demo" : "drive";
  ["drive", "demo"].forEach((name) => {
    el(name).hidden = name !== activeView;
    if (name === activeView) el(name + "-link").setAttribute("aria-current", "page");
    else el(name + "-link").removeAttribute("aria-current");
  });
  if (activeView === "drive") { clearTimeout(researchTimer); ++researchVersion; refresh(); }
  else {
    clearTimeout(refreshTimer);
    ++updateVersion;
    renderReplay();
    refreshResearch();
  }
}

el("research-refresh").addEventListener("click", refreshResearch);
el("sources").addEventListener("change", (event) => { selected = event.target.value; refresh(); });
el("advance").addEventListener("click", () => { step = step === replay.length ? 1 : step + 1; renderReplay(); });
el("reset").addEventListener("click", () => { step = 0; renderReplay(); el("advance").focus(); });
if (portable) {
  el("drive-link").hidden = true;
  document.querySelector(".service-link").hidden = true;
  el("research-refresh").hidden = true;
  el("research-panel").querySelector("footer").hidden = true;
  document.querySelector(".brand").href = "#demo";
}
window.addEventListener("hashchange", route);
route();
