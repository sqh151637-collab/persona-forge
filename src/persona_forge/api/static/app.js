const state = {
  profiles: [],
  engines: [],
  selectedId: null,
  selectedYaml: "",
  search: "",
};

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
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
  window.__toastTimer = setTimeout(() => el.classList.add("hidden"), 3200);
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

  state.engines = engRes.engines || [];
  document.getElementById("engine-pills").innerHTML = state.engines
    .map(
      (e) =>
        '<span class="pill ' +
        (e.available ? "pill-pass" : "pill-neutral") +
        '" title="' +
        escapeHtml(e.note) +
        '">' +
        escapeHtml(e.display_name) +
        (e.available ? " · Ready" : " · Phase 2") +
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
  const pass = total - blocked;
  document.getElementById("kpi-total").textContent = String(total);
  document.getElementById("kpi-running").textContent = String(running);
  document.getElementById("kpi-pass").textContent = String(pass);
  document.getElementById("kpi-blocked").textContent = String(blocked);
}

function renderProfileList() {
  const q = state.search.trim().toLowerCase();
  const filtered = state.profiles.filter((p) => {
    if (!q) return true;
    return (
      p.name.toLowerCase().includes(q) ||
      p.id.toLowerCase().includes(q) ||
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
      const proxyLabel = p.proxy?.enabled
        ? p.proxy.scheme + "://" + p.proxy.host + ":" + p.proxy.port
        : "Direct";
      return (
        '<div class="profile-row ' +
        (p.id === state.selectedId ? "selected" : "") +
        '" data-id="' +
        escapeHtml(p.id) +
        '">' +
        '<div class="profile-main">' +
        '<div class="profile-name-line">' +
        '<span class="profile-name">' +
        escapeHtml(p.name) +
        "</span>" +
        '<span class="profile-id">' +
        escapeHtml(p.id) +
        "</span>" +
        "</div>" +
        '<div class="profile-sub">' +
        "<span>OS: <b>" +
        escapeHtml(p.identity.os) +
        "</b></span>" +
        "<span>Engine: <b>" +
        escapeHtml(p.engine) +
        "</b></span>" +
        "<span>TZ: " +
        escapeHtml(p.identity.timezone) +
        "</span>" +
        "<span>Proxy: " +
        escapeHtml(proxyLabel) +
        "</span>" +
        "</div>" +
        "</div>" +
        '<div class="profile-right">' +
        '<span class="pill ' +
        statusPillClass(vStatus) +
        '">' +
        escapeHtml(vLabel) +
        "</span>" +
        (isRunning
          ? '<span class="pill pill-pass">Running' +
            (p.runtime.relay_port ? " :" + p.runtime.relay_port : "") +
            "</span>"
          : '<span class="pill pill-neutral">Stopped</span>') +
        '<button class="btn btn-danger btn-sm btn-del" data-del="' +
        escapeHtml(p.id) +
        '">Delete</button>' +
        "</div>" +
        "</div>"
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
      await loadAll();
    });
  });
}

async function selectProfile(id) {
  state.selectedId = id;
  const res = await api("/api/profiles/" + id);
  const p = res.profile;
  state.selectedYaml = res.identity_yaml || "";

  document.getElementById("detail-empty").classList.add("hidden");
  document.getElementById("detail-content").classList.remove("hidden");

  document.getElementById("detail-name").textContent = p.name;
  document.getElementById("detail-meta").textContent =
    p.id + " · seed: " + p.identity.seed + " · " + p.identity.os + " / " + p.engine;

  const isRunning = p.runtime?.status === "running";
  const rtPill = document.getElementById("detail-runtime-pill");
  rtPill.textContent = isRunning
    ? "Running" + (p.runtime.relay_port ? " · Relay 127.0.0.1:" + p.runtime.relay_port : "")
    : "Stopped";
  rtPill.className = "pill " + (isRunning ? "pill-pass" : "pill-neutral");

  document.getElementById("btn-launch").classList.toggle("hidden", isRunning);
  document.getElementById("btn-stop").classList.toggle("hidden", !isRunning);

  // Consistency rules
  const v = p.validation;
  const banner = document.getElementById("validation-banner");
  if (v) {
    banner.className = "validation-banner " + v.overall_status;
    banner.textContent = v.can_launch
      ? "Launch Allowed — " + v.pass_count + " passed, " + v.warn_count + " warnings, 0 blocked."
      : "Launch Blocked — " + v.block_count + " rule(s) failed consistency checks. Resolve before launching.";

    document.getElementById("rules-list").innerHTML = v.rules
      .map(
        (r) =>
          '<div class="rule-item">' +
          '<div class="rule-top">' +
          '<div><span class="rule-name">' +
          escapeHtml(r.name) +
          '</span> <span class="rule-id">(' +
          escapeHtml(r.id) +
          ")</span></div>" +
          '<span class="pill ' +
          statusPillClass(r.status) +
          '">' +
          escapeHtml(r.status.toUpperCase()) +
          "</span>" +
          "</div>" +
          '<div class="rule-reason">' +
          escapeHtml(r.reason) +
          "</div>" +
          "</div>"
      )
      .join("");
  }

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
    .map(
      ([k, val]) =>
        '<div class="kv-box"><div class="kv-k">' +
        escapeHtml(k) +
        '</div><div class="kv-v">' +
        escapeHtml(val) +
        "</div></div>"
    )
    .join("");
  document.getElementById("identity-yaml").textContent = state.selectedYaml;

  // Proxy form
  document.getElementById("px-enabled").checked = Boolean(p.proxy?.enabled);
  document.getElementById("px-scheme").value = p.proxy?.scheme || "http";
  document.getElementById("px-host").value = p.proxy?.host || "";
  document.getElementById("px-port").value = p.proxy?.port || "";
  document.getElementById("px-user").value = p.proxy?.username || "";
  document.getElementById("px-pass").value = "";
  document.getElementById("px-pass").placeholder = p.proxy?.has_password
    ? "•••••••• (stored encrypted)"
    : "Enter password (stored encrypted)";

  const geoCard = document.getElementById("geoip-card");
  if (p.geoip) {
    geoCard.classList.remove("hidden");
    geoCard.innerHTML = p.geoip.ok
      ? "<b>Exit IP:</b> " +
        escapeHtml(p.geoip.exit_ip) +
        " · <b>Location:</b> " +
        escapeHtml([p.geoip.city, p.geoip.region, p.geoip.country_code].filter(Boolean).join(", ")) +
        "<br/><b>Suggested TZ:</b> " +
        escapeHtml(p.geoip.suggested_timezone || "—") +
        " · <b>Suggested Locale:</b> " +
        escapeHtml(p.geoip.suggested_locale || "—")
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
  try {
    await api("/api/profiles/" + state.selectedId + "/launch", {
      method: "POST",
      body: JSON.stringify({ headless: true }),
    });
    toast("Browser launched");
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
    await api("/api/profiles/" + state.selectedId, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    toast("Proxy settings saved (password encrypted at rest)");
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
