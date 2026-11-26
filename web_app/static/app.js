(() => {
  const el = (id) => document.getElementById(id);

  const tokenInput = el("tokenInput");
  const userIdInput = el("userIdInput");
  const threadInput = el("threadInput");
  const feedtimeInput = el("feedtimeInput");
  const prePingToggle = el("prePingToggle");

  const btnToggleToken = el("btnToggleToken");
  const btnTokenHelp = el("btnTokenHelp");
  const btnCookieModal = el("btnCookieModal");
  const btnCheckToken = el("btnCheckToken");
  const btnOptimize = el("btnOptimize");
  const btnAdvanced = el("btnAdvanced");
  const btnSaveConfig = el("btnSaveConfig");

  const btnStart = el("btnStart");
  const btnStop = el("btnStop");
  const btnTest = el("btnTest");
  const btnClear = el("btnClear");
  const btnLogFiles = el("btnLogFiles");
  const autoScrollCheck = el("autoScrollCheck");

  const logBox = el("logBox");
  const logFileLabel = el("logFileLabel");
  const progressBar = el("progressBar");
  const progressText = el("progressText");
  const statusBadge = el("statusBadge");
  const statusMessage = el("statusMessage");
  const beijingClock = el("beijingClock");
  const ntpBadge = el("ntpBadge");
  const countdownBox = el("countdownBox");
  const countdownValue = el("countdownValue");
  const triggerAtLabel = el("triggerAtLabel");
  const sseStatus = el("sseStatus");

  const advFailover = el("advFailover");
  const advStagger = el("advStagger");
  const advTimeout = el("advTimeout");
  const advNtpServer = el("advNtpServer");
  const advDnsPrefetch = el("advDnsPrefetch");

  let advancedSettings = {
    failover_attempts: 2,
    staggered_delay_ms: 5,
    request_timeout: 2.0,
    dns_prefetch: true,
    ntp_server: "pool.ntp.org",
    regions: { sgp: true },
  };

  let configLoaded = false;
  let serverBeijingMs = null;
  let serverSyncLocalMs = null;
  let currentState = "idle";
  let triggerBeijingMs = null;

  function showToast(message, type = "info") {
    const container = el("toastContainer");
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 4200);
  }

  function openModal(id) {
    el(id).style.display = "flex";
  }

  function closeModal(id) {
    el(id).style.display = "none";
  }

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.getAttribute("data-close")));
  });

  document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) {
        backdrop.style.display = "none";
      }
    });
  });

  function collectConfig() {
    return {
      token: tokenInput.value.trim(),
      user_id: userIdInput.value.trim(),
      thread_count: Math.max(1, Math.min(50, parseInt(threadInput.value || "10", 10))),
      feedtime_ms: Math.max(0, Math.min(5000, parseInt(feedtimeInput.value || "450", 10))),
      pre_request_ping_test: Boolean(prePingToggle.checked),
      advanced_settings: { ...advancedSettings },
    };
  }

  function applyConfigToForm(cfg) {
    if (!cfg) return;
    tokenInput.value = cfg.token || "";
    userIdInput.value = cfg.user_id || "";
    threadInput.value = cfg.thread_count ?? 10;
    feedtimeInput.value = cfg.feedtime_ms ?? 450;
    prePingToggle.checked = Boolean(cfg.pre_request_ping_test);
    if (cfg.advanced_settings) {
      advancedSettings = { ...advancedSettings, ...cfg.advanced_settings };
    }
  }

  function syncAdvancedModalInputs() {
    advFailover.value = advancedSettings.failover_attempts ?? 2;
    advStagger.value = advancedSettings.staggered_delay_ms ?? 5;
    advTimeout.value = advancedSettings.request_timeout ?? 2.0;
    advNtpServer.value = advancedSettings.ntp_server || "pool.ntp.org";
    advDnsPrefetch.checked = advancedSettings.dns_prefetch !== false;
  }

  function appendLogEntry(entry) {
    const div = document.createElement("div");
    div.className = `log-entry log-${entry.type || "info"}`;
    div.textContent = `[${entry.time}] ${entry.message}`;
    logBox.appendChild(div);
    while (logBox.children.length > 600) {
      logBox.removeChild(logBox.firstChild);
    }
    if (autoScrollCheck.checked) {
      logBox.scrollTop = logBox.scrollHeight;
    }
  }

  function parseBeijingIso(isoStr) {
    if (!isoStr) return null;
    const parsed = Date.parse(isoStr);
    return Number.isNaN(parsed) ? null : parsed;
  }

  function parseServerBeijingClock(str) {
    if (!str) return null;
    // str format: "YYYY-MM-DD HH:MM:SS" in Asia/Shanghai (+08:00)
    const iso = str.replace(" ", "T") + "+08:00";
    const ms = Date.parse(iso);
    return Number.isNaN(ms) ? null : ms;
  }

  function formatBeijingMs(utcMs) {
    const dt = new Date(utcMs + 8 * 3600 * 1000);
    const hh = String(dt.getUTCHours()).padStart(2, "0");
    const mm = String(dt.getUTCMinutes()).padStart(2, "0");
    const ss = String(dt.getUTCSeconds()).padStart(2, "0");
    return `${hh}:${mm}:${ss}`;
  }

  function formatDuration(sec) {
    const total = Math.max(0, Math.floor(sec));
    const h = String(Math.floor(total / 3600)).padStart(2, "0");
    const m = String(Math.floor((total % 3600) / 60)).padStart(2, "0");
    const s = String(total % 60).padStart(2, "0");
    return `${h}:${m}:${s}`;
  }

  function updateClockTick() {
    let nowUtcMs = Date.now();
    if (serverBeijingMs !== null && serverSyncLocalMs !== null) {
      nowUtcMs = serverBeijingMs + (performance.now() - serverSyncLocalMs);
    }
    beijingClock.textContent = formatBeijingMs(nowUtcMs);

    if (currentState === "waiting" && triggerBeijingMs !== null) {
      countdownBox.style.display = "flex";
      const remSec = (triggerBeijingMs - nowUtcMs) / 1000;
      countdownValue.textContent = formatDuration(remSec);
    } else {
      countdownBox.style.display = "none";
    }
  }

  setInterval(updateClockTick, 500);

  const STATE_LABELS = {
    idle: "HAZIR",
    waiting: "BEKLİYOR",
    running: "ÇALIŞIYOR",
    stopping: "DURDURULUYOR",
    finished: "TAMAMLANDI",
    error: "HATA",
  };

  function updateStatusUI(data) {
    currentState = data.state || "idle";
    const isActive = ["waiting", "running", "stopping"].includes(currentState);

    btnStart.disabled = isActive;
    btnTest.disabled = isActive;
    btnStop.disabled = !isActive || currentState === "stopping";

    const prog = data.progress ?? 0;
    progressBar.style.width = `${prog}%`;
    progressText.textContent = `${prog}%`;

    statusBadge.className = `status-pill status-${currentState}`;
    statusBadge.textContent = STATE_LABELS[currentState] || currentState.toUpperCase();
    statusMessage.textContent = data.status_message || "";

    if (data.log_file) {
      logFileLabel.textContent = `📁 Loglar kaydediliyor: ${data.log_file}`;
      logFileLabel.title = data.log_file_path || data.log_file;
    }

    const parsedClock = parseServerBeijingClock(data.beijing_time);
    if (parsedClock !== null) {
      serverBeijingMs = parsedClock;
      serverSyncLocalMs = performance.now();
    }

    if (data.ntp_synced) {
      ntpBadge.className = "badge badge-success";
      ntpBadge.textContent = "NTP Senkronize";
    } else {
      ntpBadge.className = "badge badge-muted";
      ntpBadge.textContent = "Sistem Saati";
    }

    triggerBeijingMs = parseBeijingIso(data.trigger_time_iso);
    if (data.target_time_iso) {
      const targetMs = parseBeijingIso(data.target_time_iso);
      if (targetMs !== null) {
        triggerAtLabel.textContent = `Hedef: ${formatBeijingMs(targetMs)} Pekin`;
      }
    }

    updateClockTick();

    if (!configLoaded && data.config) {
      applyConfigToForm(data.config);
      configLoaded = true;
    }
  }

  async function fetchInitialStatus() {
    try {
      const res = await fetch("/api/status");
      const data = await res.json();
      logBox.innerHTML = "";
      (data.logs || []).forEach(appendLogEntry);
      updateStatusUI(data);
    } catch (err) {
      showToast("Sunucu durumu alınamadı: " + err.message, "error");
    }
  }

  function connectSSE() {
    sseStatus.className = "sse-dot sse-connecting";
    sseStatus.textContent = "● Bağlanıyor...";

    const es = new EventSource("/api/events");

    es.onopen = () => {
      sseStatus.className = "sse-dot sse-connected";
      sseStatus.textContent = "● Canlı Bağlı";
    };

    es.addEventListener("status", (evt) => {
      try {
        updateStatusUI(JSON.parse(evt.data));
      } catch (_) {}
    });

    es.addEventListener("log", (evt) => {
      try {
        appendLogEntry(JSON.parse(evt.data));
      } catch (_) {}
    });

    es.addEventListener("clear", () => {
      logBox.innerHTML = "";
    });

    es.onerror = () => {
      sseStatus.className = "sse-dot sse-disconnected";
      sseStatus.textContent = "● Yeniden Bağlanıyor...";
      es.close();
      setTimeout(connectSSE, 3000);
    };
  }

  // Event Listeners
  prePingToggle.addEventListener("change", async () => {
    const enabled = prePingToggle.checked;
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(collectConfig()),
      });
      const data = await res.json();
      if (data.success) {
        showToast(
          enabled
            ? "İstekten 1 dakika önce ping testi açıldı."
            : "İstekten 1 dakika önce ping testi kapatıldı.",
          enabled ? "success" : "info"
        );
      }
    } catch (err) {
      showToast("Ayar kaydedilemedi: " + err.message, "error");
    }
  });

  btnToggleToken.addEventListener("click", () => {
    tokenInput.type = tokenInput.type === "password" ? "text" : "password";
  });

  btnTokenHelp.addEventListener("click", () => openModal("modalTokenHelp"));
  btnCookieModal.addEventListener("click", () => openModal("modalCookie"));

  el("btnCopySnippet").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(el("consoleSnippet").textContent);
      showToast("Console kodu kopyalandı!", "success");
    } catch {
      showToast("Otomatik kopyalanamadı, metni manuel seçip kopyalayın.", "warning");
    }
  });

  el("btnParseCookie").addEventListener("click", async () => {
    const raw = el("rawCookieInput").value.trim();
    if (!raw) {
      showToast("Lütfen Cookie metnini yapıştırın.", "warning");
      return;
    }
    try {
      const res = await fetch("/api/parse-cookie", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ raw_cookie: raw }),
      });
      const data = await res.json();
      if (!data.success) {
        showToast(data.message || "Ayrıştırma başarısız.", "error");
        return;
      }
      if (data.token) tokenInput.value = data.token;
      if (data.user_id) userIdInput.value = data.user_id;
      closeModal("modalCookie");
      el("rawCookieInput").value = "";
      showToast("Token/User ID dolduruldu! Kaydetmeyi unutmayın.", "success");
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    }
  });

  btnSaveConfig.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(collectConfig()),
      });
      const data = await res.json();
      if (data.success) {
        applyConfigToForm(data.config);
        showToast("Ayarlar kaydedildi.", "success");
      } else {
        showToast("Ayarlar kaydedilemedi.", "error");
      }
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    }
  });

  btnCheckToken.addEventListener("click", async () => {
    const cfg = collectConfig();
    if (!cfg.token || !cfg.user_id) {
      showToast("Lütfen Token ve User ID alanlarını doldurun.", "warning");
      return;
    }
    btnCheckToken.disabled = true;
    try {
      const res = await fetch("/api/check-token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: cfg.token, user_id: cfg.user_id }),
      });
      const data = await res.json();
      if (data.success) {
        showToast("Token geçerli! Yanıt log ekranına yazıldı.", "success");
      } else {
        showToast(data.message || "Token doğrulanamadı.", "warning");
      }
    } catch (err) {
      showToast("Kontrol hatası: " + err.message, "error");
    } finally {
      btnCheckToken.disabled = false;
    }
  });

  btnOptimize.addEventListener("click", async () => {
    btnOptimize.disabled = true;
    const origText = btnOptimize.textContent;
    btnOptimize.textContent = "⏳ Ping Ölçülüyor...";
    try {
      const res = await fetch("/api/optimize", { method: "POST" });
      const data = await res.json();
      if (data.success) {
        applyConfigToForm(data.config);
        showToast(
          `Optimizasyon tamam! Ping: ${data.avg_ping_ms}ms | Feedtime: ${data.feedtime_ms}ms`,
          "success"
        );
      } else {
        showToast(data.message || "Optimizasyon başarısız.", "error");
      }
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    } finally {
      btnOptimize.disabled = false;
      btnOptimize.textContent = origText;
    }
  });

  btnAdvanced.addEventListener("click", () => {
    syncAdvancedModalInputs();
    openModal("modalAdvanced");
  });

  el("btnApplyAdvanced").addEventListener("click", async () => {
    advancedSettings = {
      failover_attempts: Math.max(1, Math.min(5, parseInt(advFailover.value || "2", 10))),
      staggered_delay_ms: Math.max(0, Math.min(50, parseInt(advStagger.value || "5", 10))),
      request_timeout: Math.max(1.0, Math.min(10.0, parseFloat(advTimeout.value || "2.0"))),
      dns_prefetch: advDnsPrefetch.checked,
      ntp_server: (advNtpServer.value || "pool.ntp.org").trim(),
      regions: { sgp: true },
    };
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(collectConfig()),
      });
      const data = await res.json();
      if (data.success) {
        applyConfigToForm(data.config);
        closeModal("modalAdvanced");
        showToast("Gelişmiş ayarlar kaydedildi.", "success");
      }
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    }
  });

  btnStart.addEventListener("click", async () => {
    const cfg = collectConfig();
    if (!cfg.token || !cfg.user_id) {
      showToast("Lütfen Token ve User ID alanlarını doldurun!", "warning");
      return;
    }
    try {
      const res = await fetch("/api/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config: cfg }),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        showToast(data.message || "Başlatılamadı.", "error");
      } else {
        showToast("İşlem başlatıldı! Pekin 00:00 bekleniyor.", "success");
      }
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    }
  });

  btnTest.addEventListener("click", async () => {
    const cfg = collectConfig();
    if (!cfg.token || !cfg.user_id) {
      showToast("Lütfen Token ve User ID alanlarını doldurun!", "warning");
      return;
    }
    try {
      const res = await fetch("/api/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config: cfg }),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        showToast(data.message || "Test başlatılamadı.", "error");
      } else {
        showToast("Test modu başlatıldı.", "info");
      }
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    }
  });

  btnStop.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/stop", { method: "POST" });
      const data = await res.json();
      if (data.success) {
        showToast("Durdurma sinyali gönderildi.", "warning");
      } else {
        showToast(data.message || "Durdurulamadı.", "error");
      }
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    }
  });

  btnClear.addEventListener("click", async () => {
    try {
      await fetch("/api/logs/clear", { method: "POST" });
    } catch (err) {
      showToast("Hata: " + err.message, "error");
    }
  });

  btnLogFiles.addEventListener("click", async () => {
    openModal("modalLogFiles");
    const listEl = el("logFilesList");
    listEl.textContent = "Yükleniyor...";
    try {
      const res = await fetch("/api/logs/files");
      const data = await res.json();
      const files = data.files || [];
      if (files.length === 0) {
        listEl.textContent = "Henüz log dosyası bulunmuyor.";
        return;
      }
      listEl.innerHTML = "";
      files.forEach((f) => {
        const row = document.createElement("div");
        row.className = "log-file-row";

        const info = document.createElement("div");
        const title = document.createElement("div");
        title.textContent = f.name + (f.is_current ? " (Aktif)" : "");
        const meta = document.createElement("div");
        meta.className = "log-file-meta";
        meta.textContent = `${f.modified} • ${(f.size / 1024).toFixed(1)} KB`;
        info.appendChild(title);
        info.appendChild(meta);

        const dl = document.createElement("a");
        dl.href = `/api/logs/download/${encodeURIComponent(f.name)}`;
        dl.className = "btn btn-sm btn-outline";
        dl.textContent = "⬇️ İndir";

        row.appendChild(info);
        row.appendChild(dl);
        listEl.appendChild(row);
      });
    } catch (err) {
      listEl.textContent = "Dosyalar yüklenemedi: " + err.message;
    }
  });

  // Init
  fetchInitialStatus().then(connectSSE);
})();
