const $ = (id) => document.getElementById(id);
const seenReports = new Set();
let reportsInitialized = false;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

function severityBadge(level) {
  return `<span class="badge ${esc(level)}">${esc(level)}</span>`;
}

async function api(path) {
  const resp = await fetch(path);
  if (!resp.ok) throw new Error(`${path} -> ${resp.status}`);
  return resp.json();
}

async function loadStatus() {
  const data = await api("/api/v1/status");
  const s = data.status;
  $("status-cards").innerHTML = `
    <div class="card"><h3>最近分析时间</h3><strong>${esc(s.last_analysis_at || "-")}</strong></div>
    <div class="card"><h3>日特征数</h3><strong>${esc(s.feature_count)}</strong></div>
    <div class="card"><h3>风险事件</h3><strong>${esc(s.event_count)}</strong></div>
    <div class="card"><h3>动态告警</h3><strong>${esc(s.active_alert_count)}</strong></div>
    <div class="card"><h3>异常报告</h3><strong>${esc(s.active_report_count)}</strong></div>
  `;
}

async function loadDaily() {
  const data = await api("/api/v1/daily?limit=30");
  $("daily-body").innerHTML = data.items.slice().reverse().map((f) => `
    <tr>
      <td>${esc(f.date)}</td>
      <td>${esc(f.resting_heart_rate?.median ?? "-")}</td>
      <td>${esc(f.heart_rate?.p90 ?? "-")}</td>
      <td>${esc(f.spo2?.p50 ?? "-")}</td>
      <td>${esc(f.sleep?.score ?? "-")}</td>
      <td>${esc(f.sport?.steps ?? 0)}</td>
      <td>${severityBadge(f.risk_scores?.severity ?? "low")}</td>
    </tr>
  `).join("");
}

async function loadAlerts() {
  const data = await api("/api/v1/alerts?limit=100");
  $("alerts-body").innerHTML = data.items.slice().reverse().map((a) => `
    <tr>
      <td>${esc(a.window_end)}</td>
      <td>${esc(a.indicator)}</td>
      <td>${esc(a.value)}</td>
      <td>${esc(a.threshold)}</td>
      <td>${esc(a.window_days)}D</td>
      <td>${severityBadge(a.severity)}</td>
      <td>${esc(a.message)}</td>
    </tr>
  `).join("");
}

async function loadReports() {
  const data = await api("/api/v1/reports?limit=50");
  if (!reportsInitialized) {
    data.items.forEach((r) => seenReports.add(r.report_id));
    reportsInitialized = true;
  } else {
    data.items.forEach((r) => {
      if (!seenReports.has(r.report_id)) {
        seenReports.add(r.report_id);
        showToast(`新异常报告 ${r.date}`, `${r.risk_analysis} ${r.suggestion}`, r.severity);
      }
    });
  }
  $("reports-body").innerHTML = data.items.slice().reverse().map((r) => `
    <div class="report-card">
      <h3>${esc(r.date)} ${severityBadge(r.severity)}</h3>
      <p><strong>窗口：</strong>${esc(r.window_start)} 至 ${esc(r.window_end)}</p>
      <p><strong>异常数：</strong>${esc(r.alert_count)}　<strong>维度：</strong>${esc((r.dimensions || []).join("、"))}</p>
      <p>${esc(r.risk_analysis)}</p>
      <p>${esc(r.suggestion)}</p>
    </div>
  `).join("");
}

function showToast(title, content, severity) {
  const el = document.createElement("div");
  el.className = `toast ${esc(severity)}`;
  el.innerHTML = `<strong>${esc(title)}</strong><div>${esc(content)}</div>`;
  $("toast-area").appendChild(el);
  setTimeout(() => el.remove(), 8000);
}

async function loadPush() {
  const data = await api("/api/v1/push?limit=100");
  $("push-body").innerHTML = data.items.slice().reverse().map((p) => `
    <tr>
      <td>${esc(p.created_at)}</td>
      <td>${esc(p.title)}</td>
      <td>${severityBadge(p.severity)}</td>
      <td>${esc(p.content)}</td>
    </tr>
  `).join("");
}

async function loadLogs() {
  const data = await api("/api/v1/logs?lines=100");
  $("logs-body").textContent = data.items.map((l) =>
    `[${esc(l.index)}] ${esc(l.level)} ${esc(l.source)} ${esc(l.message)}`
  ).join("\n");
}

function showTab(name) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab").forEach((s) => s.classList.toggle("active", s.id === name));
}

document.querySelectorAll("nav button").forEach((b) => {
  b.addEventListener("click", () => showTab(b.dataset.tab));
});

async function refresh() {
  try {
    await Promise.all([loadStatus(), loadDaily(), loadAlerts(), loadReports(), loadPush(), loadLogs()]);
  } catch (err) {
    $("logs-body").textContent = "无法连接后台：" + err.message;
  }
}

refresh();
setInterval(refresh, 5000);
