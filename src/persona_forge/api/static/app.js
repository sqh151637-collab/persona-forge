// persona-forge Web UI (v0.2.2) — zh-CN default with 中文 / EN toggle
const I18N = {
  zh: {
    title: "persona-forge v0.2 — 一致性优先的指纹浏览器管理平台",
    brandSub: "一致性优先的指纹浏览器管理平台",
    serverMode: "服务器模式",
    serverModeReady: "服务器模式 · 就绪",
    serverModeMissing: "服务器模式 · 缺少依赖",
    checking: "检测中…",
    needLogin: "需 Token 登录",
    tokenAuth: "Token 鉴权",
    loopbackOnly: "仅本机回环",
    logout: "退出登录",
    loggedOut: "已退出登录",
    newProfile: "+ 新建环境",
    kpiTotal: "环境总数",
    kpiRunning: "运行中",
    kpiPass: "校验通过",
    kpiBlocked: "校验拦截",
    profiles: "环境列表",
    searchPlaceholder: "按名称、引擎、种子、系统筛选…",
    refresh: "刷新",
    guideTitle: "快速上手（4 步）",
    guide1: "点击右上角 <b>「+ 新建环境」</b>，选择 <code>Clearcote (Chromium)</code> 或 <code>Camoucat (Firefox)</code> 引擎，自动生成一致的指纹身份。",
    guide2: "在右侧 <b>「代理设置」</b> 填入 HTTP/SOCKS5 代理地址与账密，点击探测出口 IP 自动对齐时区与语言（断代理自动防泄漏）。",
    guide3: "确认 <b>「一致性校验」</b> 全绿后，启动模式选 <b>服务器模式 (noVNC)</b> 并点击 <b>「启动」</b>，再点 <b>「远程浏览」</b> 即可在网页里直接操作浏览器。",
    guide4: "在 <b>「指纹审计」</b> 可一键自检并导出 JSON 报告，在 <b>「Cookie 管理」</b> 支持 JSON / Netscape 导入导出。",
    stopped: "已停止",
    running: "运行中",
    launchMode: "启动模式",
    modeServer: "服务器模式 (noVNC)",
    modeLocal: "本机模式",
    launch: "启动",
    remoteView: "远程浏览 (Remote View)",
    stop: "停止",
    tabConsistency: "一致性校验",
    tabAudit: "指纹审计",
    tabCookies: "Cookie 管理",
    tabIdentity: "身份配置",
    tabProxy: "代理设置",
    revalidate: "重新校验",
    runAudit: "运行审计",
    runAuditRestart: "审计 + 重启对比",
    exportJson: "导出 JSON",
    auditEmpty: "暂无审计报告。点击「运行审计」检查 navigator、WebGL、Canvas、Audio、WebRTC、Worker 与 iframe 的一致性。",
    fmtJson: "JSON 格式",
    fmtNetscape: "Netscape 格式",
    exportCookies: "导出 Cookie",
    importCookies: "导入 Cookie",
    cookieHint: "Cookie 按环境隔离保存，绝不会写入服务器日志。",
    cookiePlaceholder: "粘贴 JSON 数组 [{\"name\":\"sid\",\"value\":\"...\",\"domain\":\".example.com\",\"path\":\"/\"}] 或 Netscape cookie 文本…",
    yamlHeader: "声明式 <code>identity.yaml</code>",
    proxyEnable: "启用防泄漏本地代理中继（<code>127.0.0.1:&lt;port&gt;</code>，代理断开时自动阻断）",
    scheme: "协议",
    upstreamHost: "上游代理地址",
    hostPlaceholder: "127.0.0.1 或 proxy.example.com",
    port: "端口",
    usernameOpt: "用户名（可选）",
    passwordKeep: "密码（加密存储；留空则保持原密码）",
    save: "保存",
    probeProxy: "测试代理 / 探测出口 IP",
    createTitle: "新建环境（确定性种子）",
    profileName: "环境名称",
    namePlaceholder: "例如 us-research-01",
    seed: "确定性种子",
    seedPlaceholder: "留空则自动生成",
    randomSeed: "随机生成种子",
    targetOs: "目标系统",
    timezone: "时区",
    locale: "语言区域",
    engineAdapter: "浏览器引擎",
    cancel: "取消",
    createProfile: "创建环境",
    authTitle: "输入访问令牌 (Token)",
    authHint: "请输入服务器上 <code>/opt/persona-forge/.env</code> 文件中的 <code>PERSONA_FORGE_TOKEN</code>。登录后令牌仅保存在浏览器的 HttpOnly 会话 Cookie 中。",
    authLabel: "访问令牌",
    authPlaceholder: "粘贴访问令牌…",
    login: "登录",
    invalidToken: "令牌无效，请检查后重新输入。",
    signedIn: "登录成功",
    engineReady: "就绪",
    engineInstall: "未安装",
    noProfiles: "还没有环境",
    noProfilesSub: "点击右上角「+ 新建环境」创建第一个指纹浏览器环境。",
    loginFirst: "请先登录后查看环境列表。",
    delete: "删除",
    confirmDelete: "确定删除环境「{name}」吗？",
    deleted: "环境已删除",
    created: "已创建环境 {name}",
    engine: "引擎",
    os: "系统",
    tz: "时区",
    proxy: "代理",
    direct: "直连",
    pass: "通过",
    warn: "警告",
    block: "拦截",
    unchecked: "未校验",
    blockedN: "{n} 项拦截",
    novnc: "noVNC",
    relay: "中继",
    server: "服务器",
    launchAllowed: "允许启动 — 通过 {p} 项，警告 {w} 项，拦截 0 项。",
    launchBlocked: "禁止启动 — {n} 项规则未通过一致性校验。",
    revalidated: "一致性校验完成",
    launchedServer: "已在服务器模式启动，点击「远程浏览」即可操作",
    launchedLocal: "浏览器已启动",
    stoppedToast: "浏览器已停止",
    auditRunning: "正在运行本地审计…",
    auditRestartRunning: "正在运行跨重启对比审计…",
    auditDone: "审计完成",
    workerIframe: "Worker / iframe 一致性",
    workerOk: "Worker 一致",
    workerBad: "Worker 不一致",
    iframeOk: "iframe 一致",
    iframeBad: "iframe 不一致",
    stability: "跨重启稳定性",
    stable: "稳定（0 漂移）",
    drifted: "{n} 个字段发生漂移",
    baseline: "已记录基线",
    webrtcGuard: "WebRTC UDP 防泄漏",
    webrtcOk: "已防护（0 个本机 IP）",
    webrtcLeak: "检测到泄漏",
    canvasAudio: "Canvas / Audio 哈希",
    exported: "已导出 {n} 条 Cookie",
    imported: "已导入 {n} 条 Cookie",
    pasteFirst: "请先粘贴 Cookie 数据",
    proxySaved: "代理设置已保存（加密存储）",
    probeDone: "代理出口 IP 探测完成",
    exitIp: "出口 IP",
    geoipProbe: "GeoIP 探测",
    unavailable: "不可用",
    pwStored: "••••••••（已加密存储）",
    pwEnter: "输入密码（加密存储）",
    kvPlatform: "平台 / OSCPU",
    kvScreen: "屏幕 / DPR",
    kvHardware: "硬件",
    kvTzLocale: "时区 / 语言",
    kvWebgl: "WebGL GPU",
    kvWebrtc: "WebRTC 策略",
    cores: "核",
    requestFailed: "请求失败",
  },
  en: {
    title: "persona-forge v0.2 — Consistency-First Fingerprint Browser Platform",
    brandSub: "Consistency-First Fingerprint Browser Platform",
    serverMode: "Server Mode",
    serverModeReady: "Server Mode · Ready",
    serverModeMissing: "Server Mode · Missing deps",
    checking: "Checking…",
    needLogin: "Token login required",
    tokenAuth: "Token Auth",
    loopbackOnly: "Loopback only",
    logout: "Log out",
    loggedOut: "Logged out",
    newProfile: "+ New Profile",
    kpiTotal: "Total Profiles",
    kpiRunning: "Running",
    kpiPass: "Validation Passed",
    kpiBlocked: "Validation Blocked",
    profiles: "Profiles",
    searchPlaceholder: "Filter by name, engine, seed, OS...",
    refresh: "Refresh",
    guideTitle: "Quick Start (4 steps)",
    guide1: "Click <b>“+ New Profile”</b> at the top right, choose <code>Clearcote (Chromium)</code> or <code>Camoucat (Firefox)</code>, and a consistent fingerprint identity is generated automatically.",
    guide2: "In <b>“Proxy”</b> on the right, enter an HTTP/SOCKS5 proxy and credentials, then probe the exit IP to align timezone and language (fail-closed if the proxy drops).",
    guide3: "Once <b>“Consistency”</b> is all green, choose <b>Server (noVNC)</b> as the launch mode, click <b>“Launch”</b>, then <b>“Remote View”</b> to control the browser right in the web page.",
    guide4: "Use <b>“Audit”</b> to run a one-click self-check and export a JSON report; <b>“Cookies”</b> supports JSON / Netscape import and export.",
    stopped: "Stopped",
    running: "Running",
    launchMode: "Launch Mode",
    modeServer: "Server (noVNC)",
    modeLocal: "Local",
    launch: "Launch",
    remoteView: "Remote View",
    stop: "Stop",
    tabConsistency: "Consistency",
    tabAudit: "Audit",
    tabCookies: "Cookies",
    tabIdentity: "Identity",
    tabProxy: "Proxy",
    revalidate: "Re-Validate",
    runAudit: "Run Local Audit",
    runAuditRestart: "Audit + Restart Diff",
    exportJson: "Export JSON",
    auditEmpty: "No audit report yet. Click \"Run Local Audit\" to verify navigator, WebGL, Canvas, Audio, WebRTC, Worker, and iframe consistency.",
    fmtJson: "JSON Format",
    fmtNetscape: "Netscape Jar",
    exportCookies: "Export Cookies",
    importCookies: "Import Cookies",
    cookieHint: "Cookies are isolated per profile and never written to server logs.",
    cookiePlaceholder: "Paste JSON array [{\"name\":\"sid\",\"value\":\"...\",\"domain\":\".example.com\",\"path\":\"/\"}] or Netscape cookie jar lines...",
    yamlHeader: "Declarative <code>identity.yaml</code>",
    proxyEnable: "Enable Fail-Closed Local Proxy Relay (<code>127.0.0.1:&lt;port&gt;</code>)",
    scheme: "Scheme",
    upstreamHost: "Upstream Host",
    hostPlaceholder: "127.0.0.1 or proxy.example.com",
    port: "Port",
    usernameOpt: "Username (optional)",
    passwordKeep: "Password (encrypted at rest; leave blank to keep existing)",
    save: "Save",
    probeProxy: "Probe Exit IP & GeoIP",
    createTitle: "Create Profile (Deterministic Seed)",
    profileName: "Profile Name",
    namePlaceholder: "e.g. us-research-01",
    seed: "Deterministic Seed",
    seedPlaceholder: "auto-generated if empty",
    randomSeed: "Random Seed",
    targetOs: "Target OS",
    timezone: "Timezone",
    locale: "Locale",
    engineAdapter: "Engine Adapter",
    cancel: "Cancel",
    createProfile: "Create Profile",
    authTitle: "Enter Access Token",
    authHint: "Enter <code>PERSONA_FORGE_TOKEN</code> from <code>/opt/persona-forge/.env</code> on the server. After login it is kept only in an HttpOnly session cookie.",
    authLabel: "Access Token",
    authPlaceholder: "Paste access token...",
    login: "Sign In",
    invalidToken: "Invalid token. Please check it and try again.",
    signedIn: "Signed in",
    engineReady: "Ready",
    engineInstall: "Install",
    noProfiles: "No profiles yet",
    noProfilesSub: "Click \"+ New Profile\" at the top right to create your first browser profile.",
    loginFirst: "Sign in to view profiles.",
    delete: "Delete",
    confirmDelete: "Delete profile \"{name}\"?",
    deleted: "Profile deleted",
    created: "Created profile {name}",
    engine: "Engine",
    os: "OS",
    tz: "TZ",
    proxy: "Proxy",
    direct: "Direct",
    pass: "PASS",
    warn: "WARN",
    block: "BLOCK",
    unchecked: "UNCHECKED",
    blockedN: "{n} BLOCKED",
    novnc: "noVNC",
    relay: "Relay",
    server: "Server",
    launchAllowed: "Launch Allowed — {p} passed, {w} warnings, 0 blocked.",
    launchBlocked: "Launch Blocked — {n} rule(s) failed consistency checks.",
    revalidated: "Consistency check completed",
    launchedServer: "Launched in Server Mode (noVNC ready)",
    launchedLocal: "Browser launched",
    stoppedToast: "Browser stopped",
    auditRunning: "Running local audit...",
    auditRestartRunning: "Running cross-restart audit...",
    auditDone: "Audit completed",
    workerIframe: "Worker / iframe Match",
    workerOk: "Worker OK",
    workerBad: "Worker Mismatch",
    iframeOk: "iframe OK",
    iframeBad: "iframe Mismatch",
    stability: "Cross-Restart Stability",
    stable: "STABLE (0 drift)",
    drifted: "{n} field(s) drifted",
    baseline: "Baseline captured",
    webrtcGuard: "WebRTC UDP Leak Guard",
    webrtcOk: "Protected (0 host IPs)",
    webrtcLeak: "Leak detected",
    canvasAudio: "Canvas / Audio Hash",
    exported: "Exported {n} cookie(s)",
    imported: "Imported {n} cookie(s)",
    pasteFirst: "Paste cookie data first",
    proxySaved: "Proxy settings saved (encrypted at rest)",
    probeDone: "Proxy GeoIP probe complete",
    exitIp: "Exit IP",
    geoipProbe: "GeoIP Probe",
    unavailable: "Unavailable",
    pwStored: "•••••••• (stored encrypted)",
    pwEnter: "Enter password (stored encrypted)",
    kvPlatform: "Platform / OSCPU",
    kvScreen: "Screen / DPR",
    kvHardware: "Hardware",
    kvTzLocale: "Timezone / Locale",
    kvWebgl: "WebGL GPU",
    kvWebrtc: "WebRTC Policy",
    cores: "cores",
    requestFailed: "Request failed",
  },
};

const RULE_NAMES_ZH = {
  R01_UA_UACH_CONSISTENCY: "User-Agent 与 UA-CH 一致性",
  R02_UA_PLATFORM_MATCH: "操作系统与 navigator.platform 匹配",
  R03_OS_FONTS_MATCH: "操作系统与系统字体一致性",
  R04_OS_GPU_WEBGL_MATCH: "操作系统与 WebGL GPU 一致性",
  R05_SCREEN_GEOMETRY_PLAUSIBILITY: "屏幕尺寸与 DPR 合理性",
  R06_WINDOW_VS_SCREEN_BOUNDS: "窗口与屏幕边界",
  R07_HARDWARE_PLAUSIBILITY: "CPU 核心数与内存合理性",
  R08_TIMEZONE_FORMAT_AND_GEOIP: "时区有效性与代理 GeoIP 对齐",
  R09_LOCALE_ACCEPT_LANGUAGE_GEOIP: "语言区域与语言对齐",
  R10_WEBRTC_POLICY: "WebRTC 防泄漏策略",
  R11_PROXY_CONFIG_INTEGRITY: "代理凭据完整性",
  R12_ENGINE_COMPATIBILITY: "引擎与操作系统支持",
};

function readLang() {
  try {
    const v = localStorage.getItem("pf_lang");
    return v === "en" ? "en" : "zh";
  } catch (e) {
    return "zh";
  }
}

const state = {
  profiles: [],
  engines: [],
  selectedId: null,
  selectedYaml: "",
  selectedAudit: null,
  selectedProfile: null,
  search: "",
  lang: readLang(),
  health: null,
  authRequired: false,
  authenticated: false,
};

function t(key, vars) {
  const dict = I18N[state.lang] || I18N.zh;
  let s = dict[key] !== undefined ? dict[key] : (I18N.zh[key] !== undefined ? I18N.zh[key] : key);
  if (vars) {
    for (const [k, v] of Object.entries(vars)) s = s.split("{" + k + "}").join(String(v));
  }
  return s;
}

function applyI18n() {
  document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";
  document.title = t("title");
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-html]").forEach((el) => { el.innerHTML = t(el.dataset.i18nHtml); });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => { el.placeholder = t(el.dataset.i18nPlaceholder); });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => { el.title = t(el.dataset.i18nTitle); });
  document.getElementById("lang-zh").classList.toggle("active", state.lang === "zh");
  document.getElementById("lang-en").classList.toggle("active", state.lang === "en");
  renderTopbar();
  renderProfileList();
  if (state.selectedProfile && state.selectedId) renderDetail(state.selectedProfile);
  const errEl = document.getElementById("auth-error");
  if (errEl && !errEl.classList.contains("hidden")) errEl.textContent = t("invalidToken");
}

function setLang(lang) {
  state.lang = lang === "en" ? "en" : "zh";
  try { localStorage.setItem("pf_lang", state.lang); } catch (e) {}
  applyI18n();
}

function showAuthModal() {
  const el = document.getElementById("auth-modal-backdrop");
  if (el) el.classList.remove("hidden");
  const input = document.getElementById("auth-token-input");
  if (input) setTimeout(() => input.focus(), 30);
}

function hideAuthModal() {
  const el = document.getElementById("auth-modal-backdrop");
  if (el) el.classList.add("hidden");
  const errEl = document.getElementById("auth-error");
  if (errEl) errEl.classList.add("hidden");
}

async function api(path, opts = {}) {
  const res = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (res.status === 401 && path !== "/api/auth/session") {
    state.authenticated = false;
    state.authRequired = true;
    renderTopbar();
    showAuthModal();
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail || t("requestFailed") + " (" + res.status + ")");
    err.status = res.status;
    throw err;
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

function statusLabel(status) {
  if (status === "pass") return t("pass");
  if (status === "warn") return t("warn");
  if (status === "block") return t("block");
  return String(status || "").toUpperCase();
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderTopbar() {
  const h = state.health;
  const secPill = document.getElementById("security-pill");
  const smPill = document.getElementById("server-mode-pill");
  const logoutBtn = document.getElementById("btn-logout");

  if (h) {
    const smReady = Boolean(h.server_mode?.ready);
    smPill.textContent = smReady ? t("serverModeReady") : t("serverModeMissing");
    smPill.className = "pill " + (smReady ? "pill-pass" : "pill-warn");
  } else {
    smPill.textContent = t("serverMode");
    smPill.className = "pill pill-neutral";
  }

  if (state.authRequired && !state.authenticated) {
    secPill.textContent = t("needLogin");
    secPill.className = "pill pill-warn";
  } else if (h && h.token_required) {
    secPill.textContent = t("tokenAuth");
    secPill.className = "pill pill-pass";
  } else if (h) {
    secPill.textContent = t("loopbackOnly");
    secPill.className = "pill pill-pass";
  } else {
    secPill.textContent = t("checking");
    secPill.className = "pill pill-neutral";
  }

  logoutBtn.classList.toggle("hidden", !(state.authRequired && state.authenticated));

  document.getElementById("engine-pills").innerHTML = state.engines
    .map(
      (e) =>
        '<span class="pill ' +
        (e.available ? "pill-pass" : "pill-warn") +
        '" title="' +
        escapeHtml(e.note) +
        '">' +
        escapeHtml(e.display_name) +
        " · " +
        (e.available ? t("engineReady") : t("engineInstall")) +
        "</span>"
    )
    .join("");
}

async function loadHealth() {
  const res = await fetch("/api/health", { credentials: "same-origin", cache: "no-store" });
  state.health = await res.json();
  return state.health;
}

async function loadEngines() {
  try {
    const engRes = await api("/api/engines");
    state.engines = engRes.engines || [];
  } catch (e) {
    state.engines = [];
  }
}

async function boot() {
  applyI18n();
  let health = null;
  try {
    health = await loadHealth();
  } catch (e) {
    health = null;
  }
  state.authRequired = Boolean(health && health.token_required);

  if (state.authRequired) {
    // Probe auth explicitly so the sign-in modal is shown immediately on 401.
    const probe = await fetch("/api/profiles", { credentials: "same-origin", cache: "no-store" });
    if (probe.status === 401) {
      state.authenticated = false;
      state.profiles = [];
      renderTopbar();
      renderKpis();
      renderProfileList();
      showAuthModal();
      return;
    }
    state.authenticated = probe.ok;
  } else {
    state.authenticated = true;
  }
  renderTopbar();
  await loadAll();
}

async function loadAll() {
  if (!state.health) {
    try { await loadHealth(); } catch (e) {}
  }
  await loadEngines();
  let profRes;
  try {
    profRes = await api("/api/profiles");
  } catch (e) {
    renderTopbar();
    return;
  }
  state.authenticated = true;

  state.profiles = profRes.profiles || [];
  renderTopbar();
  renderKpis();
  renderProfileList();

  if (state.selectedId && state.profiles.some((p) => p.id === state.selectedId)) {
    await selectProfile(state.selectedId);
  } else if (state.profiles.length > 0 && !state.selectedId) {
    await selectProfile(state.profiles[0].id);
  } else {
    state.selectedId = null;
    state.selectedProfile = null;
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
    const sub = state.authRequired && !state.authenticated ? t("loginFirst") : t("noProfilesSub");
    container.innerHTML =
      '<div class="empty-state"><div class="empty-title">' + escapeHtml(t("noProfiles")) + '</div><div class="empty-sub">' + escapeHtml(sub) + "</div></div>";
    return;
  }

  container.innerHTML = filtered
    .map((p) => {
      const v = p.validation;
      const vStatus = v ? v.overall_status : "neutral";
      const vLabel = v
        ? v.can_launch
          ? v.pass_count + "/" + v.rules.length + " " + statusLabel(vStatus)
          : t("blockedN", { n: v.block_count })
        : t("unchecked");
      const isRunning = p.runtime?.status === "running";
      const runTag = isRunning
        ? (p.runtime.mode === "server" ? t("novnc") + " :" + p.runtime.novnc_port : t("running") + (p.runtime.relay_port ? " :" + p.runtime.relay_port : ""))
        : t("stopped");
      const proxyLabel = p.proxy?.enabled ? p.proxy.scheme + "://" + p.proxy.host + ":" + p.proxy.port : t("direct");
      return (
        '<div class="profile-row ' + (p.id === state.selectedId ? "selected" : "") + '" data-id="' + escapeHtml(p.id) + '">' +
        '<div class="profile-main">' +
        '<div class="profile-name-line">' +
        '<span class="profile-name">' + escapeHtml(p.name) + "</span>" +
        '<span class="profile-id">' + escapeHtml(p.id) + "</span>" +
        "</div>" +
        '<div class="profile-sub">' +
        "<span>" + escapeHtml(t("engine")) + ": <b>" + escapeHtml(p.engine) + "</b></span>" +
        "<span>" + escapeHtml(t("os")) + ": <b>" + escapeHtml(p.identity.os) + "</b></span>" +
        "<span>" + escapeHtml(t("tz")) + ": " + escapeHtml(p.identity.timezone) + "</span>" +
        "<span>" + escapeHtml(t("proxy")) + ": " + escapeHtml(proxyLabel) + "</span>" +
        "</div></div>" +
        '<div class="profile-right">' +
        '<span class="pill ' + statusPillClass(vStatus) + '">' + escapeHtml(vLabel) + "</span>" +
        '<span class="pill ' + (isRunning ? "pill-pass" : "pill-neutral") + '">' + escapeHtml(runTag) + "</span>" +
        '<button class="btn btn-danger btn-sm btn-del" data-del="' + escapeHtml(p.id) + '">' + escapeHtml(t("delete")) + "</button>" +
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
      const prof = state.profiles.find((p) => p.id === id);
      if (!window.confirm(t("confirmDelete", { name: prof ? prof.name : id }))) return;
      try {
        await api("/api/profiles/" + id, { method: "DELETE" });
        if (state.selectedId === id) state.selectedId = null;
        toast(t("deleted"));
        await loadAll();
      } catch (err) {
        toast(err.message);
      }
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
    [t("workerIframe"), (c.worker_matches ? t("workerOk") : t("workerBad")) + " · " + (c.iframe_matches ? t("iframeOk") : t("iframeBad"))],
    [t("stability"), stab.has_baseline ? (stab.stable ? t("stable") : t("drifted", { n: (stab.changed_fields || []).length })) : t("baseline")],
    [t("webrtcGuard"), webrtc.non_proxied_udp_blocked ? t("webrtcOk") : t("webrtcLeak")],
    [t("canvasAudio"), (audit.canvas?.hash || "—").slice(0, 12) + " / " + (audit.audio?.hash || "—").slice(0, 12)],
  ];
  document.getElementById("audit-summary-grid").innerHTML = kv
    .map(([k, val]) => '<div class="kv-box"><div class="kv-k">' + escapeHtml(k) + '</div><div class="kv-v">' + escapeHtml(val) + "</div></div>")
    .join("");
  document.getElementById("audit-json").textContent = JSON.stringify(audit, null, 2);
}

async function selectProfile(id) {
  state.selectedId = id;
  const res = await api("/api/profiles/" + id);
  state.selectedProfile = res.profile;
  state.selectedYaml = res.identity_yaml || "";
  state.selectedAudit = res.latest_audit || null;
  renderDetail(res.profile);
}

function renderDetail(p) {
  document.getElementById("detail-empty").classList.add("hidden");
  document.getElementById("detail-content").classList.remove("hidden");

  document.getElementById("detail-name").textContent = p.name;
  document.getElementById("detail-meta").textContent =
    p.id + " · " + t("seed") + ": " + p.identity.seed + " · " + p.identity.os + " / " + p.engine;

  const isRunning = p.runtime?.status === "running";
  const rtPill = document.getElementById("detail-runtime-pill");
  rtPill.textContent = isRunning
    ? (p.runtime.mode === "server" ? t("server") + " " + p.runtime.display + " · noVNC :" + p.runtime.novnc_port : t("running") + (p.runtime.relay_port ? " · " + t("relay") + " :" + p.runtime.relay_port : ""))
    : t("stopped");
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

  const v = p.validation;
  const banner = document.getElementById("validation-banner");
  if (v) {
    banner.className = "validation-banner " + v.overall_status;
    banner.textContent = v.can_launch
      ? t("launchAllowed", { p: v.pass_count, w: v.warn_count })
      : t("launchBlocked", { n: v.block_count });

    document.getElementById("rules-list").innerHTML = v.rules
      .map((r) => {
        const name = state.lang === "zh" && RULE_NAMES_ZH[r.id] ? RULE_NAMES_ZH[r.id] : r.name;
        return (
          '<div class="rule-item"><div class="rule-top"><div><span class="rule-name">' +
          escapeHtml(name) +
          '</span> <span class="rule-id">(' + escapeHtml(r.id) + ')</span></div>' +
          '<span class="pill ' + statusPillClass(r.status) + '">' + escapeHtml(statusLabel(r.status)) + "</span></div>" +
          '<div class="rule-reason">' + escapeHtml(r.reason) + "</div></div>"
        );
      })
      .join("");
  }

  renderAudit(state.selectedAudit);

  const idObj = p.identity;
  const kv = [
    [t("kvPlatform"), idObj.platform + " (" + idObj.oscpu + ")"],
    [t("kvScreen"), idObj.screen.width + "×" + idObj.screen.height + " @ " + idObj.screen.device_pixel_ratio + "x"],
    [t("kvHardware"), idObj.hardware.concurrency + " " + t("cores") + " · " + idObj.hardware.device_memory + " GB RAM"],
    [t("kvTzLocale"), idObj.timezone + " · " + idObj.locale],
    [t("kvWebgl"), idObj.webgl.vendor + " — " + idObj.webgl.renderer],
    [t("kvWebrtc"), idObj.webrtc_policy],
  ];
  document.getElementById("identity-grid").innerHTML = kv
    .map(([k, val]) => '<div class="kv-box"><div class="kv-k">' + escapeHtml(k) + '</div><div class="kv-v">' + escapeHtml(val) + "</div></div>")
    .join("");
  document.getElementById("identity-yaml").textContent = state.selectedYaml;

  document.getElementById("px-enabled").checked = Boolean(p.proxy?.enabled);
  document.getElementById("px-scheme").value = p.proxy?.scheme || "http";
  document.getElementById("px-host").value = p.proxy?.host || "";
  document.getElementById("px-port").value = p.proxy?.port || "";
  document.getElementById("px-user").value = p.proxy?.username || "";
  document.getElementById("px-pass").value = "";
  document.getElementById("px-pass").placeholder = p.proxy?.has_password ? t("pwStored") : t("pwEnter");

  const geoCard = document.getElementById("geoip-card");
  if (p.geoip) {
    geoCard.classList.remove("hidden");
    geoCard.innerHTML = p.geoip.ok
      ? "<b>" + escapeHtml(t("exitIp")) + ":</b> " + escapeHtml(p.geoip.exit_ip) + " · <b>" + escapeHtml(t("tz")) + ":</b> " + escapeHtml(p.geoip.suggested_timezone || "—")
      : "<b>" + escapeHtml(t("geoipProbe")) + ":</b> " + escapeHtml(p.geoip.error || t("unavailable"));
  } else {
    geoCard.classList.add("hidden");
  }

  renderProfileList();
}

// Event wiring
document.getElementById("lang-zh").addEventListener("click", () => setLang("zh"));
document.getElementById("lang-en").addEventListener("click", () => setLang("en"));

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((tb) => tb.classList.remove("active"));
    document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
  });
});

document.getElementById("search-input").addEventListener("input", (e) => {
  state.search = e.target.value;
  renderProfileList();
});

document.getElementById("btn-refresh").addEventListener("click", () => boot());

document.getElementById("btn-new-profile").addEventListener("click", () => {
  if (state.authRequired && !state.authenticated) {
    showAuthModal();
    return;
  }
  document.getElementById("modal-backdrop").classList.remove("hidden");
});
const closeModal = () => document.getElementById("modal-backdrop").classList.add("hidden");
document.getElementById("btn-close-modal").addEventListener("click", closeModal);
document.getElementById("btn-cancel-modal").addEventListener("click", closeModal);

document.getElementById("btn-random-seed").addEventListener("click", () => {
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  document.getElementById("cr-seed").value = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
});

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
    toast(t("created", { name: res.profile.name }));
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-revalidate").addEventListener("click", async () => {
  if (!state.selectedId) return;
  try {
    await api("/api/profiles/" + state.selectedId + "/validate", { method: "POST" });
    toast(t("revalidated"));
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-launch").addEventListener("click", async () => {
  if (!state.selectedId) return;
  const mode = document.getElementById("launch-mode").value;
  try {
    await api("/api/profiles/" + state.selectedId + "/launch", {
      method: "POST",
      body: JSON.stringify({ headless: mode !== "server", mode }),
    });
    toast(mode === "server" ? t("launchedServer") : t("launchedLocal"));
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-stop").addEventListener("click", async () => {
  if (!state.selectedId) return;
  try {
    await api("/api/profiles/" + state.selectedId + "/stop", { method: "POST" });
    toast(t("stoppedToast"));
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

async function runAuditAction(compareRestart) {
  if (!state.selectedId) return;
  toast(compareRestart ? t("auditRestartRunning") : t("auditRunning"));
  try {
    const res = await api("/api/profiles/" + state.selectedId + "/audit", {
      method: "POST",
      body: JSON.stringify({ compare_restart: compareRestart }),
    });
    state.selectedAudit = res.audit;
    renderAudit(res.audit);
    toast(t("auditDone"));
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
    toast(t("exported", { n: res.count }));
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-import-cookies").addEventListener("click", async () => {
  if (!state.selectedId) return;
  const fmt = document.getElementById("cookie-format").value;
  const raw = document.getElementById("cookie-textarea").value.trim();
  if (!raw) return toast(t("pasteFirst"));
  try {
    const res = await api("/api/profiles/" + state.selectedId + "/cookies/import", {
      method: "POST",
      body: JSON.stringify({ format: fmt, data: raw }),
    });
    toast(t("imported", { n: res.imported }));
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
    toast(t("proxySaved"));
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("btn-probe-proxy").addEventListener("click", async () => {
  if (!state.selectedId) return;
  try {
    await api("/api/profiles/" + state.selectedId + "/probe-proxy", { method: "POST" });
    toast(t("probeDone"));
    await loadAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("auth-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("auth-token-input");
  const errEl = document.getElementById("auth-error");
  const token = input.value.trim();
  if (!token) return;
  try {
    await api("/api/auth/session", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
    input.value = "";
    state.authenticated = true;
    hideAuthModal();
    toast(t("signedIn"));
    await loadAll();
  } catch (err) {
    errEl.textContent = err.status === 401 ? t("invalidToken") : err.message;
    errEl.classList.remove("hidden");
    input.select();
  }
});

document.getElementById("btn-logout").addEventListener("click", async () => {
  try {
    await api("/api/auth/logout", { method: "POST" });
  } catch (e) {}
  state.authenticated = false;
  state.profiles = [];
  state.engines = [];
  state.selectedId = null;
  state.selectedProfile = null;
  document.getElementById("detail-empty").classList.remove("hidden");
  document.getElementById("detail-content").classList.add("hidden");
  renderKpis();
  renderProfileList();
  renderTopbar();
  toast(t("loggedOut"));
  if (state.authRequired) showAuthModal();
});

boot();
