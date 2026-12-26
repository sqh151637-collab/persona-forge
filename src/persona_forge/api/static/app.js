const state = {
  profiles: [],
  engines: [],
  selectedId: null,
  selectedYaml: "",
  selectedAudit: null,
  search: "",
};

function showAuthModal() {
  const el = document.getElementById("auth-modal-backdrop");
  if (el) el.classList.remove("hidden");
}

function hideAuthModal() {
  const el = document.getElementById("auth-modal-backdrop");
  if (el) el.classList.add("hidden");
}

async function api(path, opts = {}) {
  const res = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (res.status === 401 && path !== "/api/auth/session") {
    showAuthModal();
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Request failed (" + res.status + ")");
  }
  return data;
}

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add("hidden"), 3400);
}

function statusPillClass(status) {
  if (status === "pass" || status === "running") return "pill-pass";
  if (status === "warn") return "pill-warn";
  if (status === "block" || status === "error") return "pill-block";
  return "pill-neutral";
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function loadAll() {
  const [health, engRes, profRes] = await Promise.all([
    api("/api/health"),
    api("/api/engines"),
    api("/api/profiles"),
  ]);

  const secPill = document.getElementById("security-pill");
  secPill.textContent = health.loopback_only
    ? "Loopback " + health.host + ":" + health.port
    : "Token Auth " + health.host + ":" + health.port;
  secPill.className = "pill " + (health.loopback_only ? "pill-pass" : "pill-warn");

  const smPill = document.getElementById("server-mode-pill");
  const smReady = Boolean(health.server_mode?.ready);
  smPill.textContent = smReady ? "Xvfb + noVNC · Ready" : "Server Mode · Missing deps";
  smPill.className = "pill " + (smReady ? "pill-pass" : "pill-neutral");

  state.engines = engRes.engines || [];
  document.getElementById("engine-pills").innerHTML = state.engines
    .map(
      (e) =>
        '<span class="pill ' +
        (e.available ? "pill-pass" : "pill-warn") +
        '" title="' +
        escapeHtml(e.note) +
        '">' +
        escapeHtml(e.display_name) +
        (e.available ? " · Ready" : " · Install") +
        "</span>"
    )
    .join("");

  state.profiles = profRes.profiles || [];
  renderKpis();
  renderProfileList();

  if (state.selectedId && state.profiles.some((p) => p.id === state.selectedId)) {
    await selectProfile(state.selectedId);
  } else if (state.profiles.length > 0 && !state.selectedId) {
    await selectProfile(state.profiles[0].id);
  } else if (state.profiles.length === 0) {
    state.selectedId = null;
    document.getElementById("detail-empty").classList.remove("hidden");
    document.getElementById("detail-content").classList.add("hidden");
  }
}

function renderKpis() {
  const total = state.profiles.length;
  const running = state.profiles.filter((p) => p.runtime?.status === "running").length;
  const blocked = state.profiles.filter((p) => p.validation && !p.validation.can_launch).length;
  document.getElementById("kpi-total").textContent = String(total);
  document.getElementById("kpi-running").textContent = String(running);
  document.getElementById("kpi-pass").textContent = String(total - blocked);
  document.getElementById("kpi-blocked").textContent = String(blocked);
}

function renderProfileList() {
  const q = state.search.trim().toLowerCase();
  const filtered = state.profiles.filter((p) => {
    if (!q) return true;
    return (
      p.name.toLowerCase().includes(q) ||
      p.id.toLowerCase().includes(q) ||
      p.engine.toLowerCase().includes(q) ||
      p.identity.os.toLowerCase().includes(q) ||
      p.identity.seed.toLowerCase().includes(q)
    );
  });

  const container = document.getElementById("profile-list");
  if (!filtered.length) {
    container.innerHTML =
      '<div class="empty-state"><div class="empty-title">No profiles yet</div><div class="empty-sub">Click "+ New Profile" to forge a deterministic, consistency-verified browser persona.</div></div>';
    return;
  }

  container.innerHTML = filtered
    .map((p) => {
      const v = p.validation;
      const vStatus = v ? v.overall_status : "neutral";
      const vLabel = v
        ? v.can_launch
          ? v.pass_count + "/" + v.rules.length + " " + vStatus.toUpperCase()
          : v.block_count + " BLOCKED"
        : "UNCHECKED";
      const isRunning = p.runtime?.status === "running";
      const runTag = isRunning
        ? (p.runtime.mode === "server" ? "noVNC :" + p.runtime.novnc_port : "Running" + (p.runtime.relay_port ? " :" + p.runtime.relay_port : ""))
        : "Stopped";
      const proxyLabel = p.proxy?.enabled ? p.proxy.scheme + "://" + p.proxy.host + ":" + p.proxy.port : "Direct";
      return (
        '<div class="profile-row ' + (p.id === state.selectedId ? "selected" : "") + '" data-id="' + escapeHtml(p.id) + '">' +
        '<div class="profile-main">' +
        '<div class="profile-name-line">' +
        '<span class="profile-name">' + escapeHtml(p.name) + "</span>" +
        '<span class="profile-id">' + escapeHtml(p.id) + "</span>" +
        "</div>" +
        '<div class="profile-sub">' +
        "<span>Engine: <b>" + escapeHtml(p.engine) + "</b></span>" +
        "<span>OS: <b>" + escapeHtml(p.identity.os) + "</b></span>" +
        "<span>TZ: " + escapeHtml(p.identity.timezone) + "</span>" +
        "<span>Proxy: " + escapeHtml(proxyLabel) + "</span>" +
        "</div></div>" +
        '<div class="profile-right">' +
        '<span class="pill ' + statusPillClass(vStatus) + '">' + escapeHtml(vLabel) + "</span>" +
        '<span class="pill ' + (isRunning ? "pill-pass" : "pill-neutral") + '">' + escapeHtml(runTag) + "</span>" +
        '<button class="btn btn-danger btn-sm btn-del" data-del="' + escapeHtml(p.id) + '">Delete</button>' +
        "</div></div>"
      );
    })
    .join("");

  container.querySelectorAll(".profile-row").forEach((row) => {
    row.addEventListener("click", (e) => {
      if (e.target.closest(".btn-del")) return;
      selectProfile(row.dataset.id);
    });
  });

  container.querySelectorAll(".btn-del").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const id = btn.dataset.del;
      await api("/api/profiles/" + id, { method: "DELETE" });
      if (state.selectedId === id) state.selectedId = null;
      toast("Profile deleted");
      await const authForm = document.getElementById("auth-form");
if (authForm) {
  authForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("auth-token-input");
    const token = input.value.trim();
    if (!token) return;
    try {
      await api("/api/auth/session", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
      input.value = "";
      hideAuthModal();
      toast("Signed in");
      await loadAll();
    } catch (err) {
      toast(err.message);
    }
  });
}

loadAll().catch(() => {});
    });
  });
}

function renderAudit(audit) {
  const emptyEl = document.getElementById("audit-empty");
  const viewEl = document.getElementById("audit-view");
  const dlBtn = document.getElementById("btn-download-audit");
  if (!audit) {
    emptyEl.classList.remove("hidden");
    viewEl.classList.add("hidden");
    dlBtn.classList.add("hidden");
    return;
  }
  emptyEl.classList.add("hidden");
  viewEl.classList.remove("hidden");
  dlBtn.classList.remove("hidden");

  const c = audit.consistency || {};
  const stab = audit.stability_diff || {};
  const webrtc = audit.webrtc || {};
  const kv = [
    ["Worker / iframe Match", (c.worker_matches ? "Worker OK" : "Worker Mismatch") + " · " + (c.iframe_matches ? "iframe OK" : "iframe Mismatch")],
    ["Cross-Restart Stability", stab.has_baseline ? (stab.stable ? "STABLE (0 drift)" : stab.changed_fields.length + " field(s) drifted") : "Baseline captured"],
    ["WebRTC UDP Leak Guard", webrtc.non_proxied_udp_blocked ? "Protected (0 host IPs)" : "Leak detected"],
    ["Canvas / Audio Hash", (audit.canvas?.hash || "—").slice(0, 12) + " / " + (audit.audio?.hash || "—").slice(0, 12)],
  ];
  document.getElementById("audit-summary-grid").innerHTML = kv
    .map(([k, val]) => '<div class="kv-box"><div class="kv-k">' + escapeHtml(k) + '</div><div class="kv-v">' + escapeHtml(val) + "</div></div>")
    .join("");
  document.getElementById("audit-json").textContent = JSON.stringify(audit, null, 2);
}

async function selectProfile(id) {
  state.selectedId = id;
  const res = await api("/api/profiles/" + id);
  const p = res.profile;
  state.selectedYaml = res.identity_yaml || "";
  state.selectedAudit = res.latest_audit || null;

  document.getElementById("detail-empty").classList.add("hidden");
  document.getElementById("detail-content").classList.remove("hidden");

  document.getElementById("detail-name").textContent = p.name;
  document.getElementById("detail-meta").textContent =
    p.id + " · seed: " + p.identity.seed + " · " + p.identity.os + " / " + p.engine;

  const isRunning = p.runtime?.status === "running";
  const rtPill = document.getElementById("detail-runtime-pill");
  rtPill.textContent = isRunning
    ? (p.runtime.mode === "server" ? "Server " + p.runtime.display + " · noVNC :" + p.runtime.novnc_port : "Running" + (p.runtime.relay_port ? " · Relay :" + p.runtime.relay_port : ""))
    : "Stopped";
  rtPill.className = "pill " + (isRunning ? "pill-pass" : "pill-neutral");

  document.getElementById("btn-launch").classList.toggle("hidden", isRunning);
  document.getElementById("launch-mode").classList.toggle("hidden", isRunning);
  document.getElementById("btn-stop").classList.toggle("hidden", !isRunning);

  const remoteBtn = document.getElementById("btn-remote-view");
  if (isRunning && p.runtime?.mode === "server" && p.runtime?.novnc_port) {
    remoteBtn.href =
      "/remote/" + encodeURIComponent(p.id) +
      "/vnc.html?autoconnect=1&resize=scale&path=" +
      encodeURIComponent("remote/" + p.id + "/websockify");
    remoteBtn.classList.remove("hidden");
  } else if (isRunning && p.runtime?.novnc_url) {
    remoteBtn.href = p.runtime.novnc_url;
    remoteBtn.classList.remove("hidden");
  } else {
    remoteBtn.classList.add("hidden");
  }

  // Consistency rules
  const v = p.validation;
  const banner = document.getElementById("validation-banner");
  if (v) {
    banner.className = "validation-banner " + v.overall_status;
    banner.textContent = v.can_launch
      ? "Launch Allowed — " + v.pass_count + " passed, " + v.warn_count + " warnings, 0 blocked."
      : "Launch Blocked — " + v.block_count + " rule(s) failed consistency checks.";

    document.getElementById("rules-list").innerHTML = v.rules
      .map(
        (r) =>
          '<div class="rule-item"><div class="rule-top"><div><span class="rule-name">' +
          escapeHtml(r.name) +
          '</span> <span class="rule-id">(' + escapeHtml(r.id) + ')</span></div>' +
          '<span class="pill ' + statusPillClass(r.status) + '">' + escapeHtml(r.status.toUpperCase()) + "</span></div>" +
          '<div class="rule-reason">' + escapeHtml(r.reason) + "</div></div>"
      )
      .join("");
  }

  renderAudit(state.selectedAudit);

  // Identity summary
  const idObj = p.identity;
  const kv = [
    ["Platform / OSCPU", idObj.platform + " (" + idObj.oscpu + ")"],
    ["Screen / DPR", idObj.screen.width + "×" + idObj.screen.height + " @ " + idObj.screen.device_pixel_ratio + "x"],
    ["Hardware", idObj.hardware.concurrency + " cores · " + idObj.hardware.device_memory + " GB RAM"],
    ["Timezone / Locale", idObj.timezone + " · " + idObj.locale],
    ["WebGL GPU", idObj.webgl.vendor + " — " + idObj.webgl.renderer],
    ["WebRTC Policy", idObj.webrtc_policy],
  ];
  document.getElementById("identity-grid").innerHTML = kv
    .map(([k, val]) => '<div class="kv-box"><div class="kv-k">' + escapeHtml(k) + '</div><div class="kv-v">' + escapeHtml(val) + "</div></div>")
    .join("");
  document.getElementById("identity-yaml").textContent = state.selectedYaml;

  // Proxy form
  document.getElementById("px-enabled").checked = Boolean(p.proxy?.enabled);
  document.getElementById("px-scheme").value = p.proxy?.scheme || "http";
  document.getElementById("px-host").value = p.proxy?.host || "";
  document.getElementById("px-port").value = p.proxy?.port || "";
  document.getElementById("px-user").value = p.proxy?.username || "";
  document.getElementById("px-pass").value = "";
  document.getElementById("px-pass").placeholder = p.proxy?.has_password ? "•••••••• (stored encrypted)" : "Enter password (stored encrypted)";

  const geoCard = document.getElementById("geoip-card");
  if (p.geoip) {
    geoCard.classList.remove("hidden");
    geoCard.innerHTML = p.geoip.ok
      ? "<b>Exit IP:</b> " + escapeHtml(p.geoip.exit_ip) + " · <b>TZ:</b> " + escapeHtml(p.geoip.suggested_timezone || "—")
      : "<b>GeoIP Probe:</b> " + escapeHtml(p.geoip.error || "Unavailable");
  } else {
    geoCard.classList.add("hidden");
  }

  renderProfileList();
}

// Event wiring
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
  });
});

document.getElementById("search-input").addEventListener("input", (e) => {
  state.search = e.target.value;
  renderProfileList();
});

document.getElementById("btn-refresh").addEventListener("click", loadAll);

document.getElementById("btn-new-profile").addEventListener("click", () => {
  document.getElementById("modal-backdrop").classList.remove("hidden");
});
const closeModal = () => document.getElementById("modal-backdrop").classList.add("hidden");
document.getElementById("btn-close-modal").addEventListener("click", closeModal);
document.getElementById("btn-cancel-modal").addEventListener("click", closeModal);

document.getElementById("create-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const res = await api("/api/profiles", {
      method: "POST",
      body: JSON.stringify({
        name: document.getElementById("cr-name").value,
        seed: document.getElementById("cr-seed").value || null,
        os: document.getElementById("cr-os").value,
        engine: document.getElementById("cr-engine").value,
        timezone: document.getElementById("cr-tz").value || null,
        locale: document.getElementById("cr-locale").value || null,
      }),
    });
    closeModal();
    document.getElementById("create-form").reset();
    state.selectedId = res.profile.id;
    toast("Created profile " + res.profile.name);
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-revalidate").addEventListener("click", async () => {
  if (!state.selectedId) return;
  await api("/api/profiles/" + state.selectedId + "/validate", { method: "POST" });
  toast("Consistency check completed");
  await loadAll();
});

document.getElementById("btn-launch").addEventListener("click", async () => {
  if (!state.selectedId) return;
  const mode = document.getElementById("launch-mode").value;
  try {
    await api("/api/profiles/" + state.selectedId + "/launch", {
      method: "POST",
      body: JSON.stringify({ headless: mode !== "server", mode }),
    });
    toast(mode === "server" ? "Launched in Server Mode (noVNC ready)" : "Browser launched");
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-stop").addEventListener("click", async () => {
  if (!state.selectedId) return;
  await api("/api/profiles/" + state.selectedId + "/stop", { method: "POST" });
  toast("Browser stopped");
  await loadAll();
});

async function runAuditAction(compareRestart) {
  if (!state.selectedId) return;
  toast(compareRestart ? "Running cross-restart audit..." : "Running local audit...");
  try {
    const res = await api("/api/profiles/" + state.selectedId + "/audit", {
      method: "POST",
      body: JSON.stringify({ compare_restart: compareRestart }),
    });
    state.selectedAudit = res.audit;
    renderAudit(res.audit);
    toast("Audit completed");
  } catch (err) {
    toast(err.message);
  }
}

document.getElementById("btn-run-audit").addEventListener("click", () => runAuditAction(false));
document.getElementById("btn-run-audit-restart").addEventListener("click", () => runAuditAction(true));
document.getElementById("btn-download-audit").addEventListener("click", () => {
  if (!state.selectedAudit) return;
  const blob = new Blob([JSON.stringify(state.selectedAudit, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "persona-forge-audit-" + (state.selectedId || "report") + ".json";
  a.click();
});

document.getElementById("btn-export-cookies").addEventListener("click", async () => {
  if (!state.selectedId) return;
  const fmt = document.getElementById("cookie-format").value;
  try {
    const res = await api("/api/profiles/" + state.selectedId + "/cookies?format=" + fmt);
    document.getElementById("cookie-textarea").value =
      fmt === "netscape" ? res.data : JSON.stringify(res.data, null, 2);
    toast("Exported " + res.count + " cookie(s)");
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-import-cookies").addEventListener("click", async () => {
  if (!state.selectedId) return;
  const fmt = document.getElementById("cookie-format").value;
  const raw = document.getElementById("cookie-textarea").value.trim();
  if (!raw) return toast("Paste cookie data first");
  try {
    const res = await api("/api/profiles/" + state.selectedId + "/cookies/import", {
      method: "POST",
      body: JSON.stringify({ format: fmt, data: raw }),
    });
    toast("Imported " + res.imported + " cookie(s)");
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("proxy-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.selectedId) return;
  const pw = document.getElementById("px-pass").value;
  const payload = {
    proxy: {
      enabled: document.getElementById("px-enabled").checked,
      scheme: document.getElementById("px-scheme").value,
      host: document.getElementById("px-host").value.trim(),
      port: Number(document.getElementById("px-port").value || 0),
      username: document.getElementById("px-user").value.trim() || null,
      ...(pw ? { password: pw } : {}),
    },
  };
  try {
    await api("/api/profiles/" + state.selectedId, { method: "PUT", body: JSON.stringify(payload) });
    toast("Proxy settings saved (encrypted at rest)");
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-probe-proxy").addEventListener("click", async () => {
  if (!state.selectedId) return;
  try {
    await api("/api/profiles/" + state.selectedId + "/probe-proxy", { method: "POST" });
    toast("Proxy GeoIP probe complete");
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

loadAll();
