(() => {
  const MATRIX_W = 32;
  const MATRIX_H = 32;

  const workspace = document.getElementById("workspace");
  const previewStage = document.getElementById("preview-stage");
  const previewToggleBtn = document.getElementById("btn-preview-toggle");
  const canvas = document.getElementById("matrix-canvas");
  const ctx = canvas.getContext("2d", { alpha: false });

  const wsPill = document.getElementById("ws-pill");
  const castPill = document.getElementById("cast-pill");
  const fpsPill = document.getElementById("fps-pill");
  const silkMode = document.getElementById("silkscreen-mode");
  const silkSpeaker = document.getElementById("silkscreen-speaker");
  const hwATitle = document.getElementById("hw-a-title");
  const hwASub = document.getElementById("hw-a-sub");
  const quickVizStyleWrap = document.getElementById("quick-viz-style-wrap");

  const settingsDrawer = document.getElementById("settings-drawer");
  const settingsBackdrop = document.getElementById("settings-backdrop");
  const settingsOpenBtn = document.getElementById("btn-settings-open");
  const settingsCloseBtn = document.getElementById("btn-settings-close");
  const setupWifiPwInput = document.getElementById("setup-wifi-password");
  const toggleSetupPwBtn = document.getElementById("btn-toggle-setup-pw");

  const tabNowPlaying = document.getElementById("tab-now-playing");
  const tabArt = document.getElementById("tab-art");

  const ledShapeSelect = document.getElementById("led-shape");
  const glowToggle = document.getElementById("toggle-glow");
  const gridToggle = document.getElementById("toggle-grid");
  const brightnessSlider = document.getElementById("brightness-slider");
  const brightnessValue = document.getElementById("brightness-value");
  const micSensitivitySlider = document.getElementById("mic-sensitivity-slider");
  const micSensitivityValue = document.getElementById("mic-sensitivity-value");

  const ytmOnlyCheckbox = document.getElementById("ytm-only");
  const mockActions = document.getElementById("mock-actions");
  const castErrorMsg = document.getElementById("cast-error-msg");
  const micStatus = document.getElementById("mic-status");

  const pixelArtBadge = document.getElementById("pixel-art-badge");
  const autoArtBtn = document.getElementById("btn-auto-art");
  const artGalleryEl = document.getElementById("art-gallery");
  const speakerCount = document.getElementById("speaker-count");
  const speakerList = document.getElementById("speaker-list");
  const playerStateBadge = document.getElementById("player-state-badge");
  const npTitle = document.getElementById("np-title");
  const npArtist = document.getElementById("np-artist");
  const npAlbum = document.getElementById("np-album");
  const npSpeaker = document.getElementById("np-speaker");
  const npProgressFill = document.getElementById("np-progress-fill");
  const npPos = document.getElementById("np-pos");
  const npDur = document.getElementById("np-dur");
  const paletteSwatches = document.getElementById("palette-swatches");
  const configPathText = document.getElementById("config-path-text");
  const devicePayloadPre = document.getElementById("device-payload-json");
  const otaBannerBtn = document.getElementById("btn-ota-banner");
  const otaBannerText = document.getElementById("ota-banner-text");
  const otaSection = document.getElementById("ota-section");
  const otaBundleBadge = document.getElementById("ota-bundle-badge");
  const otaDeviceList = document.getElementById("ota-device-list");

  let ws = null;
  let lastFrameBytes = null;
  let frameCounter = 0;
  let lastFpsStamp = performance.now();
  let currentSettings = null;
  let currentArtId = "mario";
  let lastPayloadRefresh = 0;

  let previewVisible = window.innerWidth >= 980;
  let activeTab = "now-playing";
  let settingsOpen = false;
  let galleryCards = [];
  let galleryFrameIndex = 0;
  let loadedGalleryPack = null;
  let galleryLoadSeq = 0;
  let galleryCache = {};
  let galleryTickerStarted = false;

  let micContext = null;
  let micStream = null;
  let micAnalyser = null;
  let micTimer = null;

  function applyPreviewVisibility() {
    previewStage.classList.toggle("hidden", !previewVisible);
    workspace.classList.toggle("preview-collapsed", !previewVisible);
    previewToggleBtn.classList.toggle("active", previewVisible);
    previewToggleBtn.setAttribute("aria-expanded", String(previewVisible));
    if (previewVisible && lastFrameBytes) {
      renderMatrix(lastFrameBytes);
    }
  }
  applyPreviewVisibility();

  function setActiveTab(tabName) {
    activeTab = tabName;
    const isArt = tabName === "art";
    tabNowPlaying.classList.toggle("hidden", isArt);
    tabArt.classList.toggle("hidden", !isArt);
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const match = btn.dataset.tab === tabName;
      btn.classList.toggle("active", match);
      btn.setAttribute("aria-selected", String(match));
    });
    if (isArt) {
      tickGalleryFrames();
    }
  }

  function setSetupPasswordVisible(visible) {
    if (!setupWifiPwInput || !toggleSetupPwBtn) return;
    setupWifiPwInput.type = visible ? "text" : "password";
    toggleSetupPwBtn.textContent = visible ? "Hide" : "Show";
    toggleSetupPwBtn.setAttribute("aria-pressed", String(visible));
  }

  function setSettingsOpen(open) {
    settingsOpen = open;
    settingsDrawer.classList.toggle("hidden", !open);
    settingsBackdrop.classList.toggle("hidden", !open);
    if (open) {
      refreshDiagnostics(true);
    } else {
      setSetupPasswordVisible(false);
    }
  }

  function resizeCanvasDPR() {
    const cssSize = 512;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = cssSize * dpr;
    canvas.height = cssSize * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resizeCanvasDPR();
  window.addEventListener("resize", resizeCanvasDPR);

  function decodeBase64Bytes(b64) {
    const bin = atob(b64);
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) {
      arr[i] = bin.charCodeAt(i);
    }
    return arr;
  }

  function renderMatrix(rgb) {
    if (!rgb || rgb.length < MATRIX_W * MATRIX_H * 3) return;
    lastFrameBytes = rgb;
    if (!previewVisible) return;

    const size = 512;
    const cell = size / MATRIX_W;
    const shape = ledShapeSelect.value;
    const useGlow = glowToggle.checked;
    const showGrid = gridToggle.checked;

    ctx.fillStyle = showGrid ? "#030407" : "#000000";
    ctx.fillRect(0, 0, size, size);

    const radius = shape === "round" ? cell * 0.36 : cell * 0.44;

    for (let y = 0; y < MATRIX_H; y++) {
      const cy = y * cell + cell * 0.5;
      for (let x = 0; x < MATRIX_W; x++) {
        const idx = (y * MATRIX_W + x) * 3;
        const r = rgb[idx];
        const g = rgb[idx + 1];
        const b = rgb[idx + 2];
        const cx = x * cell + cell * 0.5;

        const maxCh = Math.max(r, g, b);
        if (maxCh < 3) {
          ctx.fillStyle = "#0b0d13";
          if (shape === "round") {
            ctx.beginPath();
            ctx.arc(cx, cy, radius * 0.85, 0, Math.PI * 2);
            ctx.fill();
          } else {
            ctx.fillRect(x * cell + 1.5, y * cell + 1.5, cell - 3, cell - 3);
          }
          continue;
        }

        if (useGlow && maxCh > 36) {
          ctx.fillStyle = `rgba(${r}, ${g}, ${b}, 0.24)`;
          ctx.beginPath();
          ctx.arc(cx, cy, cell * 0.62, 0, Math.PI * 2);
          ctx.fill();
        }

        ctx.fillStyle = `rgb(${r}, ${g}, ${b})`;
        if (shape === "round") {
          ctx.beginPath();
          ctx.arc(cx, cy, radius, 0, Math.PI * 2);
          ctx.fill();
        } else {
          const pad = showGrid ? 1.2 : 0.3;
          ctx.fillRect(x * cell + pad, y * cell + pad, cell - pad * 2, cell - pad * 2);
        }
      }
    }
  }

  function renderMiniMatrix(miniCtx, rgb) {
    const size = 128;
    const cell = size / MATRIX_W;
    miniCtx.fillStyle = "#000000";
    miniCtx.fillRect(0, 0, size, size);
    for (let y = 0; y < MATRIX_H; y++) {
      for (let x = 0; x < MATRIX_W; x++) {
        const idx = (y * MATRIX_W + x) * 3;
        const r = rgb[idx];
        const g = rgb[idx + 1];
        const b = rgb[idx + 2];
        if (r + g + b < 6) continue;
        miniCtx.fillStyle = `rgb(${r}, ${g}, ${b})`;
        miniCtx.fillRect(x * cell, y * cell, cell - 0.35, cell - 0.35);
      }
    }
  }

  function renderGalleryScenes(packId, scenes) {
    artGalleryEl.innerHTML = "";
    galleryCards = [];
    loadedGalleryPack = packId;

    for (const scene of scenes) {
      const cardBtn = document.createElement("button");
      cardBtn.type = "button";
      cardBtn.className = "art-card";
      cardBtn.dataset.sceneId = scene.id;

      const miniCanvas = document.createElement("canvas");
      miniCanvas.width = 128;
      miniCanvas.height = 128;
      const miniCtx = miniCanvas.getContext("2d", { alpha: false });

      const label = document.createElement("span");
      label.className = "art-card-label";
      label.textContent = scene.label;

      cardBtn.appendChild(miniCanvas);
      cardBtn.appendChild(label);
      cardBtn.addEventListener("click", () => {
        updateSettings({
          art_pack: packId,
          pixel_art_scene: scene.id,
          display_mode: "PIXEL_ART",
        });
      });

      artGalleryEl.appendChild(cardBtn);
      galleryCards.push({
        id: scene.id,
        el: cardBtn,
        ctx: miniCtx,
        frames: scene.frames,
      });
    }

    updateGalleryHighlight();
    tickGalleryFrames();
    if (!galleryTickerStarted) {
      galleryTickerStarted = true;
      window.setInterval(() => {
        if (activeTab === "art") {
          tickGalleryFrames();
        }
      }, 650);
    }
  }

  async function loadArtGallery(packId = null) {
    const seq = ++galleryLoadSeq;
    const requestedPack = (packId || (currentSettings && currentSettings.art_pack) || "CLASSIC").toUpperCase();
    if (galleryCache[requestedPack]) {
      renderGalleryScenes(requestedPack, galleryCache[requestedPack]);
      return;
    }
    try {
      const url = packId
        ? `/api/pixel-art/previews?pack=${encodeURIComponent(requestedPack)}`
        : "/api/pixel-art/previews";
      const resp = await fetch(url);
      if (!resp.ok || seq !== galleryLoadSeq) return;
      const data = await resp.json();
      if (seq !== galleryLoadSeq) return;
      const resolvedPack = (data.pack || requestedPack).toUpperCase();
      const decodedScenes = (data.scenes || []).map((scene) => ({
        id: scene.id,
        label: scene.label,
        frames: (scene.frames_b64 || []).map(decodeBase64Bytes),
      }));
      galleryCache[resolvedPack] = decodedScenes;
      renderGalleryScenes(resolvedPack, decodedScenes);
    } catch {
      // ignore non-critical gallery load error
    }
  }

  function tickGalleryFrames() {
    if (!galleryCards.length) return;
    for (const card of galleryCards) {
      if (!card.frames.length) continue;
      const frame = card.frames[galleryFrameIndex % card.frames.length];
      renderMiniMatrix(card.ctx, frame);
    }
    galleryFrameIndex++;
  }

  function updateGalleryHighlight() {
    if (!galleryCards.length) return;
    const pinned = currentSettings ? currentSettings.pixel_art_scene : "AUTO";
    for (const card of galleryCards) {
      const isSelected =
        pinned === card.id || (pinned === "AUTO" && currentArtId.toUpperCase() === card.id);
      card.el.classList.toggle("active", isSelected);
    }
  }

  function formatMMSS(sec) {
    if (sec === null || sec === undefined || Number.isNaN(sec)) return "00:00";
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  function rgbHex(c) {
    const h = (n) => Number(n).toString(16).padStart(2, "0");
    return `#${h(c.r)}${h(c.g)}${h(c.b)}`;
  }

  async function postJSON(url, body) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const snap = await resp.json();
    applySnapshot(snap);
    return snap;
  }

  async function updateSettings(patch) {
    return postJSON("/api/settings", patch);
  }

  async function refreshDiagnostics(force = false) {
    if (!settingsOpen && !force) return;
    const now = performance.now();
    if (!force && now - lastPayloadRefresh < 650) return;
    lastPayloadRefresh = now;
    try {
      const [devResp, cfgResp] = await Promise.all([
        fetch("/api/device/now-playing"),
        fetch("/api/config"),
      ]);
      if (devResp.ok) {
        const data = await devResp.json();
        devicePayloadPre.textContent = JSON.stringify(data, null, 2);
      }
      if (cfgResp.ok) {
        const cfg = await cfgResp.json();
        configPathText.textContent = cfg.config_path
          ? `Config: ${cfg.config_path}`
          : "Config: in-memory";
      }
    } catch {
      // ignore transient poll errors
    }
  }

  function escapeHtml(text) {
    return String(text ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function sortSpeakersForMobile(speakers) {
    const rank = { PLAYING: 0, BUFFERING: 1, PAUSED: 2, IDLE: 3, UNKNOWN: 4 };
    return [...speakers].sort((a, b) => {
      const ra = rank[a.player_state] ?? 4;
      const rb = rank[b.player_state] ?? 4;
      if (ra !== rb) return ra - rb;
      if (a.is_group !== b.is_group) return a.is_group ? -1 : 1;
      return a.name.localeCompare(b.name);
    });
  }

  function renderSpeakers(speakers, selectedId, activeCount) {
    speakerCount.textContent = `${activeCount} active / ${speakers.length}`;
    speakerList.innerHTML = "";

    if (speakers.length === 0) {
      const empty = document.createElement("div");
      empty.className = "hint-muted";
      empty.textContent =
        "No Google Nest speakers discovered yet. Tap Rescan or switch to Mock in Settings.";
      speakerList.appendChild(empty);
      return;
    }

    for (const sp of sortSpeakersForMobile(speakers)) {
      const isIdle = sp.player_state === "IDLE" || sp.player_state === "UNKNOWN";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `speaker-item ${selectedId === sp.id ? "selected" : ""} ${
        isIdle ? "is-idle" : ""
      }`;
      const stateCls =
        sp.player_state === "PLAYING"
          ? "playing"
          : sp.player_state === "PAUSED"
          ? "paused"
          : "";
      const volPct = Math.round((sp.volume_level || 0) * 100);
      const trackInfo = sp.title
        ? `${sp.title}${sp.artist ? " — " + sp.artist : ""}`
        : sp.app_name || "Idle";

      btn.innerHTML = `
        <div class="speaker-main">
          <span class="state-dot ${stateCls}"></span>
          <div style="min-width:0">
            <div class="speaker-title">${escapeHtml(sp.name)}</div>
            <div class="speaker-sub">${escapeHtml(trackInfo)} • ${volPct}%</div>
          </div>
        </div>
        <div class="speaker-meta">
          ${sp.is_group ? '<span class="tag tag-group">GRP</span>' : ""}
          ${sp.is_youtube_music ? '<span class="tag tag-ytm">YTM</span>' : ""}
          <span class="tag">${escapeHtml(sp.player_state)}</span>
        </div>
      `;
      btn.addEventListener("click", () => updateSettings({ selected_speaker_id: sp.id }));
      speakerList.appendChild(btn);
    }
  }

  function renderFirmwareSection(devices, firmwareAvailable) {
    if (!otaDeviceList || !otaBundleBadge) return;
    const bundleVer = firmwareAvailable && firmwareAvailable.available ? firmwareAvailable.version : "";
    otaBundleBadge.textContent = bundleVer ? `Bundle: v${bundleVer}` : "No bundle";

    const list = Array.isArray(devices) ? devices : [];
    const anyUpdate = list.some((d) => d.update_available);
    if (otaBannerBtn && otaBannerText) {
      otaBannerBtn.classList.toggle("hidden", !anyUpdate);
      if (anyUpdate && bundleVer) {
        otaBannerText.textContent = `Update v${bundleVer}`;
      }
    }

    otaDeviceList.innerHTML = "";
    if (list.length === 0) {
      const empty = document.createElement("div");
      empty.className = "hint-muted";
      empty.textContent =
        "No Interstate 75 W device connected yet. Once online, its firmware version and update controls appear here.";
      otaDeviceList.appendChild(empty);
      return;
    }

    for (const dev of list) {
      const card = document.createElement("div");
      card.className = "ota-device-card";

      const supportsOta = Array.isArray(dev.capabilities) && dev.capabilities.includes("ota");
      const inProgress = ["queued", "downloading", "rebooting"].includes(dev.ota_status);
      const buildShort = dev.firmware_build ? ` (${dev.firmware_build.slice(0, 7)})` : "";
      const statusDotCls = dev.online ? "playing" : "";

      let versionBadge = `<span class="badge ota-badge-ok">Up to date</span>`;
      if (dev.update_available) {
        versionBadge = `<span class="badge ota-badge-update">Update available${
          bundleVer ? ` → v${escapeHtml(bundleVer)}` : ""
        }</span>`;
      }

      let btnLabel = "Up to date";
      let btnDisabled = true;
      let btnCls = "btn btn-secondary btn-sm";
      if (!supportsOta) {
        btnLabel = "USB Flash Needed";
      } else if (inProgress) {
        btnLabel =
          dev.ota_status === "queued"
            ? "Queued…"
            : dev.ota_status === "downloading"
            ? "Downloading…"
            : "Rebooting…";
      } else if (dev.update_available) {
        btnLabel = "Push Update";
        btnDisabled = false;
        btnCls = "btn btn-primary btn-sm";
      }

      let statusLineHtml = "";
      if (dev.ota_status && dev.ota_status !== "idle") {
        const isOk = dev.ota_status === "boot_ok" || dev.ota_status === "up_to_date";
        const isErr =
          dev.ota_status === "error" ||
          dev.ota_status === "rolled_back" ||
          dev.ota_status === "rollback_blocked";
        const cls = isOk ? "ota-status-ok" : isErr ? "ota-status-err" : "ota-status-warn";
        const detail = dev.ota_detail ? ` — ${dev.ota_detail}` : "";
        statusLineHtml = `<div class="ota-status-line ${cls}">Status: ${escapeHtml(
          dev.ota_status
        )}${escapeHtml(detail)}</div>`;
      } else if (!supportsOta) {
        statusLineHtml =
          '<div class="ota-status-line ota-status-warn">Flash once via USB to enable Wi-Fi OTA updates.</div>';
      }

      const versionLabel =
        !dev.firmware_version || dev.firmware_version === "unknown"
          ? "Running unknown (syncing…)"
          : `Running v${dev.firmware_version}${buildShort}`;

      card.innerHTML = `
        <div class="ota-device-head">
          <div class="speaker-main">
            <span class="state-dot ${statusDotCls}"></span>
            <div style="min-width:0">
              <div class="speaker-title">${escapeHtml(dev.name || dev.device_id)}</div>
              <div class="speaker-sub">${escapeHtml(dev.ip || "—")} • ${
        dev.online ? "Online" : "Offline"
      }</div>
            </div>
          </div>
          ${versionBadge}
        </div>
        <div class="ota-device-actions">
          <span class="ota-version-text">${escapeHtml(versionLabel)}</span>
          <button type="button" class="${btnCls}" ${btnDisabled ? "disabled" : ""}>${escapeHtml(
        btnLabel
      )}</button>
        </div>
        ${statusLineHtml}
      `;

      const pushBtn = card.querySelector("button");
      if (pushBtn && !btnDisabled) {
        pushBtn.addEventListener("click", async () => {
          pushBtn.disabled = true;
          pushBtn.textContent = "Queuing…";
          try {
            await postJSON("/api/ota/push", { device_id: dev.device_id });
          } catch {
            pushBtn.disabled = false;
            pushBtn.textContent = "Push Update";
          }
        });
      }
      otaDeviceList.appendChild(card);
    }
  }

  function applySnapshot(snapshot) {
    if (!snapshot) return;
    const {
      now_playing: np,
      speakers,
      active_speaker_count: activeCount,
      settings,
      overlay,
      current_pixel_art: currentArt,
      cast_status,
      cast_error,
    } = snapshot;
    currentSettings = settings;
    currentArtId = currentArt || "mario";

    castPill.textContent =
      settings.source === "MOCK" ? "Mock Demo" : `Cast: ${cast_status || "idle"}`;
    castPill.className =
      settings.source === "MOCK"
        ? "pill pill-ok"
        : cast_error
        ? "pill pill-warn"
        : "pill pill-muted";
    castErrorMsg.textContent = cast_error ? `Cast note: ${cast_error}` : "";

    // Source & mock transport
    document.querySelectorAll("#source-buttons .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.source === settings.source);
    });
    mockActions.classList.toggle("hidden", settings.source !== "MOCK");

    // Display mode (Quick toggle + Settings 3-up)
    document.querySelectorAll("#mode-buttons .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === settings.display_mode);
    });
    document.querySelectorAll("#quick-mode-buttons .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === settings.display_mode);
    });

    const osdText =
      overlay && overlay.active
        ? overlay.overlay_type === "mode"
          ? `MODE: ${overlay.mode || "MODE"}`
          : overlay.overlay_type === "no_music"
          ? "NO MUSIC"
          : overlay.overlay_type === "art"
          ? `ART: ${overlay.mode || "8-BIT"}`
          : overlay.overlay_type === "viz_style"
          ? `STYLE: ${overlay.mode || "BARS"}`
          : overlay.overlay_type === "theme"
          ? `THEME: ${overlay.theme || "THEME"}`
          : overlay.speaker_name || overlay.message || "SPEAKER"
        : null;
    const modeLabel = osdText ? `OSD: ${osdText}` : `MODE: ${settings.display_mode}`;
    silkMode.textContent = modeLabel;

    // Color theme
    document.querySelectorAll("#theme-buttons .theme-chip").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.theme === settings.color_theme);
    });

    // Track Text Style & Visualizer Only Style
    document.querySelectorAll("#text-style-buttons .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.textStyle === settings.text_style);
    });
    const activeVizStyle = settings.visualizer_style || "BARS";
    document
      .querySelectorAll("#viz-style-buttons .seg-btn, #quick-viz-style-buttons .seg-btn")
      .forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.vizStyle === activeVizStyle);
      });
    if (quickVizStyleWrap) {
      quickVizStyleWrap.classList.toggle("hidden", settings.display_mode !== "VISUALIZER_ONLY");
    }
    if (hwATitle && hwASub) {
      if (settings.display_mode === "VISUALIZER_ONLY") {
        hwATitle.textContent = "Style";
        hwASub.textContent = "Bars · Mirror · Dots · Wave";
      } else if (settings.display_mode === "PIXEL_ART") {
        hwATitle.textContent = "Art";
        hwASub.textContent = "Next 8-Bit scene";
      } else {
        hwATitle.textContent = "Speaker";
        hwASub.textContent = "Cycle active";
      }
    }

    // 8-Bit Art Pack & gallery highlight + Auto Cycle button
    const activePack = (settings.art_pack || "CLASSIC").toUpperCase();
    document.querySelectorAll("#art-pack-buttons .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.pack === activePack);
    });
    if (loadedGalleryPack !== null && loadedGalleryPack !== activePack) {
      loadArtGallery(activePack);
    }
    autoArtBtn.classList.toggle("active-outline", settings.pixel_art_scene === "AUTO");
    pixelArtBadge.textContent = currentArtId;
    updateGalleryHighlight();

    // Audio mode
    document.querySelectorAll("#audio-buttons .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.audio === settings.audio_mode);
    });
    if (settings.audio_mode !== "MIC") {
      stopBrowserMic();
    }

    ytmOnlyCheckbox.checked = Boolean(settings.youtube_music_only);
    const brightPct = Math.round((settings.brightness ?? 0.95) * 100);
    brightnessSlider.value = String(brightPct);
    brightnessValue.textContent = `${brightPct}%`;

    const micSensPct = Math.round((settings.mic_sensitivity ?? 1.0) * 100);
    micSensitivitySlider.value = String(micSensPct);
    micSensitivityValue.textContent = `${(micSensPct / 100).toFixed(1)}×`;

    renderSpeakers(speakers || [], settings.selected_speaker_id ?? null, activeCount || 0);
    renderFirmwareSection(snapshot.devices || [], snapshot.firmware_available || null);

    // Now Playing
    const isVisualizerOnly = settings.display_mode === "VISUALIZER_ONLY";
    playerStateBadge.textContent = np.active
      ? np.player_state
      : isVisualizerOnly
      ? "VISUALIZER ONLY"
      : "IDLE (8-BIT)";
    playerStateBadge.className = np.active || isVisualizerOnly ? "badge badge-live" : "badge";
    silkSpeaker.textContent = np.speaker_name ? np.speaker_name.toUpperCase() : "NO SPEAKER";

    if (np.active) {
      npTitle.textContent = np.title || "Untitled Track";
      npArtist.textContent = np.artist || "Unknown Artist";
      npAlbum.textContent = np.album ? `${np.album}` : "";
      const allSpeakers =
        np.active_speakers && np.active_speakers.length > 1
          ? ` (${np.active_speakers.join(", ")})`
          : "";
      npSpeaker.textContent = `${np.speaker_name || "—"}${
        np.is_group ? " [Group]" : ""
      }${allSpeakers}`;
    } else if (isVisualizerOnly) {
      npTitle.textContent = "Visualizer Only (Mic / Turntable)";
      npArtist.textContent = "Full-screen audio spectrum — no Google Cast required.";
      npAlbum.textContent = "";
      npSpeaker.textContent = "Speaker: —";
    } else {
      npTitle.textContent = `Idle — Showing 8-Bit Art (${currentArtId})`;
      npArtist.textContent =
        settings.source === "CAST"
          ? "Cast YouTube Music to a Nest speaker or switch to Mock in Settings."
          : "Tap Play to start mock playback.";
      npAlbum.textContent = "";
      npSpeaker.textContent = "Speaker: —";
    }

    const dur = np.duration_sec || 0;
    const pos = np.position_sec || 0;
    const pct = dur > 0 ? Math.max(0, Math.min(100, (pos / dur) * 100)) : 0;
    npProgressFill.style.width = `${pct.toFixed(1)}%`;
    npPos.textContent = formatMMSS(pos);
    npDur.textContent = formatMMSS(dur);

    if (np.palette) {
      const items = [
        ["Primary", np.palette.primary],
        ["Secondary", np.palette.secondary],
        ["Accent", np.palette.accent],
      ];
      paletteSwatches.innerHTML = items
        .map(([label, col]) => {
          const hex = rgbHex(col);
          return `<span class="swatch"><span class="swatch-box" style="background:${hex}"></span>${label} ${hex}</span>`;
        })
        .join("");
    }

    refreshDiagnostics(false);
  }

  async function startBrowserMic() {
    if (micTimer !== null) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      micStatus.textContent = "Browser microphone API unavailable on this origin.";
      return;
    }
    try {
      micStatus.textContent = "Requesting microphone permission…";
      micStream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      micContext = new AudioCtx();
      const source = micContext.createMediaStreamSource(micStream);
      micAnalyser = micContext.createAnalyser();
      micAnalyser.fftSize = 256;
      micAnalyser.smoothingTimeConstant = 0.65;
      source.connect(micAnalyser);

      const bins = new Uint8Array(micAnalyser.frequencyBinCount);
      micStatus.textContent = "Streaming live browser mic FFT (16 bands) to matrix renderer.";
      micTimer = window.setInterval(() => {
        if (!micAnalyser || !ws || ws.readyState !== WebSocket.OPEN) return;
        micAnalyser.getByteFrequencyData(bins);
        const bands = [];
        for (let i = 0; i < 16; i++) {
          const start = Math.floor(Math.pow(bins.length, i / 16)) - 1;
          const end = Math.max(start + 1, Math.floor(Math.pow(bins.length, (i + 1) / 16)));
          let sum = 0;
          let cnt = 0;
          for (let b = Math.max(0, start); b < Math.min(bins.length, end); b++) {
            sum += bins[b];
            cnt++;
          }
          bands.push(cnt > 0 ? Math.min(1, (sum / cnt / 255) * 1.45) : 0);
        }
        ws.send(JSON.stringify({ type: "audio_bands", bands }));
      }, 45);
    } catch (err) {
      micStatus.textContent = `Mic error: ${err.message || err}`;
      stopBrowserMic();
      updateSettings({ audio_mode: "SIMULATED" }).catch(() => {});
    }
  }

  function stopBrowserMic() {
    if (micTimer !== null) {
      clearInterval(micTimer);
      micTimer = null;
    }
    if (micStream) {
      micStream.getTracks().forEach((t) => t.stop());
      micStream = null;
    }
    if (micContext) {
      micContext.close().catch(() => {});
      micContext = null;
    }
    micAnalyser = null;
    if (!currentSettings || currentSettings.audio_mode !== "MIC") {
      micStatus.textContent = "";
    }
  }

  function connectWS() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${window.location.host}/ws/emulator`;
    ws = new WebSocket(url);

    ws.onopen = () => {
      wsPill.textContent = "Live";
      wsPill.className = "pill pill-ok";
    };

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.type === "frame") {
        const bytes = decodeBase64Bytes(msg.rgb_b64);
        renderMatrix(bytes);
        frameCounter++;
        const now = performance.now();
        if (now - lastFpsStamp >= 1000) {
          const fps = Math.round((frameCounter * 1000) / (now - lastFpsStamp));
          fpsPill.textContent = `${fps} FPS`;
          frameCounter = 0;
          lastFpsStamp = now;
        }
      } else if (msg.type === "state") {
        applySnapshot(msg.snapshot);
      }
    };

    ws.onclose = () => {
      wsPill.textContent = "Reconnecting…";
      wsPill.className = "pill pill-warn";
      setTimeout(connectWS, 1500);
    };
  }

  // Event listeners
  previewToggleBtn.addEventListener("click", () => {
    previewVisible = !previewVisible;
    applyPreviewVisibility();
  });

  settingsOpenBtn.addEventListener("click", () => setSettingsOpen(true));
  if (otaBannerBtn) {
    otaBannerBtn.addEventListener("click", () => {
      setSettingsOpen(true);
      if (otaSection) {
        otaSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });
  }
  settingsCloseBtn.addEventListener("click", () => setSettingsOpen(false));
  settingsBackdrop.addEventListener("click", () => setSettingsOpen(false));
  if (toggleSetupPwBtn && setupWifiPwInput) {
    toggleSetupPwBtn.addEventListener("click", () => {
      setSetupPasswordVisible(setupWifiPwInput.type === "password");
    });
  }

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => setActiveTab(btn.dataset.tab));
  });

  document.getElementById("btn-hw-a").addEventListener("click", () => {
    postJSON("/api/hardware/button/a");
  });
  document.getElementById("btn-hw-b").addEventListener("click", () => {
    postJSON("/api/hardware/button/b");
  });

  window.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && settingsOpen) {
      setSettingsOpen(false);
      return;
    }
    const tag = (ev.target && ev.target.tagName) || "";
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    if (ev.key === "a" || ev.key === "A") {
      postJSON("/api/hardware/button/a");
    } else if (ev.key === "b" || ev.key === "B") {
      postJSON("/api/hardware/button/b");
    }
  });

  document.querySelectorAll("#source-buttons .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => updateSettings({ source: btn.dataset.source }));
  });

  document.querySelectorAll("#mode-buttons .seg-btn, #quick-mode-buttons .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => updateSettings({ display_mode: btn.dataset.mode }));
  });

  document.querySelectorAll("#theme-buttons .theme-chip").forEach((btn) => {
    btn.addEventListener("click", () => updateSettings({ color_theme: btn.dataset.theme }));
  });

  document.querySelectorAll("#text-style-buttons .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () =>
      updateSettings({ text_style: btn.dataset.textStyle })
    );
  });

  document
    .querySelectorAll("#viz-style-buttons .seg-btn, #quick-viz-style-buttons .seg-btn")
    .forEach((btn) => {
      btn.addEventListener("click", () =>
        updateSettings({ visualizer_style: btn.dataset.vizStyle })
      );
    });

  document.querySelectorAll("#art-pack-buttons .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const packId = btn.dataset.pack;
      updateSettings({ art_pack: packId, pixel_art_scene: "AUTO" });
      loadArtGallery(packId);
    });
  });

  autoArtBtn.addEventListener("click", () => {
    updateSettings({ pixel_art_scene: "AUTO" });
  });

  document.getElementById("btn-next-art").addEventListener("click", () => {
    postJSON("/api/pixel-art/next");
  });

  document.querySelectorAll("#audio-buttons .seg-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mode = btn.dataset.audio;
      await updateSettings({ audio_mode: mode });
      if (mode === "MIC") {
        startBrowserMic();
      } else {
        stopBrowserMic();
      }
    });
  });

  ytmOnlyCheckbox.addEventListener("change", () => {
    updateSettings({ youtube_music_only: ytmOnlyCheckbox.checked });
  });

  brightnessSlider.addEventListener("input", () => {
    brightnessValue.textContent = `${brightnessSlider.value}%`;
  });
  brightnessSlider.addEventListener("change", () => {
    updateSettings({ brightness: Number(brightnessSlider.value) / 100 });
  });

  micSensitivitySlider.addEventListener("input", () => {
    micSensitivityValue.textContent = `${(Number(micSensitivitySlider.value) / 100).toFixed(1)}×`;
  });
  micSensitivitySlider.addEventListener("change", () => {
    updateSettings({ mic_sensitivity: Number(micSensitivitySlider.value) / 100 });
  });

  [ledShapeSelect, glowToggle, gridToggle].forEach((el) => {
    el.addEventListener("change", () => {
      if (lastFrameBytes) renderMatrix(lastFrameBytes);
    });
  });

  document.getElementById("btn-rescan").addEventListener("click", () => {
    postJSON("/api/cast/rescan");
  });
  document.getElementById("btn-mock-prev").addEventListener("click", () => {
    postJSON("/api/mock/prev");
  });
  document.getElementById("btn-mock-toggle").addEventListener("click", () => {
    postJSON("/api/mock/toggle");
  });
  document.getElementById("btn-mock-next").addEventListener("click", () => {
    postJSON("/api/mock/next");
  });

  loadArtGallery();
  connectWS();
})();
