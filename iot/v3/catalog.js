export const paths = {
  overview: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  twin: '<path d="m12 2 9 5v10l-9 5-9-5V7l9-5Zm0 20V12l9-5M3 7l9 5"/>',
  battery: '<rect x="2.5" y="7" width="17" height="10" rx="2"/><path d="M22 10v4M6 12h4m-2-2v4"/>',
  motor: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2"/>',
  inverter: '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M8 13l3-3 2 3 3-3"/>',
  thermal: '<path d="M9 14.7V5a3 3 0 0 1 6 0v9.7a5 5 0 1 1-6 0Zm3-5.7v8"/><circle cx="12" cy="17.5" r="1.5"/>',
  charging: '<path d="m13 2-9 12h7l-1 8 10-12h-7l1-8Z"/>',
  predictions: '<path d="M3 3v18h18M6 15l5-5 4 3 5-7m-4 0h4v4"/>',
  assistant: '<path d="M12 2c.65 6.4 3.6 9.35 10 10-6.4.65-9.35 3.6-10 10C11.35 15.6 8.4 12.65 2 12c6.4-.65 9.35-3.6 10-10Z"/>',
  alerts: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9Zm-8 12a2 2 0 0 0 4 0"/>',
  settings: '<path d="M3 6h18M3 12h18M3 18h18"/><circle cx="8" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
  sources: '<path d="M2 8.6a16 16 0 0 1 20 0M5 12.1a11 11 0 0 1 14 0m-11 3.5a6 6 0 0 1 8 0"/><circle cx="12" cy="19" r="1"/>',
  research: '<path d="M9 3h6m-5 0v7l-6 9a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2l-6-9V3M7.5 15h9"/>',
  classic: '<path d="M13 5h6v6m0-6-9 9M19 14v5H5V5h5"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  chevron: '<path d="m9 6 6 6-6 6"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19m0-14-1.5 1.5m-11 11L5 19"/>',
  moon: '<path d="M20 15A8.5 8.5 0 0 1 9 4a8.5 8.5 0 1 0 11 11Z"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  alert: '<path d="M10.3 4a1.9 1.9 0 0 1 3.4 0l7 13a2 2 0 0 1-1.7 3H5a2 2 0 0 1-1.7-3l7-13ZM12 9v4m0 3v.1"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  download: '<path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2 6m2-12v6h-6"/>',
  pause: '<path d="M9 5v14m6-14v14"/>',
  play: '<path d="m8 4 12 8-12 8V4Z"/>',
};

export const components = {
  battery: { title: "Battery", signal: "battery_soc_pct", x: 56, y: 59, description: "State of charge, pack electrical measurements and reported temperature." },
  motor: { title: "Motor", signal: "motor_rpm", x: 22, y: 65, description: "Speed, temperature and vibration when the source supplies them." },
  inverter: { title: "Inverter", signal: "inverter_temp_c", x: 30, y: 43, description: "Power electronics temperature and DC link voltage." },
  thermal: { title: "Thermal", signal: "coolant_temp_c", x: 13, y: 45, description: "Coolant temperature, recent movement and configured advisories." },
  charging: { title: "Charging", signal: "charging_power_kw", x: 82, y: 38, description: "Charging power and current reported by the selected source." },
};

export const scenarios = {
  "bench-healthcar": { title: "Road drive", detail: "Variable load, a charge target and a coolant advisory." },
  "bench-fast-charge": { title: "DC fast charge", detail: "A stationary charging session with rising state of charge." },
};

export const researchBase = "https://github.com/sayenooo/HealthCar-IOT/blob/95e02407c27950dd91c73ce4c35fce3b0054d04a/";
export const studies = [
  ["bmw", "battery", "BMW i3 field telemetry", "Pack voltage monitoring", "Eight whole-trip rotations · 547 scored windows", [
    ["Voltage MAE", "1.4196 V", "Electrical Ridge 1.1427 V · persistence 1.9993 V"],
    ["Empirical coverage", "93.42%", "No confirmed fault labels"],
  ]],
  ["nasa", "battery", "NASA laboratory cells", "Cycle-ahead capacity-derived SOH", "Four held-out lab cells · separate cycle horizons", [
    ["+1 cycle MAE", "0.4687 pp", "Persistence 0.5660 pp · drift 0.4687 pp"],
    ["+5 cycles MAE", "1.2592 pp", "Persistence 1.5615 pp · drift 1.1436 pp"],
    ["+10 cycles MAE", "1.6464 pp", "Persistence 2.2872 pp · drift 1.5663 pp"],
  ]],
  ["paderborn", "motor", "Paderborn bearings", "Bearing-condition classification", "12 held-out physical bearings · 952 samples", [
    ["Runtime fusion macro F1", "0.6190", "Bearing-balanced · vibration-only branch F1 0.7479"],
    ["Runtime damage recall", "51.66%", "Lab bearing classes"],
  ]],
  ["pronostia", "motor", "PRONOSTIA bearings", "Vibration forecast · 300 s", "Held-out physical bearings", [
    ["Mean-bearing log1p RMS MAE", "0.04732", "Tuned simple baseline 0.04069"],
    ["Empirical coverage", "81.82%", "Continuous vibration target"],
  ]],
  ["igbt", "inverter", "Laboratory IGBT devices", "Collector-emitter on-state voltage", "Four held-out devices", [
    ["Current Vce MAE", "0.1240 V", "Reference 0.1265 V"],
    ["+60 s Vce MAE", "0.1234 V", "Persistence selected in all folds"],
  ]],
  ["thermal_grid", "thermal", "CUPRA Born thermal grid", "Coolant inlet temperature", "Four held-out vehicles · historical operating data", [
    ["10 s monitoring MAE", "0.286 °C", "Persistence 0.292 °C"],
    ["+30 s MAE", "0.366 °C", "Persistence 0.442 °C"],
    ["+60 s MAE", "0.454 °C", "Persistence 0.614 °C"],
    ["+120 s MAE", "0.602 °C", "Persistence 0.914 °C"],
  ]],
  ["charging_grid", "charging", "Controlled charging grid", "Current response · 0.1 s", "Four group-disjoint folds · 238 recordings", [
    ["Macro-trial MAE", "0.1083 A", "Comparator 0.1100 A"],
  ]],
  ["session_risk", "charging", "Public charging sessions", "Technical termination codes · 30 min", "Chronological holdout · 155,841 sessions at 92 previously seen stations", [
    ["Brier score", "0.08010", "Station-history baseline 0.09096"],
    ["ROC-AUC", "0.804", "Average precision 0.456"],
    ["Recall at 0.295", "42.28%", "Target is a technical termination code"],
  ]],
];
