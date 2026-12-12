"use strict";

const POLL_MS = 2000;
const state = { limits: null, selected: "OUTLET_A", chart: null, outletIds: [] };

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v) ? "–" : Number(v).toFixed(d));
const timeOf = (ms) => new Date(ms).toLocaleTimeString([], { hour12: false });

async function getJSON(url, opts) {
  const r = await fetch(url, opts);
  if (!r.ok) throw new Error(`${url} → ${r.status}`);
  return r.json();
}

/* ---------- Tabs ---------- */
document.querySelectorAll(".tab").forEach((t) =>
  t.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === t));
    document.querySelectorAll(".view").forEach((v) => (v.hidden = v.id !== `view-${t.dataset.view}`));
    if (t.dataset.view === "model") loadModelCard();
  })
);

/* ---------- Outlet cards ---------- */
function rangeBar(est, low, high, lab, limit) {
  const max = Math.max(limit * 2, high * 1.1, (lab || 0) * 1.1);
  const pct = (v) => `${Math.min(100, Math.max(0, (v / max) * 100)).toFixed(2)}%`;
  return `<div class="rangebar" title="AI estimate with 90% range; dashed line = permitted limit">
      <div class="band" style="left:${pct(low)};width:calc(${pct(high)} - ${pct(low)})"></div>
      <div class="pt" style="left:${pct(est)}"></div>
      <div class="limit" style="left:${pct(limit)}"></div>
      ${lab != null ? `<div class="labpt" style="left:${pct(lab)}" title="Lab measured"></div>` : ""}
    </div>`;
}

function metricRow(name, est, low, high, lab, limit) {
  const over = est > limit ? "over" : "";
  return `<div class="metric">
      <span class="name">${name}</span>
      <div class="vals"><span><b class="${over}">${fmt(est)}</b> mg/L <span class="lab">(${fmt(low)}–${fmt(high)})</span></span>
      <span class="lab">${lab != null ? `Lab: ${fmt(lab)}` : "Lab: n/a"}</span></div>
      ${rangeBar(est, low, high, lab, limit)}
    </div>`;
}

function outletCard(id, o) {
  const s = o.summary, p = o.payload, L = state.limits;
  const phBad = p.ph < L.ph_min || p.ph > L.ph_max;
  const tssBad = p.tss_mgL > L.tss;
  return `<article class="outlet ${s.risk_level}">
    <div class="outlet-head">
      <div><h3>${esc(o.outlet.name)}</h3><p>${esc(o.outlet.desc)}</p></div>
      <div style="display:flex;gap:6px;flex-direction:column;align-items:flex-end">
        <span class="pill ${s.risk_level}">${s.risk_level}</span>
        ${p.injected ? '<span class="pill SIM">SIMULATED EVENT</span>' : ""}
      </div>
    </div>
    ${metricRow("COD", s.cod_pred, s.cod_low, s.cod_high, p.lab_cod_mgL, L.cod)}
    ${metricRow("BOD", s.bod_pred, s.bod_low, s.bod_high, p.lab_bod_mgL, L.bod)}
    <div class="sensors">
      <div class="sensor ${phBad ? "bad" : ""}"><span>pH</span><b>${fmt(p.ph, 1)}</b></div>
      <div class="sensor"><span>Conductivity</span><b>${fmt(p.ec_uScm)}</b> <small>µS/cm</small></div>
      <div class="sensor ${tssBad ? "bad" : ""}"><span>Susp. solids</span><b>${fmt(p.tss_mgL)}</b> <small>mg/L</small></div>
    </div>
    <ul class="reasons">${s.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
    <div class="sample-day"><span>${o.source === "replay" ? `Plant record: ${esc(p.source_day)}` : "Live sensor"}</span>
      <span>Anomaly score ${fmt(s.anomaly_score, 2)}</span></div>
  </article>`;
}

function renderOutlets(data) {
  const ids = Object.keys(data).sort();
  $("#outlets").innerHTML = ids.map((id) => outletCard(id, data[id])).join("");

  const levels = ids.map((id) => data[id].summary);
  $("#k-outlets").textContent = ids.length;
  const breaches = levels.filter((s) => s.cod_pred > state.limits.cod || s.bod_pred > state.limits.bod).length;
  const kb = $("#k-breach");
  kb.textContent = breaches;
  kb.className = `kpi-value ${breaches ? "crit" : ""}`;
  const anoms = levels.filter((s) => s.is_anomaly).length;
  const ka = $("#k-anom");
  ka.textContent = anoms;
  ka.className = `kpi-value ${anoms ? "warn" : ""}`;

  if (ids.join() !== state.outletIds.join()) {
    state.outletIds = ids;
    $("#chart-outlets").innerHTML = ids
      .map((id) => `<button data-id="${esc(id)}" class="${id === state.selected ? "active" : ""}">${esc(data[id].outlet.name)}</button>`)
      .join("");
    $("#chart-outlets").querySelectorAll("button").forEach((b) =>
      b.addEventListener("click", () => {
        state.selected = b.dataset.id;
        $("#chart-outlets").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
        refreshChart();
      })
    );
    $("#demo-outlet").innerHTML = ids
      .map((id) => `<option value="${esc(id)}">${esc(data[id].outlet.name)} · ${esc(data[id].outlet.desc)}</option>`)
      .join("");
  }
}

/* ---------- Chart ---------- */
function ensureChart() {
  if (state.chart) return state.chart;
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = "#4b5966";
  state.chart = new Chart($("#cod-chart"), {
    type: "line",
    data: { labels: [], datasets: [] },
    options: {
      responsive: true, maintainAspectRatio: false, animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8, filter: (i) => !i.text.startsWith("_") } },
        tooltip: { filter: (i) => !i.dataset.label.startsWith("_") },
      },
      scales: {
        x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } },
        y: { beginAtZero: true, grid: { color: "#eef1f4" }, title: { display: true, text: "COD (mg/L)" } },
      },
    },
  });
  return state.chart;
}

async function refreshChart() {
  if (!state.limits) return;
  let rows;
  try { rows = await getJSON(`/outlets/${encodeURIComponent(state.selected)}/history?limit=40`); }
  catch { return; }
  const c = ensureChart();
  c.data.labels = rows.map((r) => (r.source_day ? r.source_day.slice(5) : timeOf(r.ts)));
  c.data.datasets = [
    { label: "_low", data: rows.map((r) => r.cod_low), borderWidth: 0, pointRadius: 0, fill: false },
    { label: "_high", data: rows.map((r) => r.cod_high), borderWidth: 0, pointRadius: 0, fill: "-1", backgroundColor: "rgba(11,92,122,0.14)" },
    { label: "AI estimate", data: rows.map((r) => r.cod_pred), borderColor: "#0b5c7a", backgroundColor: "#0b5c7a", borderWidth: 2, pointRadius: 0, tension: 0.25 },
    { label: "Lab measured", data: rows.map((r) => r.lab_cod_mgL), showLine: false, pointRadius: 4, pointBackgroundColor: "#fff", pointBorderColor: "#14202b", pointBorderWidth: 2 },
    { label: "Simulated event", data: rows.map((r) => (r.injected ? r.cod_pred : null)), showLine: false, pointRadius: 6, pointStyle: "rectRot", pointBackgroundColor: "#6b3fa0", pointBorderColor: "#6b3fa0" },
    { label: `Permitted limit (${state.limits.cod} mg/L)`, data: rows.map(() => state.limits.cod), borderColor: "#b42318", borderDash: [6, 4], borderWidth: 1.5, pointRadius: 0 },
  ];
  c.update();
}

/* ---------- Events ---------- */
async function refreshEvents(names) {
  let evs;
  try { evs = await getJSON("/api/events?limit=25"); } catch { return; }
  if (!evs.length) return;
  $("#events").innerHTML = evs
    .map((e) => `<li class="${e.to}"><div class="ev-top"><span>${esc(names[e.outlet_id] || e.outlet_id)}: ${e.from} → ${e.to}${e.injected ? " · simulated" : ""}</span><time>${timeOf(e.ts)}</time></div><p>${esc(e.reason)}</p></li>`)
    .join("");
}

/* ---------- Model card ---------- */
async function loadModelCard() {
  let mc;
  try { mc = await getJSON("/api/model-card"); } catch { $("#model-card").textContent = "Model card unavailable."; return; }
  const reg = (k, m) => `<tr><td>${k}</td><td class="num">${Number(m.r2).toFixed(2)}</td><td class="num">${m.mae_mgL}</td><td class="num">${m.naive_mae_mgL}</td>
      <td class="num">${Math.round(m.breach_detection.precision * 100)}%</td><td class="num">${Math.round(m.breach_detection.recall * 100)}%</td>
      <td class="num">${Math.round(m.interval90_coverage * 100)}%</td><td class="num">${m.n_train} / ${m.n_test}</td></tr>`;
  const imp = Object.entries(mc.models.cod.feature_importance)
    .map(([f, v]) => `<tr><td>${esc(mc.features[f])}</td><td><span class="bar" style="width:${Math.round(v * 160)}px"></span>${Math.round(v * 100)}%</td></tr>`).join("");
  const an = mc.models.anomaly;
  $("#model-card").innerHTML = `
    <h2>Model card</h2>
    <p class="muted">Generated ${esc(mc.generated_at)} by <code>experiments/soft_sensor/train_real.py</code>. Every number below is produced by that script; nothing is entered by hand.</p>

    <h3>Training data</h3>
    <div class="note"><strong>${esc(mc.dataset.name)}</strong>: ${esc(mc.dataset.description)}, ${mc.dataset.n_days} days (${mc.dataset.first_day} to ${mc.dataset.last_day}).
      Sampled at three points: raw influent, partially treated and final effluent.
      Split <strong>${esc(mc.split.method)}ly</strong>: trained on ${esc(mc.split.train)}; all results are on <strong>${esc(mc.split.test)}</strong>, which the models never saw.
      Source: <a href="${esc(mc.dataset.url)}" target="_blank" rel="noopener">${esc(mc.dataset.url)}</a></div>

    <h3>Soft-sensors: estimating lab COD and BOD from pH, conductivity and suspended solids</h3>
    <table class="mc"><thead><tr><th>Target</th><th class="num">R²</th><th class="num">Mean abs. error (mg/L)</th><th class="num">Naive baseline error</th>
      <th class="num">Breach precision</th><th class="num">Breach recall</th><th class="num">90% range coverage</th><th class="num">Train / test samples</th></tr></thead>
      <tbody>${reg(`COD (limit ${mc.models.cod.limit_mgL} mg/L)`, mc.models.cod)}${reg(`BOD (limit ${mc.models.bod.limit_mgL} mg/L)`, mc.models.bod)}</tbody></table>
    <p class="muted">Breach precision/recall: how often the model, using only the three sensors, correctly says the lab result will exceed the limit. Naive baseline always predicts the training median. The 90% range is narrower than ideal (coverage below 90%), so the dashboard treats it as indicative.</p>

    <div class="mc-grid" style="margin-top:16px">
      <div class="mc-box"><h4>What drives the COD estimate</h4><table class="mc"><tbody>${imp}</tbody></table></div>
      <div class="mc-box"><h4>Unusual-discharge detector (${esc(an.type)})</h4>
        <table class="mc"><tbody>
          <tr><td>False alarms on real held-out days</td><td class="num">${(an.false_alarm_rate_real_days * 100).toFixed(1)}%</td></tr>
          <tr><td>Simulated discharge events detected</td><td class="num">${(an.detection_rate_injected_events * 100).toFixed(1)}%</td></tr>
          <tr><td>Trained on / tested on</td><td class="num">${an.n_train} / ${an.n_test_real} readings</td></tr>
        </tbody></table>
        <p class="muted">${esc(an.note)}</p></div>
    </div>

    <h3>Limits applied</h3>
    <div class="note">CPCB General Standards for Discharge (inland surface water): COD ${mc.limits.cod} mg/L, BOD ${mc.limits.bod} mg/L, suspended solids ${mc.limits.tss} mg/L, pH ${mc.limits.ph_min}–${mc.limits.ph_max}.
      Limits can be set per site to match TNPCB consent conditions.</div>
    <h3>Intended use</h3>
    <div class="note">Early warning and inspection prioritisation between certified lab tests. Not a substitute for lab results in enforcement.
      Trained on one municipal plant; before deployment on Tamil Nadu industrial outlets, the models should be recalibrated on paired sensor and lab data from those sites.</div>`;
}

/* ---------- Main loop ---------- */
async function tick() {
  try {
    const [health, data] = await Promise.all([getJSON("/api/system/health"), getJSON("/outlets/status")]);
    state.limits = health.limits;
    const L = health.limits;
    $("#k-limits").innerHTML = `COD ${L.cod} · BOD ${L.bod} · TSS ${L.tss} mg/L<br>pH ${L.ph_min}–${L.ph_max} (CPCB)`;
    const conn = $("#conn");
    conn.textContent = `Connected · v${health.version}`;
    conn.className = "conn ok";
    const banner = $("#source-banner");
    if (health.data_source.startsWith("replay")) {
      banner.hidden = false;
      banner.innerHTML = `<strong>Data source:</strong> replay of real lab-verified records from a municipal wastewater plant (UCI Water Treatment Plant dataset), days the AI was not trained on. Not a live feed. One plant record is shown every few seconds.`;
    } else banner.hidden = true;

    if (Object.keys(data).length) {
      renderOutlets(data);
      const names = Object.fromEntries(Object.entries(data).map(([id, o]) => [id, o.outlet.name]));
      await Promise.all([refreshChart(), refreshEvents(names)]);
    }
  } catch (e) {
    const conn = $("#conn");
    conn.textContent = "Server unreachable, retrying…";
    conn.className = "conn down";
  }
}

$("#btn-inject").addEventListener("click", async () => {
  const id = $("#demo-outlet").value;
  if (!id) return;
  await fetch(`/demo/inject-discharge?outlet_id=${encodeURIComponent(id)}`, { method: "POST" });
  state.selected = id;
  $("#chart-outlets").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x.dataset.id === id));
});
$("#btn-reset").addEventListener("click", async () => {
  await fetch("/demo/reset", { method: "POST" });
  $("#events").innerHTML = '<li class="muted">No status changes yet.</li>';
});

tick();
setInterval(tick, POLL_MS);

// Deep link: /#model opens the validation tab directly.
if (location.hash === "#model") document.querySelector('.tab[data-view="model"]').click();
