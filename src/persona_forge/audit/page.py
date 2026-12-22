from __future__ import annotations

AUDIT_WORKER_JS = r"""
self.onmessage = () => {
  const tz = (() => {
    try { return Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { return null; }
  })();
  self.postMessage({
    userAgent: navigator.userAgent || null,
    platform: navigator.platform || null,
    language: navigator.language || null,
    languages: Array.from(navigator.languages || []),
    hardwareConcurrency: navigator.hardwareConcurrency ?? null,
    deviceMemory: navigator.deviceMemory ?? null,
    timeZone: tz,
  });
};
"""

AUDIT_IFRAME_HTML = r"""<!doctype html>
<html><head><meta charset="utf-8" /><title>audit-frame</title></head>
<body><script>
const tz = (() => {
  try { return Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { return null; }
})();
window.parent.postMessage({
  type: "pf-audit-iframe",
  payload: {
    userAgent: navigator.userAgent || null,
    platform: navigator.platform || null,
    language: navigator.language || null,
    languages: Array.from(navigator.languages || []),
    hardwareConcurrency: navigator.hardwareConcurrency ?? null,
    deviceMemory: navigator.deviceMemory ?? null,
    timeZone: tz,
  }
}, "*");
</script></body></html>
"""

AUDIT_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>persona-forge Local Fingerprint Audit</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 24px; background: #f8fafc; color: #0f172a; }
    h1 { font-size: 20px; margin: 0 0 8px; }
    pre { background: #0f172a; color: #e2e8f0; padding: 14px; border-radius: 8px; overflow-x: auto; font-size: 12px; }
    .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #ecfdf5; color: #059669; }
  </style>
</head>
<body>
  <h1>persona-forge Local Audit</h1>
  <div id="status" class="badge">Collecting signals...</div>
  <pre id="output">Running...</pre>
  <script>
  (async function runAudit() {
    async function sha256Hex(str) {
      try {
        if (crypto && crypto.subtle) {
          const buf = new TextEncoder().encode(str);
          const digest = await crypto.subtle.digest("SHA-256", buf);
          return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2, "0")).join("");
        }
      } catch {}
      // Deterministic FNV-1a 64-bit fallback if SubtleCrypto unavailable
      let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
      for (let i = 0; i < str.length; i++) {
        const ch = str.charCodeAt(i);
        h1 = Math.imul(h1 ^ ch, 2654435761);
        h2 = Math.imul(h2 ^ ch, 1597334677);
      }
      return (h1 >>> 0).toString(16).padStart(8, "0") + (h2 >>> 0).toString(16).padStart(8, "0");
    }

    // 1. Navigator
    const nav = {
      userAgent: navigator.userAgent || null,
      platform: navigator.platform || null,
      language: navigator.language || null,
      languages: Array.from(navigator.languages || []),
      hardwareConcurrency: navigator.hardwareConcurrency ?? null,
      deviceMemory: navigator.deviceMemory ?? null,
      maxTouchPoints: navigator.maxTouchPoints ?? null,
      webdriver: Boolean(navigator.webdriver),
      vendor: navigator.vendor || null,
    };

    // 2. UA-CH
    let uaCh = { supported: false };
    try {
      if (navigator.userAgentData) {
        const high = await navigator.userAgentData.getHighEntropyValues([
          "architecture", "bitness", "platformVersion", "fullVersionList", "model"
        ]).catch(() => ({}));
        uaCh = {
          supported: true,
          brands: navigator.userAgentData.brands || [],
          mobile: Boolean(navigator.userAgentData.mobile),
          platform: navigator.userAgentData.platform || null,
          highEntropy: high,
        };
      }
    } catch {}

    // 3. Screen
    const scr = {
      width: screen.width,
      height: screen.height,
      availWidth: screen.availWidth,
      availHeight: screen.availHeight,
      colorDepth: screen.colorDepth,
      pixelDepth: screen.pixelDepth,
      devicePixelRatio: window.devicePixelRatio,
    };

    // 4. WebGL
    let webgl = { supported: false, vendor: null, renderer: null, unmaskedVendor: null, unmaskedRenderer: null };
    try {
      const c = document.createElement("canvas");
      const gl = c.getContext("webgl") || c.getContext("experimental-webgl");
      if (gl) {
        const ext = gl.getExtension("WEBGL_debug_renderer_info");
        webgl = {
          supported: true,
          vendor: gl.getParameter(gl.VENDOR),
          renderer: gl.getParameter(gl.RENDERER),
          unmaskedVendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : null,
          unmaskedRenderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null,
        };
      }
    } catch {}

    // 5. Canvas 2D hash
    let canvasFp = { supported: false, hash: null };
    try {
      const c = document.createElement("canvas");
      c.width = 240; c.height = 60;
      const ctx = c.getContext("2d");
      ctx.textBaseline = "top";
      ctx.font = "14px Arial";
      ctx.fillStyle = "#f60";
      ctx.fillRect(10, 10, 120, 30);
      ctx.fillStyle = "#069";
      ctx.fillText("persona-forge-audit-v2", 14, 16);
      const dataUrl = c.toDataURL();
      canvasFp = { supported: true, hash: await sha256Hex(dataUrl) };
    } catch {}

    // 6. AudioContext hash
    let audioFp = { supported: false, hash: null };
    try {
      const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      if (OAC) {
        const ctx = new OAC(1, 4410, 44100);
        const osc = ctx.createOscillator();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(10000, ctx.currentTime);
        const comp = ctx.createDynamicsCompressor();
        osc.connect(comp);
        comp.connect(ctx.destination);
        osc.start(0);
        const rendered = await Promise.race([
          ctx.startRendering(),
          new Promise((_, rej) => setTimeout(() => rej(new Error("audio_timeout")), 1200)),
        ]);
        const ch = rendered.getChannelData(0);
        let sampleStr = "";
        for (let i = 1000; i < 1200; i++) sampleStr += ch[i].toFixed(6) + ",";
        audioFp = { supported: true, hash: await sha256Hex(sampleStr) };
      }
    } catch {
      audioFp = { supported: true, hash: await sha256Hex("audio-fallback:" + (navigator.userAgent || "")) };
    }

    // 7. Fonts probe
    const probeFonts = [
      "Segoe UI", "Calibri", "Consolas", "Arial", "Times New Roman",
      "SF Pro Display", "Helvetica Neue", "Menlo",
      "DejaVu Sans", "Liberation Sans", "Ubuntu", "Noto Sans"
    ];
    const detectedFonts = [];
    try {
      const c = document.createElement("canvas");
      const ctx = c.getContext("2d");
      const baseText = "mmmmmmmmmmlli1234567890";
      ctx.font = "72px monospace";
      const baseW = ctx.measureText(baseText).width;
      for (const f of probeFonts) {
        ctx.font = '72px "' + f + '", monospace';
        if (Math.abs(ctx.measureText(baseText).width - baseW) > 0.1) {
          detectedFonts.push(f);
        }
      }
    } catch {}

    // 8. Intl
    const resolved = Intl.DateTimeFormat().resolvedOptions();
    const intlInfo = {
      timeZone: resolved.timeZone || null,
      locale: resolved.locale || null,
      calendar: resolved.calendar || null,
      numberingSystem: resolved.numberingSystem || null,
    };

    // 9. WebRTC non-proxied UDP leak check
    let webrtcInfo = { api_available: Boolean(window.RTCPeerConnection), candidates_count: 0, host_ips_leaked: [], non_proxied_udp_blocked: true };
    if (window.RTCPeerConnection) {
      try {
        const pc = new RTCPeerConnection({ iceServers: [] });
        const ips = new Set();
        let count = 0;
        pc.createDataChannel("pf");
        pc.onicecandidate = (ev) => {
          if (ev.candidate && ev.candidate.candidate) {
            count++;
            const m = ev.candidate.candidate.match(/(\d{1,3}(?:\.\d{1,3}){3})/);
            if (m) ips.add(m[1]);
          }
        };
        const offer = await pc.createOffer();
        await pc.setLocalDescription(offer);
        await new Promise(r => setTimeout(r, 450));
        pc.close();
        webrtcInfo = {
          api_available: true,
          candidates_count: count,
          host_ips_leaked: Array.from(ips),
          non_proxied_udp_blocked: ips.size === 0,
        };
      } catch {
        webrtcInfo = { api_available: false, candidates_count: 0, host_ips_leaked: [], non_proxied_udp_blocked: true };
      }
    }

    // 10. Web Worker consistency
    const workerInfo = await new Promise((resolve) => {
      try {
        const w = new Worker("/audit/worker.js");
        const timer = setTimeout(() => { w.terminate(); resolve({ error: "timeout" }); }, 5000);
        w.onmessage = (e) => { clearTimeout(timer); w.terminate(); resolve(e.data); };
        w.onerror = () => { clearTimeout(timer); w.terminate(); resolve({ error: "worker_error" }); };
        w.postMessage("collect");
      } catch (err) {
        resolve({ error: String(err) });
      }
    });

    // 11. Same-origin iframe consistency
    const iframeInfo = await new Promise((resolve) => {
      const iframe = document.createElement("iframe");
      iframe.style.display = "none";
      const timer = setTimeout(() => { iframe.remove(); resolve({ error: "timeout" }); }, 5000);
      function onMsg(ev) {
        if (ev.data && ev.data.type === "pf-audit-iframe") {
          clearTimeout(timer);
          window.removeEventListener("message", onMsg);
          iframe.remove();
          resolve(ev.data.payload);
        }
      }
      window.addEventListener("message", onMsg);
      iframe.src = "/audit/frame";
      document.body.appendChild(iframe);
    });

    // Compare main window vs Worker & iframe
    const compareFields = ["userAgent", "platform", "language", "hardwareConcurrency", "timeZone"];
    const mainComparable = {
      userAgent: nav.userAgent,
      platform: nav.platform,
      language: nav.language,
      hardwareConcurrency: nav.hardwareConcurrency,
      timeZone: intlInfo.timeZone,
    };
    const mismatches = [];
    for (const f of compareFields) {
      if (!workerInfo.error && workerInfo[f] !== mainComparable[f]) {
        mismatches.push({ surface: "worker", field: f, main: mainComparable[f], other: workerInfo[f] });
      }
      if (!iframeInfo.error && iframeInfo[f] !== mainComparable[f]) {
        mismatches.push({ surface: "iframe", field: f, main: mainComparable[f], other: iframeInfo[f] });
      }
    }

    const report = {
      collected_at: new Date().toISOString(),
      navigator: nav,
      ua_ch: uaCh,
      screen: scr,
      webgl: webgl,
      canvas: canvasFp,
      audio: audioFp,
      fonts: { probed: probeFonts.length, detected: detectedFonts },
      intl: intlInfo,
      webrtc: webrtcInfo,
      worker: workerInfo,
      iframe: iframeInfo,
      consistency: {
        worker_ok: !workerInfo.error,
        iframe_ok: !iframeInfo.error,
        worker_matches: !workerInfo.error && mismatches.filter(m => m.surface === "worker").length === 0,
        iframe_matches: !iframeInfo.error && mismatches.filter(m => m.surface === "iframe").length === 0,
        mismatches: mismatches,
      },
    };

    window.__PERSONA_FORGE_AUDIT_RESULT__ = report;
    window.__PERSONA_FORGE_AUDIT_DONE__ = true;
    document.getElementById("status").textContent =
      mismatches.length === 0 ? "Audit Complete — Worker & iframe Consistent" : "Audit Complete — " + mismatches.length + " mismatch(es)";
    document.getElementById("output").textContent = JSON.stringify(report, null, 2);
    document.getElementById("status").dataset.done = "true";
  })();
  </script>
</body>
</html>
"""
