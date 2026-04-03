/**
 * script.js - VoIP System Monitor Dashboard Logic
 * Auto-refresh, AJAX polling, log filtering & UI updates
 */

const REFRESH_INTERVAL = 15000; // 15 seconds
let currentLogFilter = 'all';
let allLogEntries = [];
let refreshTimer = null;

/* ── Utility Helpers ─────────────────────────────────── */
function el(id) { return document.getElementById(id); }

function setClass(element, classes) {
  if (!element) return;
  element.className = classes;
}

function animateFadeIn(el) {
  el.classList.remove('fade-in');
  void el.offsetWidth; // reflow
  el.classList.add('fade-in');
}

/* ── Header Health Badge ─────────────────────────────── */
function updateHealthBadge(health) {
  const dot   = el('healthDot');
  const label = el('healthLabel');
  const badge = el('healthBadge');
  if (health === 'healthy') {
    dot.className = 'health-dot ok';
    label.textContent = 'All Systems OK';
    badge.style.borderColor = 'rgba(16,185,129,0.4)';
  } else {
    dot.className = 'health-dot danger';
    label.textContent = 'Issues Detected';
    badge.style.borderColor = 'rgba(239,68,68,0.4)';
  }
}

/* ── Alert Banner ────────────────────────────────────── */
function showAlert(message) {
  const banner = el('alertBanner');
  el('alertText').textContent = message;
  banner.classList.remove('hidden');
}

function hideAlert() {
  el('alertBanner').classList.add('hidden');
}

/* ── System Stats Cards ──────────────────────────────── */
function updateStats(stats) {
  // CPU
  el('cpuVal').textContent = stats.cpu_percent + '%';
  const cpuBar = el('cpuBar');
  cpuBar.style.width = stats.cpu_percent + '%';
  cpuBar.className = 'progress-fill' + (stats.cpu_status === 'critical' ? ' crit' : stats.cpu_status === 'warning' ? ' warn' : '');
  el('cpuBadge').textContent = stats.cpu_status.toUpperCase();
  el('cpuBadge').className = 'stat-badge ' + stats.cpu_status;
  el('card-cpu').className = 'stat-card ' + (stats.cpu_status === 'critical' ? 'crit-state' : stats.cpu_status === 'warning' ? 'warn-state' : 'ok-state');

  // Memory
  el('memVal').textContent = stats.memory_percent + '%';
  const memBar = el('memBar');
  memBar.style.width = stats.memory_percent + '%';
  memBar.className = 'progress-fill' + (stats.memory_status === 'critical' ? ' crit' : stats.memory_status === 'warning' ? ' warn' : '');
  el('memBadge').textContent = stats.memory_used_gb + ' / ' + stats.memory_total_gb + ' GB';
  el('memBadge').className = 'stat-badge ' + stats.memory_status;
  el('card-mem').className = 'stat-card ' + (stats.memory_status === 'critical' ? 'crit-state' : stats.memory_status === 'warning' ? 'warn-state' : 'ok-state');

  // Disk
  el('diskVal').textContent = stats.disk_percent + '%';
  const diskBar = el('diskBar');
  diskBar.style.width = stats.disk_percent + '%';
  diskBar.className = 'progress-fill' + (stats.disk_status === 'critical' ? ' crit' : stats.disk_status === 'warning' ? ' warn' : '');
  el('diskBadge').textContent = stats.disk_used_gb + ' / ' + stats.disk_total_gb + ' GB';
  el('diskBadge').className = 'stat-badge ' + stats.disk_status;
  el('card-disk').className = 'stat-card ' + (stats.disk_status === 'critical' ? 'crit-state' : stats.disk_status === 'warning' ? 'warn-state' : 'ok-state');

  // Uptime
  el('uptimeVal').textContent = stats.uptime;
  el('hostnameVal').textContent = stats.hostname + ' · ' + stats.os;
  el('osInfo').textContent = stats.os;
}

/* ── Service Status Panel ────────────────────────────── */
function updateService(service) {
  const text = el('serviceStatusText');
  const sub  = el('serviceStatusSub');
  const ind  = el('serviceIndicator');
  const box  = el('serviceStatusBox');

  text.textContent = service.message;
  sub.textContent  = 'Status: ' + service.status.toUpperCase();

  if (service.ok) {
    ind.className = 'service-status-indicator running';
    box.style.borderColor = 'rgba(16,185,129,0.35)';
  } else if (service.status === 'not_found' || service.status === 'error') {
    ind.className = 'service-status-indicator warning';
    box.style.borderColor = 'rgba(245,158,11,0.35)';
  } else {
    ind.className = 'service-status-indicator stopped';
    box.style.borderColor = 'rgba(239,68,68,0.35)';
  }
}

/* ── Network Ping Panel ──────────────────────────────── */
function updateNetwork(pingResults, connections, networkIo) {
  // Ping list
  const list = el('pingList');
  list.innerHTML = '';
  pingResults.forEach(p => {
    const row = document.createElement('div');
    row.className = 'ping-row ' + (p.ok ? 'ok' : 'fail');
    row.innerHTML = `
      <div>
        <div class="ping-name">${p.name}</div>
        <div class="ping-host">${p.host}</div>
      </div>
      <span class="ping-status ${p.ok ? 'ok' : 'fail'}">${p.ok ? '✔ Online' : '✘ Offline'}</span>
    `;
    list.appendChild(row);
  });

  // Net I/O
  el('netSent').textContent  = networkIo.bytes_sent_mb + ' MB';
  el('netRecv').textContent  = networkIo.bytes_recv_mb + ' MB';
  el('netConns').textContent = connections.established + ' active';
}

/* ── Timestamp ───────────────────────────────────────── */
function updateTimestamp(ts) {
  el('lastUpdated').textContent = ts;
}

/* ── Alerts Logic ────────────────────────────────────── */
function evaluateAlerts(data) {
  if (data.has_alerts) {
    const msgs = [];
    if (!data.service.ok) msgs.push('VoIP service is ' + data.service.status);
    if (!data.ping.some(p => p.ok)) msgs.push('All network targets unreachable');
    if (data.stats.cpu_status === 'critical') msgs.push('CPU critical: ' + data.stats.cpu_percent + '%');
    if (data.stats.memory_status === 'critical') msgs.push('Memory critical: ' + data.stats.memory_percent + '%');
    showAlert('⚠ ' + msgs.join('  |  '));
  } else {
    hideAlert();
  }
}

/* ── Fetch Status ────────────────────────────────────── */
async function fetchStatus() {
  try {
    const res  = await fetch('/api/status');
    const data = await res.json();
    updateHealthBadge(data.overall_health);
    updateStats(data.stats);
    updateService(data.service);
    updateNetwork(data.ping, data.connections, data.network_io);
    updateTimestamp(data.timestamp);
    evaluateAlerts(data);
  } catch (err) {
    console.error('Status fetch error:', err);
  }
}

/* ── Log Rendering ───────────────────────────────────── */
function renderLogs(entries) {
  const body = el('logBody');
  body.innerHTML = '';
  if (!entries || entries.length === 0) {
    body.innerHTML = '<div class="loading-row">No log entries found.</div>';
    return;
  }
  entries.forEach(entry => {
    const div = document.createElement('div');
    div.className = 'log-entry ' + entry.level +
      (currentLogFilter !== 'all' && entry.level !== currentLogFilter ? ' hidden' : '');
    div.dataset.level = entry.level;
    div.innerHTML = `<span class="log-level-tag">${entry.level}</span><span class="log-msg">${escapeHtml(entry.message)}</span>`;
    body.appendChild(div);
  });
  animateFadeIn(body);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g,'&amp;')
    .replace(/</g,'&lt;')
    .replace(/>/g,'&gt;')
    .replace(/"/g,'&quot;');
}

/* ── Fetch Logs ──────────────────────────────────────── */
async function fetchLogs() {
  el('logBody').innerHTML = '<div class="loading-row">Loading logs...</div>';
  try {
    const res  = await fetch('/api/logs');
    const data = await res.json();
    allLogEntries = data.recent || [];
    renderLogs(allLogEntries);
    // Update chips
    el('logErrorCount').textContent = data.error_count + ' Errors';
    el('logWarnCount').textContent  = data.warning_count + ' Warnings';
    el('logInfoCount').textContent  = data.info_count + ' Info';
    el('logSource').textContent     = 'Source: ' + (data.source === 'demo' ? 'Demo' : data.source);
    // Alert if critical
    if (data.has_critical) {
      // already handled in main status
    }
  } catch (err) {
    el('logBody').innerHTML = '<div class="loading-row" style="color:#ef4444">Failed to load logs.</div>';
  }
}

/* ── Log Filter ──────────────────────────────────────── */
function filterLogs(level, btn) {
  currentLogFilter = level;
  // Update filter btn styles
  document.querySelectorAll('.log-filter-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  // Show/hide entries
  document.querySelectorAll('.log-entry').forEach(el => {
    if (level === 'all' || el.dataset.level === level) {
      el.classList.remove('hidden');
    } else {
      el.classList.add('hidden');
    }
  });
}

/* ── Restart Service ─────────────────────────────────── */
async function restartService() {
  const btn    = el('restartBtn');
  const result = el('restartResult');
  btn.disabled = true;
  btn.innerHTML = '<span class="btn-icon">⏳</span> Restarting...';
  result.className = 'restart-result';
  result.textContent = '';

  try {
    const res  = await fetch('/api/restart', { method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}' });
    const data = await res.json();
    if (data.success) {
      result.className = 'restart-result success';
      result.textContent = '✔ ' + data.message;
    } else {
      result.className = 'restart-result fail';
      result.textContent = '✘ ' + data.message;
    }
    // Refresh status after short delay
    setTimeout(fetchStatus, 1500);
  } catch (err) {
    result.className = 'restart-result fail';
    result.textContent = '✘ Network error — could not restart.';
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<span class="btn-icon">🔄</span> Restart Service';
    // Clear message after 6 seconds
    setTimeout(() => { result.textContent = ''; result.className = 'restart-result'; }, 6000);
  }
}

/* ── Fetch All ───────────────────────────────────────── */
async function fetchAll() {
  await Promise.all([fetchStatus(), fetchLogs()]);
}

/* ── Auto Refresh ────────────────────────────────────── */
function startAutoRefresh() {
  if (refreshTimer) clearInterval(refreshTimer);
  refreshTimer = setInterval(fetchStatus, REFRESH_INTERVAL);
  // Logs refresh a bit less frequently
  setInterval(fetchLogs, REFRESH_INTERVAL * 2);
}

/* ── Init ────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  fetchAll();
  startAutoRefresh();
});
