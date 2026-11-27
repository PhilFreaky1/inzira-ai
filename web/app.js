/* INZIRA AI - dashboard logic (vanilla JS, no CDN, works offline). */
(() => {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const BOUNDS = { minLat: -1.975, maxLat: -1.915, minLon: 30.005, maxLon: 30.100 };

  const JUNCTIONS = [
    { id: "J01", name: "Kigali CBD", lat: -1.9441, lon: 30.0619, corridor_heading_deg: 90 },
    { id: "J02", name: "Kacyiru", lat: -1.9380, lon: 30.0660, corridor_heading_deg: 25 },
    { id: "J03", name: "Nyarugenge", lat: -1.9500, lon: 30.0570, corridor_heading_deg: 300 },
    { id: "J04", name: "Gikomero", lat: -1.9310, lon: 30.0740, corridor_heading_deg: 60 },
    { id: "J05", name: "Kayonza Axis", lat: -1.9210, lon: 30.0900, corridor_heading_deg: 70 },
  ];

  const ROADS = [
    [[-1.956, 30.040], [-1.9500, 30.0570], [-1.9441, 30.0619], [-1.9380, 30.0660], [-1.9310, 30.0740], [-1.9250, 30.0860], [-1.9210, 30.0900]],
    [[-1.9441, 30.0619], [-1.9480, 30.0550], [-1.9530, 30.0470], [-1.9580, 30.0400]],
    [[-1.9380, 30.0660], [-1.9360, 30.0560], [-1.9500, 30.0570]],
    [[-1.9310, 30.0740], [-1.9290, 30.0830], [-1.9210, 30.0900]],
  ];

  const WAYPOINTS = [
    [-1.9530, 30.0470], [-1.9500, 30.0520], [-1.9441, 30.0619],
    [-1.9400, 30.0650], [-1.9380, 30.0660], [-1.9310, 30.0740],
    [-1.9250, 30.0860], [-1.9210, 30.0920],
  ];

  const state = {
    units: {}, signals: {}, events: [], violations: [],
    stats: { events_total: 0, violations: 0, green_waves: 0, peak_density: 0 },
    telemetry: { lora_rssi: "-- dBm", siren_db: 42, siren_hz: 620 },
    vehicles: { moto: 12, car: 4, bus: 1, truck: 0 },
    mode: "NORMAL",
    activeNode: "Kigali CBD",
    ambulance: { eta_min: "--", route: "Kayonza Axis → CHUK / King Faisal", node_index: 1 },
    ambulances: [],
    selectedUnit: null,
    watchlist_hits: 0,
    co2: { saved_kg: 0, fuel_l_saved: 0, trees_equivalent: 0 },
    connected: false,
    corridor: "EAST",
    corridorLabel: "Eastern Corridor (Kayonza — Rwamagana — Kigali)",
    corridorNodes: [
      { id: "E5", name: "Kayonza Axis", x: 82, y: 20 },
      { id: "E4", name: "Rwamagana", x: 66, y: 35 },
      { id: "E3", name: "Kacyiru (KFH)", x: 50, y: 50 },
      { id: "E2", name: "Kigali CBD", x: 36, y: 64 },
      { id: "E1", name: "Nyarugenge (CHUK)", x: 22, y: 78 },
    ],
    hospital: "CHUK / King Faisal Hospital",
    erGate: "Gate B",
    erSync: null,
    ussd: null,
    verification: [],
    lastViolation: null,
    speed: 65,
    rainMode: false,
    solarPct: 96,
    aqi: 38,
    timeSavedMin: 0,
    fuelSavedL: 0,
  };

  // Accept every alias used by our camera, gateway, and the FastAPI contract.
  function greenValue(event) {
    if (!event) return 15;
    for (const key of ["green_seconds", "green_time", "duration"]) {
      if (event[key] !== undefined && event[key] !== null) return Number(event[key]);
    }
    return 15;
  }

  const el = (id) => document.getElementById(id);

  // ---- label collision avoidance (Nyarugenge / 65km/h used to overlap) ----
  let staticLabelRects = [];
  let placedLabels = [];
  let occupiedRects = []; // signal / ambulance / violation markers

  function labelRect(x, y, text) {
    const width = Math.max(24, String(text).length * 6.2 + 8);
    return { l: x, t: y - 12, r: x + width, b: y + 4 };
  }

  function markerRect(x, y, r) {
    return { l: x - r, t: y - r, r: x + r, b: y + r };
  }

  function hits(a, b) {
    return !(a.r < b.l || b.r < a.l || a.b < b.t || b.b < a.t);
  }

  function isFree(rect) {
    return !placedLabels.concat(occupiedRects).some((other) => hits(rect, other));
  }

  function addLabel(parent, x, y, text, cls, extra = {}) {
    const width = Math.max(24, String(text).length * 6.2 + 8);
    const candidates = [
      [x, y], [x, y + 22], [x - width - 10, y], [x - width - 10, y + 22],
      [x, y - 22], [x, y + 44], [x - width - 10, y + 44],
      [x, y + 66], [x - width - 10, y - 22], [x, y + 88],
    ];
    for (const [cx, cy] of candidates) {
      const rect = labelRect(cx, cy, text);
      if (isFree(rect)) {
        placedLabels.push(rect);
        parent.appendChild(svg("text", { ...extra, x: cx, y: cy, class: cls }, text));
        return;
      }
    }
    // Last resort: drop the label rather than print it on top of a marker.
  }

  function project(lat, lon) {
    return {
      x: ((lon - BOUNDS.minLon) / (BOUNDS.maxLon - BOUNDS.minLon)) * 1000,
      y: ((BOUNDS.maxLat - lat) / (BOUNDS.maxLat - BOUNDS.minLat)) * 700,
    };
  }

  function svg(tag, attrs = {}, text = "") {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
    if (text) node.textContent = text;
    return node;
  }

  function bearing(a, b) {
    const toRad = (d) => (d * Math.PI) / 180;
    const y = Math.sin(toRad(b[1] - a[1])) * Math.cos(toRad(b[0]));
    const x = Math.cos(toRad(a[0])) * Math.sin(toRad(b[0])) -
      Math.sin(toRad(a[0])) * Math.cos(toRad(b[0])) * Math.cos(toRad(b[1] - a[1]));
    return (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
  }

  function junction(id) { return JUNCTIONS.find((j) => j.id === id) || JUNCTIONS[0]; }

  function renderTriage() {
    const list = el("triageList");
    const rows = state.ambulances || [];
    const selected = state.selectedUnit || (rows[0] && rows[0].id);
    list.replaceChildren();
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "triage-empty";
      empty.textContent = "Nta unit ikora — teganya simisiyon.";
      list.appendChild(empty);
    }
    for (const row of rows) {
      const card = document.createElement("div");
      card.className = "triage-row" + (row.id === selected ? " selected" : "");
      const unit = document.createElement("div");
      unit.className = "unit";
      unit.textContent = `${row.id} `;
      const badge = document.createElement("small");
      badge.textContent = `P${row.priority ?? 1} · ${row.severity || "standard"}`;
      unit.appendChild(badge);
      const eta = document.createElement("div");
      eta.className = "eta";
      eta.textContent = `ETA ${row.eta_min ?? "--"} min`;
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = `${row.node || "Kigali CBD"} → ${row.destination || "CHUK / King Faisal"} · ${row.speed || 0} km/h`;
      card.append(unit, eta, meta);
      list.appendChild(card);
    }
    el("triage-selected").textContent = selected ? "Selected: " + selected : "—";
  }

  // National corridor spine: works for EAST / NORTH / SOUTH without a GIS map.
  function renderCorridor() {
    const target = el("corridorMap");
    if (!target) return;
    target.replaceChildren();
    const nodes = state.corridorNodes || [];
    if (!nodes.length) return;
    const ambIdx = state.ambulance.node_index != null ? state.ambulance.node_index : 0;
    const wave = state.mode !== "NORMAL";
    const pts = nodes.map((n) => `${n.x * 10},${n.y * 3}`).join(" ");
    target.appendChild(svg("polyline", {
      points: pts, fill: "none", stroke: wave ? "#35e08a" : "#28405c",
      "stroke-width": 5, "stroke-linecap": "round", "stroke-linejoin": "round",
      opacity: wave ? 0.85 : 1,
    }));
    nodes.forEach((n, i) => {
      const green = wave && i <= ambIdx;
      target.appendChild(svg("circle", {
        cx: n.x * 10, cy: n.y * 3, r: green ? 7 : 5,
        fill: green ? "#35e08a" : "#ffc857", stroke: "#07111c", "stroke-width": 3,
      }));
      target.appendChild(svg("text", {
        x: n.x * 10 + 12, y: n.y * 3 - 8, class: "corridor-label",
      }, n.name || `Node ${i + 1}`));
      if (i === ambIdx) {
        target.appendChild(svg("text", {
          x: n.x * 10 + 12, y: n.y * 3 + 14, class: "corridor-label amb",
        }, `🚑 ${state.ambulance.id || "AMB_01"} · ${state.ambulance.eta_min ?? "--"} min`));
      }
      const hit = state.lastViolation && state.lastViolation.node_index === i;
      if (hit) {
        target.appendChild(svg("text", {
          x: n.x * 10 + 12, y: n.y * 3 + 30, class: "corridor-label", fill: "#ff5b6b",
        }, `${state.lastViolation.stolen ? "🚨 " : ""}${state.lastViolation.plate || "PLATE"}`));
      }
    });
    const er = el("erBanner");
    if (er) {
      if (state.erSync) {
        er.hidden = false;
        er.textContent = `🏥 ${state.erSync.hospital} · ${state.erSync.message} · ${state.erSync.sent ? "webhook OK" : "dashboard local"}`;
      } else {
        er.hidden = true;
      }
    }
  }

  function renderVerification() {
    const box = el("verifyResult");
    if (!box) return;
    const records = state.verification || [];
    if (!records.length) {
      box.textContent = "Andika pulaki cyangwa verification code kugira ngo ubone ibimenyetso.";
      return;
    }
    box.replaceChildren();
    for (const rec of records) {
      const row = document.createElement("div");
      row.className = "rec";
      row.textContent = `${rec.ref_code} · ${rec.plate} · ${rec.location} · ${rec.time_str} · ${rec.offense} · ${rec.fine_rwf} RWF`
        + (rec.evidence && rec.evidence.snapshot_id ? ` · ${rec.evidence.snapshot_id}` : "");
      box.appendChild(row);
    }
  }

  // ---------------------------------------------------------------- map ---
  function initMap() {
    const roads = el("roads");
    if (!roads || !el("labels")) return; // real Leaflet map replaced the schematic SVG
    for (const road of ROADS) {
      const points = road.map(([lat, lon]) => { const p = project(lat, lon); return `${p.x},${p.y}`; }).join(" ");
      roads.appendChild(svg("polyline", { points, class: "road-casing", "stroke-width": 15 }));
      roads.appendChild(svg("polyline", { points, class: "road-core", "stroke-width": 6 }));
    }
    placedLabels = [];
    occupiedRects = [];
    const labels = el("labels");
    addLabel(labels, 40, 45, "RWANDA / KIGALI", "map-label", { "font-size": 20 });
    addLabel(labels, 40, 68, "Emergency corridor · simulation", "map-label", { "font-size": 12 });
    for (const j of JUNCTIONS) {
      const p = project(j.lat, j.lon);
      addLabel(labels, p.x + 14, p.y - 12, j.name, "map-label");
    }
    staticLabelRects = placedLabels.slice();
  }

  function render() {
    const corridor = el("corridor"); const signals = el("signals");
    const units = el("units"); const violations = el("violations");
    const schematic = !!(corridor && signals && units && violations);
    if (schematic) {
      corridor.replaceChildren(); signals.replaceChildren(); units.replaceChildren(); violations.replaceChildren();
      placedLabels = staticLabelRects.slice();
      occupiedRects = [];
    }

    if (schematic) for (const [id, sig] of Object.entries(state.signals)) {
      const mapId = sig.j_id || id;
      if (!JUNCTIONS.some((j) => j.id === mapId)) continue;
      const j = junction(mapId); const p = project(j.lat, j.lon);
      const active = sig.state === "GREEN_WAVE";
      const color = active ? "#35e08a" : sig.state === "RED" ? "#ff5b6b" : sig.state === "GREEN" ? "#35e08a" : "#ffc857";
      if (active) {
        signals.appendChild(svg("circle", { cx: p.x, cy: p.y, r: 16, fill: "none", stroke: color, "stroke-width": 3, class: "pulse" }));
        const unit = state.units[sig.unit_id];
        if (unit) {
          const up = project(unit.lat, unit.lon);
          corridor.appendChild(svg("line", { x1: up.x, y1: up.y, x2: p.x, y2: p.y, class: "corridor-line" }));
        }
      }
      occupiedRects.push(markerRect(p.x, p.y, 12));
      signals.appendChild(svg("circle", { cx: p.x, cy: p.y, r: 9, fill: color, stroke: "#07111c", "stroke-width": 3, filter: active ? "url(#glow)" : "" }));
      // NORMAL is already implied by the junction name; only label exceptions.
      if (active || sig.state === "RED") {
        addLabel(signals, p.x + 14, p.y + 17, active ? "GREEN WAVE" : sig.state, "signal-label");
      }
    }

    if (schematic) for (const unit of Object.values(state.units)) {
      const p = project(unit.lat, unit.lon);
      const color = unit.emergency ? "#5bb8ff" : "#43e2d0";
      occupiedRects.push(markerRect(p.x, p.y, 14));
      const g = svg("g", { transform: `translate(${p.x} ${p.y})` });
      g.appendChild(svg("circle", { r: 12, fill: color, opacity: 0.18, class: unit.emergency ? "pulse" : "" }));
      g.appendChild(svg("circle", { r: 7, fill: color, stroke: "#07111c", "stroke-width": 2 }));
      g.appendChild(svg("path", { d: "M -3 0 H 3 M 0 -3 V 3", stroke: "#07111c", "stroke-width": 1.6 }));
      units.appendChild(g);
      addLabel(units, p.x + 12, p.y - 10,
        `${unit.id} · ${Math.round(unit.speed || 0)} km/h`, "unit-label");
    }

    if (schematic) for (const v of state.violations.slice(0, 3)) {
      if (v.lat == null || v.lon == null) continue;
      const p = project(v.lat, v.lon);
      occupiedRects.push(markerRect(p.x, p.y, 10));
      const g = svg("g", { transform: `translate(${p.x} ${p.y})`, class: "violation-mark" });
      g.appendChild(svg("path", { d: "M -8 -8 L 8 8 M 8 -8 L -8 8", stroke: "#ff5b6b", "stroke-width": 3 }));
      violations.appendChild(g);
      addLabel(violations, p.x + 12, p.y + 4, v.plate || "PLATE", "unit-label", { fill: "#ff9aa5" });
    }

    const lastDensity = state.events.find((e) => e.type === "density");
    const waveActive = Object.values(state.signals).some((s) => s.state === "GREEN_WAVE");
    el("stat-density").textContent = Number(
      lastDensity ? lastDensity.density : state.stats.peak_density || 0
    ).toFixed(1);
    el("stat-green").textContent = waveActive ? "LOCKED" : `${greenValue(lastDensity)}s`;
    el("stat-waves").textContent = state.stats.green_waves || 0;
    el("stat-violations").textContent = state.stats.violations || 0;
    const co2Kg = Number((state.co2 && state.co2.saved_kg) || 0).toFixed(2);
    el("stat-co2").textContent = `${co2Kg} kg`;
    el("event-count").textContent = state.events.length;

    // Vision breakdown + acoustic/LoRa telemetry + hospital routing.
    el("vMoto").textContent = state.vehicles.moto;
    el("vCar").textContent = state.vehicles.car;
    el("vBus").textContent = state.vehicles.bus;
    el("vTruck").textContent = state.vehicles.truck;
    el("sirenDb").textContent = `${state.telemetry.siren_db} dB / ${state.telemetry.siren_hz} Hz`;
    el("co2Saved").textContent = `${co2Kg} kg`;
    el("fuelBadge").textContent = `${Number(state.fuelSavedL || 0).toFixed(2)} L`;
    el("timeBadge").textContent = `${state.timeSavedMin || 0} min`;
    el("watchHits").textContent = state.watchlist_hits || 0;
    el("solarBadge").textContent = `🔋 ${state.solarPct}%`;
    el("aqiBadge").textContent = `🌿 AQI ${state.aqi}${state.rainMode ? " · 🌧️" : ""}`;
    el("radioBadge").textContent = `📡 LoRa: ${state.telemetry.lora_rssi} · 🔊 ${state.telemetry.siren_db} dB`;
    el("routeInfo").textContent = `${state.ambulance.id || "AMB_01"} · ${state.corridorLabel} → ${state.hospital} · ETA ${state.ambulance.eta_min ?? "--"} min`;
    el("speedInfo").textContent = `${state.ambulance.speed || state.speed} km/h`;
    el("activeNode").textContent = state.activeNode || "Kayonza Axis";
    el("corrTitle").textContent = state.corridorLabel;
    el("hospTxt").textContent = `${state.hospital} · ${state.erGate}`;
    el("etaTxt").textContent = `${state.ambulance.eta_min ?? "--"} min`;
    el("savedTxt").textContent = `${state.timeSavedMin || 0} min`;
    if (el("corridorSel") && el("corridorSel").value !== state.corridor) {
      el("corridorSel").value = state.corridor;
    }
    if (state.ussd && state.ussd.response) {
      el("ussdResponse").textContent = state.ussd.response.replace(/\n/g, " · ");
    }
    renderVerification();
    renderTriage();
    renderCorridor();
    syncRealMap();
    const modeBadge = el("modeBadge");
    modeBadge.textContent = state.mode === "SIREN_BACKUP" ? "SIREN BACKUP"
      : state.mode === "EMERGENCY" ? "EMERGENCY" : "NORMAL AI";
    modeBadge.style.color = state.mode === "NORMAL" ? "var(--green)" : "var(--amber)";
    modeBadge.style.background = state.mode === "NORMAL" ? "rgba(53,224,138,.12)" : "rgba(255,200,87,.12)";

    const feed = el("feed");
    feed.replaceChildren();
    if (!state.events.length) {
      const li = document.createElement("li"); li.className = "empty";
      li.textContent = "Nta makuru yete... aratangira vuba."; feed.appendChild(li);
    }
    for (const e of state.events.slice(0, 9)) {
      const li = document.createElement("li");
      const time = document.createElement("time");
      const d = new Date((Number(e.ts) || Date.now() / 1000) * 1000);
      time.textContent = d.toLocaleTimeString();
      const body = document.createElement("div");
      const kind = document.createElement("div");
      kind.className = `kind ${kindClass(e)}`;
      kind.textContent = e.type.replace("_", " ");
      const msg = document.createElement("div");
      msg.className = "msg"; msg.textContent = describe(e);
      body.append(kind, msg); li.append(time, body); feed.appendChild(li);
    }
  }

  function kindClass(e) {
    if (e.type === "green_wave" || e.type === "signal_release") return "wave";
    if (e.type === "violation" || e.type === "stolen_alert") return "violation";
    if (e.type === "unit") return "unit";
    if (e.type === "density") return "density";
    if (e.type === "siren" || e.type === "telemetry" || e.type === "voice_alert") return "siren";
    if (e.type === "hospital_sync" || e.type === "ussd" || e.type === "corridor_switch") return "wave";
    if (e.type === "verification" || e.type === "appeal" || e.type === "road_hazard") return "violation";
    if (e.type === "rain_mode") return "density";
    return "";
  }

  function describe(e) {
    switch (e.type) {
      case "unit":
        return `${e.id} · ${Math.round(e.speed || 0)} km/h · ${e.emergency ? "ubutabazi" : "isanzwe"}`;
      case "green_wave":
        return `${e.junction_name || e.junction}: yafunguye inzira kuri ${e.unit_id || "ambulance"} (${Math.round(e.distance_m || 0)} m)`;
      case "signal_release":
        return `${e.junction_name || e.junction}: gusubira mu cyiciro gisanzwe`;
      case "violation":
        if (e.kind === "stolen_plate" || e.watchlist_match) {
          return `🚓 STOLEN WATCHLIST · plate [${e.plate || "?"}] → ${e.officer_notified || "RNP Dispatch"}`;
        }
        return `${e.message || "Ibyabaye"} · plate [${e.plate || "?"}] → ${e.officer_notified || "RNP Dispatch"}`;
      case "stolen_alert":
        return e.message || "Stolen plate alert sent to RNP Dispatch";
      case "density": {
        const name = e.junction_name || junction(e.junction || "J01").name;
        const action = e.command || e.action || "NORMAL";
        return `PCU ${Number(e.density || 0).toFixed(1)} → ${name} allocated ${greenValue(e)}s Green (${action})`;
      }
      case "command":
        return e.message || e.action || "SYSTEM";
      case "telemetry":
        return `LoRa RSSI ${e.lora_rssi || state.telemetry.lora_rssi} · siren ${e.siren_db ?? "?"} dB / ${e.siren_hz ?? "?"} Hz`;
      case "voice_alert":
        return `${e.text || ""} (${e.channel || "voice"})`;
      case "siren":
        return `Audio siren AI backup: ${e.message || "byatangiye"}`;
      case "hospital_sync":
        return `🏥 ${e.hospital || "ER"}: ${e.message || "Trauma Unit arriving"} (${e.sent ? "webhook" : "local dashboard"})`;
      case "ussd":
        return `${e.message || "USSD *801#"} ${e.response ? `· ${String(e.response).split("\n")[0]}` : ""}`;
      case "corridor_switch":
        return e.message || "Corridor yahinduwe";
      case "verification":
      case "appeal":
      case "rain_mode":
      case "road_hazard":
        return e.message || e.type.replace("_", " ");
      case "snapshot":
        return "State yose yageze kuri dashboard";
      default:
        return JSON.stringify(e).slice(0, 110);
    }
  }

  // --------------------------------------------------------------- state ---
  function applyEvent(event) {
    if (!event) return;
    const e = { ...event, ts: event.ts || Date.now() / 1000 };
    if (e.type === "snapshot") {
      const s = e.state || {};
      state.units = s.units || {};
      state.signals = s.signals || {};
      state.events = s.events || [];
      state.stats = s.stats || state.stats;
      state.telemetry = s.telemetry || state.telemetry;
      state.vehicles = s.vehicles || state.vehicles;
      state.violations = (s.events || []).filter((x) => x.type === "violation");
      state.corridor = s.corridor || state.corridor;
      state.corridorNodes = s.nodes || state.corridorNodes;
      state.erSync = s.er_sync || state.erSync;
      state.rainMode = !!s.rain_mode;
      state.timeSavedMin = s.time_saved_min != null ? s.time_saved_min : state.timeSavedMin;
    } else if (e.type === "status") {
      // FastAPI-compatible /api/status payload — hydrate without adding a log line.
      const s = e.status || {};
      state.mode = s.mode || state.mode;
      state.activeNode = s.active_node || state.activeNode;
      state.ambulance = { ...state.ambulance, ...(s.ambulance || {}) };
      state.ambulances = s.ambulances || state.ambulances;
      state.selectedUnit = s.selected_unit || state.selectedUnit;
      state.watchlist_hits = s.watchlist_hits != null ? s.watchlist_hits : state.watchlist_hits;
      if (s.co2) state.co2 = s.co2;
      state.vehicles = s.vehicles || state.vehicles;
      state.telemetry = {
        ...state.telemetry,
        ...(s.lora_rssi ? { lora_rssi: s.lora_rssi } : {}),
        ...(s.siren_db != null ? { siren_db: s.siren_db } : {}),
        ...(s.siren_hz != null ? { siren_hz: s.siren_hz } : {}),
      };
      state.corridor = s.corridor || state.corridor;
      state.corridorLabel = s.corridor_label || state.corridorLabel;
      state.corridorNodes = s.nodes || state.corridorNodes;
      state.hospital = s.hospital_target || state.hospital;
      state.erGate = s.er_gate || state.erGate;
      state.erSync = s.er_sync || state.erSync;
      state.ussd = s.ussd || state.ussd;
      state.verification = s.verification || state.verification;
      state.lastViolation = s.last_violation || state.lastViolation;
      state.speed = s.speed != null ? s.speed : state.speed;
      state.rainMode = !!s.rain_mode;
      state.solarPct = s.solar_pct != null ? s.solar_pct : state.solarPct;
      state.aqi = s.aqi != null ? s.aqi : state.aqi;
      state.timeSavedMin = s.time_saved_min != null ? s.time_saved_min : state.timeSavedMin;
      state.fuelSavedL = (s.co2 && s.co2.fuel_l_saved) != null
        ? s.co2.fuel_l_saved : state.fuelSavedL;
      render();
      return;
    } else {
      if (e.type === "unit" || e.type === "emergency_unit") {
        state.units[e.id || "UNIT"] = { ...e, emergency: Boolean(e.emergency) };
      }
      if (e.type === "green_wave") {
        state.signals[e.junction] = {
          ...(state.signals[e.junction] || {}), id: e.junction,
          state: "GREEN_WAVE", unit_id: e.unit_id, distance_m: e.distance_m, green_seconds: 999,
        };
      }
      if (e.type === "signal_release") {
        state.signals[e.junction] = {
          ...(state.signals[e.junction] || {}), id: e.junction, state: "NORMAL",
          unit_id: null, green_seconds: 15,
        };
      }
      if (e.type === "telemetry") {
        state.telemetry = {
          ...state.telemetry,
          ...(e.lora_rssi ? { lora_rssi: e.lora_rssi } : {}),
          ...(e.siren_db != null ? { siren_db: e.siren_db } : {}),
          ...(e.siren_hz != null ? { siren_hz: e.siren_hz } : {}),
        };
      }
      if (e.type === "siren") {
        state.telemetry.siren_db = e.siren_db != null ? e.siren_db : 102;
        state.telemetry.siren_hz = e.siren_hz != null ? e.siren_hz : 920;
        state.mode = "SIREN_BACKUP";
      }
      if (e.type === "green_wave") state.mode = "EMERGENCY";
      if (e.type === "signal_release") state.mode = "NORMAL";
      if (e.type === "command" && (e.action === "reset" || e.action === "normal")) {
        state.mode = "NORMAL";
        state.telemetry.siren_db = 41;
      }
      if (e.type === "density" && e.vehicles) state.vehicles = e.vehicles;
      if (e.type === "hospital_sync") {
        state.erSync = {
          hospital: e.hospital, gate: e.gate, eta_min: e.eta_min,
          message: e.message, sent: e.sent,
        };
      }
      if (e.type === "ussd") state.ussd = { response: e.response, message: e.message };
      if (e.type === "corridor_switch") state.corridor = e.corridor || state.corridor;
      if (e.type === "verification" || e.type === "appeal") {
        if (e.records) state.verification = e.records;
      }
      if (e.type === "rain_mode") state.rainMode = /ON/.test(e.message || "");
      if (e.type === "violation") state.violations.unshift(e);
      state.events.unshift(e);
      state.events = state.events.slice(0, 60);
      state.stats.events_total = (state.stats.events_total || 0) + 1;
      if (e.type === "violation") state.stats.violations = (state.stats.violations || 0) + 1;
      if (e.type === "violation" && (e.kind === "stolen_plate" || e.watchlist_match)) {
        state.watchlist_hits = (state.watchlist_hits || 0) + 1;
      }
      if (e.type === "green_wave") state.stats.green_waves = (state.stats.green_waves || 0) + 1;
      if (e.type === "density") state.stats.peak_density = Math.max(state.stats.peak_density || 0, Number(e.density) || 0);
    }
    render();
  }

  function emit(event) {
    event.ts = event.ts || Date.now() / 1000;
    if (state.connected && window.inziraAuth) {
      window.inziraAuth.post("/api/event", event).catch(() => applyEvent(event));
    } else {
      applyEvent(event);
    }
  }

  function speakRw(text) {
    const toggle = el("voiceToggle");
    if (!toggle || !toggle.checked || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = "rw-RW";
      utterance.rate = 0.95;
      window.speechSynthesis.speak(utterance);
    } catch (_) { /* voice is optional */ }
  }

  async function sendCmd(action, fallbackEvent, extra = {}) {
    if (state.connected && window.inziraAuth) {
      try {
        const response = await window.inziraAuth.post("/api/trigger", {
          action, corridor: state.corridor, ...extra,
        });
        applyEvent({ type: "status", status: response });
        return;
      } catch (_) { /* fall back to local simulation */ }
    }
    applyEvent(fallbackEvent);
  }

  async function sendUssd(text) {
    const code = (text || "").trim() || "*801#";
    if (state.connected && window.inziraAuth) {
      try {
        const data = await window.inziraAuth.post("/api/ussd", {
          text: code, msisdn: "demo-kabuhariwe",
        });
        applyEvent({ type: "status", status: data.status || {} });
        el("ussdResponse").textContent = (data.response || "END").replace(/\n/g, " · ");
        speakRw("USSD yakiriwe. Inzira y'ubutabazi yafunguwe, hospital yamenyeshejwe.");
        return data;
      } catch (_) { /* fall back to local demo */ }
    }
    el("ussdResponse").textContent = code === "*801#"
      ? "CON INZIRA AI · 1=Kayonza 2=Musanze 3=Huye 9=Road hazard"
      : `END ${code}: Green Wave yatangiye (offline demo)`;
    return null;
  }

  async function verifyPlate() {
    const value = el("verifyPlate").value.trim();
    if (!value) return;
    if (state.connected) {
      try {
        const query = /^IRM-/i.test(value) ? `ref=${encodeURIComponent(value)}` : `plate=${encodeURIComponent(value)}`;
        const response = await fetch(`/api/verify?${query}`);
        const data = await response.json();
        state.verification = data.records || [];
        renderVerification();
        return;
      } catch (_) { /* keep local message */ }
    }
    el("verifyResult").textContent = "Verification isaba server (harimo /verify portal).";
  }

  function setConnection(online, label) {
    state.connected = online;
    el("connection").classList.toggle("online", online);
    el("connection-text").textContent = label;
    el("map-mode").textContent = online ? "LIVE" : "SIMULATION";
  }

  // ------------------------------------------------------- real map / GPS ---
  const FALLBACK_ROUTE = [
    [30.0900, -1.9210], [30.0950, -1.9450], [30.0660, -1.9380],
    [30.0619, -1.9441], [30.0570, -1.9500],
  ];
  let realMap = null;
  let realMapApi = "";
  let realRoute = null;
  let rwandaLayer = null;
  let countryView = false;
  const RWANDA_VIEW_BOUNDS = [[-2.92, 28.84], [-1.05, 30.90]];
  const realMarkers = {};

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      if (document.querySelector('script[data-map-lib="' + src + '"]')) return resolve();
      const script = document.createElement("script");
      script.src = src;
      script.async = true;
      script.setAttribute("data-map-lib", src);
      script.onload = resolve;
      script.onerror = () => reject(new Error("map library blocked"));
      document.head.appendChild(script);
    });
  }

  function loadStyle(href) {
    return new Promise((resolve) => {
      if (document.querySelector('link[rel="stylesheet"][href="' + href + '"]')) return resolve();
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = href;
      link.onload = resolve;
      link.onerror = resolve; // cosmetic CSS is optional
      document.head.appendChild(link);
    });
  }

  function routeCoords() {
    const nodes = state.corridorNodes || [];
    const points = nodes
      .filter((node) => node && node.lat != null && node.lon != null)
      .map((node) => [Number(node.lon), Number(node.lat)]);
    return points.length >= 2 ? points : FALLBACK_ROUTE;
  }

  function corridorGeoJson() {
    return {
      type: "Feature", properties: {},
      geometry: { type: "LineString", coordinates: routeCoords() },
    };
  }

  function updateMapViewButton() {
    const button = el("btn-map-view");
    if (!button) return;
    button.textContent = countryView ? "🚑 Corridor view" : "🇷🇼 Rwanda view";
    button.setAttribute("aria-pressed", countryView ? "true" : "false");
    button.title = countryView
      ? "Zoom back to the Kayonza — Kigali corridor"
      : "Show the whole country of Rwanda";
  }

  function fitRoute() {
    countryView = false;
    updateMapViewButton();
    const points = routeCoords();
    if (realMapApi === "leaflet" && realMap && window.L) {
      realMap.fitBounds(window.L.latLngBounds(points.map(([lng, lat]) => [lat, lng])), {
        padding: [45, 45],
      });
    } else if (realMapApi === "mapbox" && realMap && realMap.fitBounds) {
      const lngs = points.map((p) => p[0]);
      const lats = points.map((p) => p[1]);
      realMap.fitBounds(
        [[Math.min(...lngs), Math.min(...lats)], [Math.max(...lngs), Math.max(...lats)]],
        { padding: 45, duration: 0 }
      );
    } else if (realMapApi === "google" && realMap && window.google) {
      const bounds = new window.google.maps.LatLngBounds();
      points.forEach(([lng, lat]) => bounds.extend({ lat, lng }));
      realMap.fitBounds(bounds);
    }
  }

  // Show the whole country first: the real map of Rwanda, with the corridor
  // drawn inside it. The Corridor button zooms back to the operational view.
  function fitRwanda() {
    countryView = true;
    updateMapViewButton();
    if (realMapApi === "leaflet" && realMap && window.L) {
      const bounds = rwandaLayer && rwandaLayer.getBounds
        ? rwandaLayer.getBounds()
        : window.L.latLngBounds(RWANDA_VIEW_BOUNDS);
      realMap.fitBounds(bounds, { padding: [28, 28] });
    } else if (realMapApi === "mapbox" && realMap && realMap.fitBounds) {
      realMap.fitBounds([[28.84, -2.92], [30.90, -1.05]], { padding: 45, duration: 0 });
    } else if (realMapApi === "google" && realMap && window.google) {
      const bounds = new window.google.maps.LatLngBounds();
      RWANDA_VIEW_BOUNDS.forEach(([lat, lng]) => bounds.extend({ lat, lng }));
      realMap.fitBounds(bounds);
    }
  }

  function syncRealMap() {
    if (!realMap || !realMapApi) return;
    const points = routeCoords();
    const color = state.mode === "NORMAL" ? "#43e2d0" : "#35e08a";
    if (realMapApi === "leaflet" && realRoute && window.L) {
      realRoute.setLatLngs(points.map(([lng, lat]) => [lat, lng]));
      realRoute.setStyle({ color });
    } else if (realMapApi === "mapbox") {
      const source = realMap.getSource && realMap.getSource("inzira-corridor");
      if (source) source.setData(corridorGeoJson());
      if (realMap.getLayer && realMap.getLayer("inzira-corridor-line")) {
        realMap.setPaintProperty("inzira-corridor-line", "line-color", color);
      }
    } else if (realRoute && window.google) {
      realRoute.setPath(points.map(([lng, lat]) => ({ lat, lng })));
      realRoute.setOptions({ strokeColor: color });
    }

    const seen = {};
    Object.values(state.units || {}).forEach((unit) => {
      if (unit.lat == null || unit.lon == null) return;
      const id = String(unit.id || "UNIT");
      seen[id] = true;
      let marker = realMarkers[id];
      if (realMapApi === "leaflet" && window.L) {
        const latlng = [Number(unit.lat), Number(unit.lon)];
        if (!marker) {
          marker = window.L.circleMarker(latlng, {
            radius: 8, color: "#07111c", weight: 2,
            fillColor: unit.emergency ? "#5bb8ff" : "#43e2d0", fillOpacity: 1,
          }).addTo(realMap);
          marker.bindPopup(id);
          realMarkers[id] = marker;
        } else marker.setLatLng(latlng);
      } else if (realMapApi === "mapbox") {
        const lngLat = [Number(unit.lon), Number(unit.lat)];
        if (!marker) {
          marker = new window.mapboxgl.Marker({ color: unit.emergency ? "#5bb8ff" : "#43e2d0" })
            .setLngLat(lngLat).addTo(realMap);
          realMarkers[id] = marker;
        } else marker.setLngLat(lngLat);
      } else if (window.google) {
        const position = { lat: Number(unit.lat), lng: Number(unit.lon) };
        if (!marker) {
          marker = new window.google.maps.Marker({
            position, map: realMap, title: id,
            icon: {
              path: window.google.maps.SymbolPath.CIRCLE, scale: 7,
              fillColor: unit.emergency ? "#5bb8ff" : "#43e2d0",
              fillOpacity: 1, strokeColor: "#07111c", strokeWeight: 2,
            },
          });
          realMarkers[id] = marker;
        } else marker.setPosition(position);
      }
    });
    Object.keys(realMarkers).forEach((id) => {
      if (seen[id]) return;
      const marker = realMarkers[id];
      if (realMapApi === "leaflet") realMap.removeLayer(marker);
      else if (realMapApi === "mapbox") marker.remove();
      else marker.setMap(null);
      delete realMarkers[id];
    });
  }

  async function setupRealMap(config) {
    const target = el("map");
    const note = el("mapNote");
    if (!target || !note) return;
    const provider = String(config.map_provider || "leaflet").toLowerCase();
    const token = String(config.map_token || "").trim();
    if (!["leaflet", "mapbox", "google"].includes(provider)
        || ((provider === "mapbox" || provider === "google") && !token)) {
      note.hidden = false;
      note.textContent = "Ikarita nyayo ntiboneka (provider/token idashyizwe neza). "
        + "Ikarita y'igerageza irakoreshwa.";
      return;
    }
    try {
      if (provider === "leaflet") {
        await loadStyle("vendor/leaflet.css?v=1");
        await loadScript("/vendor/leaflet.js");
        if (!window.L) throw new Error("Leaflet ntiyageze");
        realMapApi = "leaflet";
        realMap = window.L.map(target, { center: [-1.938, 30.06], zoom: 10 });
        window.L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
            + '&copy; <a href="https://carto.com/attributions">CARTO</a> '
            + '· boundary: <a href="https://www.naturalearthdata.com/">Natural Earth</a>',
          subdomains: "abcd", maxZoom: 19,
        }).addTo(realMap);
        realRoute = window.L.polyline(
          routeCoords().map(([lng, lat]) => [lat, lng]),
          { color: "#35e08a", weight: 5, opacity: 0.9 }
        ).addTo(realMap);
        fitRoute();
        fetch("/vendor/rwanda.geo.json", { cache: "no-store" })
          .then((response) => (response.ok ? response.json() : null))
          .then((geo) => {
            if (!geo || !window.L || !realMap) return;
            rwandaLayer = window.L.geoJSON(geo, {
              style: {
                color: "#43e2d0", weight: 2, opacity: 0.8,
                fill: true, fillColor: "#35e08a", fillOpacity: 0.05,
              },
              interactive: false,
            }).addTo(realMap);
            rwandaLayer.bindTooltip("🇷🇼 Rwanda", { sticky: true });
            fitRwanda();
          })
          .catch(() => { /* tile map still works if the boundary is unavailable */ });
      } else if (provider === "mapbox") {
        await loadStyle("https://api.mapbox.com/mapbox-gl-js/v3.9.0/mapbox-gl.css");
        await loadScript("https://api.mapbox.com/mapbox-gl-js/v3.9.0/mapbox-gl.js");
        if (!window.mapboxgl) throw new Error("Mapbox GL ntiyageze");
        window.mapboxgl.accessToken = token;
        realMapApi = "mapbox";
        realMap = new window.mapboxgl.Map({
          container: target, style: "mapbox://styles/mapbox/dark-v11",
          center: [30.06, -1.938], zoom: 10,
        });
        realMap.on("load", () => {
          realMap.addSource("inzira-corridor", {
            type: "geojson", data: corridorGeoJson(),
          });
          realMap.addLayer({
            id: "inzira-corridor-line", type: "line", source: "inzira-corridor",
            paint: { "line-color": "#35e08a", "line-width": 5, "line-opacity": 0.9 },
          });
          fitRoute();
          syncRealMap();
        });
      } else {
        await loadScript("https://maps.googleapis.com/maps/api/js?key="
          + encodeURIComponent(token) + "&v=weekly");
        if (!window.google || !window.google.maps) throw new Error("Google Maps ntiyageze");
        realMapApi = "google";
        realMap = new window.google.maps.Map(target, {
          center: { lat: -1.938, lng: 30.06 }, zoom: 10,
          styles: [{ featureType: "all", elementType: "geometry", stylers: [{ color: "#142233" }] }],
        });
        realRoute = new window.google.maps.Polyline({
          map: realMap, path: routeCoords().map(([lng, lat]) => ({ lat, lng })),
          strokeColor: "#35e08a", strokeWeight: 5,
        });
        fitRoute();
      }
      target.hidden = false;
      note.hidden = true;
      syncRealMap();
    } catch (error) {
      note.hidden = false;
      note.textContent = "Ikarita nyayo ntibashije gupakirwa ("
        + (error && error.message ? error.message : "error")
        + "). Ikarita y'igerageza irakoreshwa.";
    }
  }

  async function loadMapConfig() {
    try {
      const response = await fetch("/api/config", { cache: "no-store" });
      if (response.ok) await setupRealMap(await response.json());
    } catch (_) { /* schematic map stays visible */ }
  }

  // --------------------------------------------------------------- demo ----
  let simTimer = null; let simIndex = 0; let simProgress = 0; let simTick = 0;

  function localStep() {
    const a = WAYPOINTS[simIndex]; const b = WAYPOINTS[(simIndex + 1) % WAYPOINTS.length];
    simProgress += 0.10;
    if (simProgress >= 1) { simProgress = 0; simIndex = (simIndex + 1) % WAYPOINTS.length; }
    const lat = a[0] + (b[0] - a[0]) * simProgress;
    const lon = a[1] + (b[1] - a[1]) * simProgress;
    simTick += 1;
    emit({ type: "unit", id: "AMB_01", lat, lon, speed: 65, heading: bearing(a, b), emergency: true, source: "browser-sim" });
    if (simTick % 5 === 0) {
      const density = 3 + (simTick % 10);
      const seconds = Math.min(90, Math.round(15 + density * 1.4));
      emit({ type: "density", junction: "J01", junction_name: "Kigali CBD", density,
        vehicles: { moto: 6 + simTick % 13, car: 2 + simTick % 7, bus: simTick % 4, truck: simTick % 3 },
        command: "NORMAL", action: "density-based timing",
        green_seconds: seconds, green_time: seconds, duration: seconds });
    }
    if (simTick % 4 === 0) {
      emit({ type: "telemetry", lora_rssi: `${-70 - (simTick % 12)} dBm (MESH OK)`,
        siren_db: 40 + (simTick % 9), siren_hz: 600 + (simTick % 140) });
    }
    if (simTick % 61 === 0) {
      emit({ type: "violation", kind: "red_light", plate: `RW-DEMO-${simTick}`, junction: "J01",
        lat: -1.9443, lon: 30.0621, message: "Yarenze itara ritukura", officer_notified: "Polisi ya Kigali CBD" });
    }
  }

  function startLocalSim() {
    if (simTimer) return;
    setConnection(false, "Offline demo");
    simTimer = setInterval(localStep, 1100);
    localStep();
  }

  let streamInstance = null;
  let retryTimer = null;

  async function connect() {
    let online = false;
    try {
      const health = await fetch("/api/health", { cache: "no-store" });
      if (!health.ok) throw new Error("offline");
      const snapshot = await fetch("/api/state", { cache: "no-store" });
      applyEvent({ type: "snapshot", state: await snapshot.json() });
      try {
        const status = await fetch("/api/status", { cache: "no-store" });
        applyEvent({ type: "status", status: await status.json() });
      } catch (_) { /* older backend: telemetry comes over SSE instead */ }
      online = true;
    } catch (_) {
      online = false;
    }

    if (online) {
      if (retryTimer) { clearTimeout(retryTimer); retryTimer = null; }
      if (simTimer) { clearInterval(simTimer); simTimer = null; }
      setConnection(true, "Live · INZIRA AI server");
      if (streamInstance) streamInstance.close();
      const stream = new EventSource("/api/stream");
      streamInstance = stream;
      stream.onopen = () => setConnection(true, "Live · INZIRA AI server");
      stream.onmessage = (message) => {
        try { applyEvent(JSON.parse(message.data)); } catch (_) { /* ignore malformed frame */ }
      };
      stream.onerror = () => setConnection(false, "Reconnecting…");
    } else {
      startLocalSim();
      if (!retryTimer) {
        retryTimer = setTimeout(() => { retryTimer = null; connect(); }, 5000);
      }
    }
  }

  // ---------------------------------------------------------- siren audio --
  let audioContext = null; let siren = null; let sirenOn = false;

  function toggleSiren() {
    const button = el("btn-siren");
    if (sirenOn) {
      siren.gain.gain.setTargetAtTime(0.0001, audioContext.currentTime, 0.05);
      siren.osc.stop(audioContext.currentTime + 0.2);
      siren.lfo.stop(audioContext.currentTime + 0.2);
      siren = null; sirenOn = false;
      button.classList.remove("active");
      el("hint").textContent = "Siren backup yarahagaze.";
      return;
    }
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) { el("hint").textContent = "Browser ntiyemerera audio."; return; }
    audioContext = audioContext || new Ctx();
    if (audioContext.state === "suspended") audioContext.resume();
    const osc = audioContext.createOscillator();
    const gain = audioContext.createGain();
    const lfo = audioContext.createOscillator();
    const lfoGain = audioContext.createGain();
    osc.type = "sawtooth"; osc.frequency.value = 820;
    lfo.frequency.value = 0.9; lfoGain.gain.value = 260;
    lfo.connect(lfoGain); lfoGain.connect(osc.frequency);
    gain.gain.value = 0.0001;
    gain.gain.setTargetAtTime(0.035, audioContext.currentTime, 0.08);
    osc.connect(gain); gain.connect(audioContext.destination);
    osc.start(); lfo.start();
    siren = { osc, gain, lfo }; sirenOn = true;
    button.classList.add("active");
    el("hint").textContent = "Audio Siren AI backup irakora — nta interineti ikenewe.";
    sendCmd("siren_backup", {
      type: "siren", junction: "J02", siren_db: 102, siren_hz: 920,
      message: "Emergency Siren (920Hz / 102dB) verified -> Failover Green Wave active",
    });
    if (!state.connected) {
      emit({ type: "green_wave", junction: "J02", junction_name: "Kacyiru",
        unit_id: "AMB_01", distance_m: 120, lat: -1.9380, lon: 30.0660 });
    }
  }

  function fallbackReset() {
    state.units = {}; state.violations = []; state.events = [];
    state.stats = { events_total: 0, violations: 0, green_waves: 0, peak_density: 0, density_samples: 0 };
    state.mode = "NORMAL";
    state.ambulances = [];
    state.selectedUnit = null;
    state.watchlist_hits = 0;
    state.co2 = { saved_kg: 0, fuel_l_saved: 0, trees_equivalent: 0 };
    state.erSync = null;
    state.ussd = null;
    state.rainMode = false;
    state.lastViolation = null;
    state.fuelSavedL = 0;
    state.telemetry.siren_db = 41;
    for (const j of JUNCTIONS) state.signals[j.id] = { id: j.id, state: "NORMAL", green_seconds: 15 };
    el("hint").textContent = "State yasubijwe ku ntangiriro.";
    render();
  }

  function bindButtons() {
    el("btn-wave").addEventListener("click", () => {
      sendCmd("green_wave", {
        type: "emergency_unit", id: "AMB_01", lat: -1.9451, lon: 30.0619,
        speed: 78, heading: 0, emergency: true, source: "operator-test",
      });
      el("hint").textContent = "LoRa packet yakiriwe → amatara ari imbere yayo yose ahindutse icyatsi.";
      speakRw("Inzira y'ubutabazi yafunguwe. Amatara ari imbere ya ambulance ahindutse icyatsi.");
    });
    el("btn-violation").addEventListener("click", () => {
      sendCmd("event", {
        type: "violation", kind: "lane_obstruction", plate: "RAG 412 B",
        junction: "J01", junction_name: "Kigali CBD",
        lat: -1.9443, lon: 30.0621,
        message: "Yanze gutanga inzira ya Ambulance / Lane obstruction",
        officer_notified: "RNP Dispatch",
      });
      el("hint").textContent = "ANPR yafashe pulaki → ubutumwa bwoherejwe kuri RNP Dispatch.";
    });
    el("btn-stolen").addEventListener("click", () => {
      sendCmd("stolen_plate", {
        type: "violation", kind: "stolen_plate", plate: "RAG 412 B",
        junction: "J02", junction_name: "Kacyiru", lat: -1.9383, lon: 30.0662,
        message: "Stolen plate watchlist hit during Green Wave",
        officer_notified: "RNP Dispatch", watchlist_match: true,
      });
      el("hint").textContent = "Watchlist y'ibyiba yaganye → RNP Dispatch yabonye ubutumwa.";
      speakRw("Ikinyabiziga kiri kuri watchlist y'ibyiba cyagaragaye. Polisi yamenyeshejwe.");
    });
    el("btn-triage").addEventListener("click", () => {
      sendCmd("triage", {
        type: "emergency_unit", id: "AMB_02", lat: -1.9392, lon: 30.0648,
        speed: 72, heading: 35, emergency: true, priority: 3, severity: "critical",
        source: "operator-test",
      });
      el("hint").textContent = "AMB_02 (critical, P3) yinjiriye muri triage → corridor uwayo uyobora.";
      speakRw("Ambulance yihutirwa yinjiriye muri gahunda. Inzira iyobowe na yo.");
    });
    el("btn-ussd").addEventListener("click", () => sendUssd(el("ussdInput").value));
    el("btn-map-view").addEventListener("click", () => {
      if (countryView) fitRoute(); else fitRwanda();
    });
    el("corridorSel").addEventListener("change", (event) => {
      const code = event.target.value;
      state.corridor = code;
      sendCmd("switch", {
        type: "corridor_switch", corridor: code,
        message: `Corridor yahinduwe: ${code}`,
      }, { corridor: code });
      el("hint").textContent = `Corridor ${code} yatoranyijwe — nodes n'ER target byahinduwe.`;
      speakRw("Corridor nshya yatoranyijwe. Inzira y'ubutabazi iri kuri iyo nzira.");
    });
    el("btn-er").addEventListener("click", () => {
      sendCmd("er_sync", {
        type: "hospital_sync", hospital: state.hospital, gate: state.erGate,
        eta_min: state.ambulance.eta_min, message: `Trauma Unit arriving in ${state.ambulance.eta_min ?? "--"} min — ${state.erGate} cleared`,
        sent: false,
      });
      el("hint").textContent = "Hospital ER yamenyeshejwe kuri 912/SAMU — stretchers na gate biri kuri prepare.";
    });
    el("btn-rain").addEventListener("click", () => {
      const active = !state.rainMode;
      sendCmd("rain", {
        type: "rain_mode",
        message: `Rain/Steep-Hill Safety Mode: ${active ? "ON (+6s braking buffer)" : "OFF"}`,
      });
      state.rainMode = active;
      el("hint").textContent = `Rain safety mode: ${active ? "ON — +6s kuri green time" : "OFF"}.`;
    });
    el("btn-verify-lookup").addEventListener("click", verifyPlate);
    el("verifyPlate").addEventListener("keydown", (event) => {
      if (event.key === "Enter") verifyPlate();
    });
    el("btn-appeal").addEventListener("click", async () => {
      const records = state.verification || [];
      const ref = records[0] && records[0].ref_code;
      const reason = el("appealReason").value.trim() || "Ntasinye n'ibimenyetso";
      if (!ref) {
        el("verifyResult").textContent = "Banza ushire plaque kugira ngo ubone verification code (IRM-...).";
        return;
      }
      if (state.connected) {
        const response = await fetch("/api/appeal", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ref, reason }),
        });
        const data = await response.json();
        el("verifyResult").textContent = data.ok
          ? `Ubujurire ${ref} bwakiriwe — ${data.status}.`
          : (data.reason || "Ubujurire ntibwakiriwe.");
      } else {
        el("verifyResult").textContent = "Ubujurire busaba server.";
      }
    });
    el("btn-export").addEventListener("click", () => {
      window.open("/api/export_rnp", "_blank");
    });
    el("btn-siren").addEventListener("click", toggleSiren);
    el("btn-reset").addEventListener("click", () => {
      sendCmd("reset", { type: "command", action: "reset", message: "Corridor restored to AI Dynamic PCU Traffic Mode" });
      if (!state.connected) fallbackReset();
    });
  }

  function tickClock() {
    el("clock").textContent = new Date().toLocaleTimeString();
  }

  // Public integration point: any backend can push an event here.
  window.inziraBus = { push: applyEvent, state: () => state, emit };

  initMap();
  for (const j of JUNCTIONS) state.signals[j.id] = { id: j.id, state: "NORMAL", green_seconds: 15 };
  bindButtons();
  render();
  tickClock();
  setInterval(tickClock, 1000);
  connect();
  loadMapConfig();
})();
