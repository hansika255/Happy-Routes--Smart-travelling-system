(function () {
  if (window.__happyRoutesSafetyMonitorLoaded) return;
  window.__happyRoutesSafetyMonitorLoaded = true;

  const state = {
    monitoring: null,
    promptTimer: null,
    timeoutTimer: null,
    countdownTimer: null,
    syncTimer: null,
    promptVisible: false,
    timeoutTriggered: false,
  };

  function parseIso(value) {
    if (!value) return null;
    const parsed = Date.parse(value);
    return Number.isNaN(parsed) ? null : parsed;
  }

  function clearTimers() {
    clearTimeout(state.promptTimer);
    clearTimeout(state.timeoutTimer);
    clearInterval(state.countdownTimer);
    clearTimeout(state.syncTimer);
  }

  function ensurePromptShell() {
    if (document.getElementById("happy-routes-safety-prompt")) return;

    const style = document.createElement("style");
    style.textContent = `
      #happy-routes-safety-prompt {
        position: fixed;
        right: 20px;
        bottom: 20px;
        width: min(360px, calc(100vw - 32px));
        background: linear-gradient(180deg, #fffdf7 0%, #f6efe3 100%);
        color: #2c241b;
        border: 1px solid rgba(60, 44, 29, 0.12);
        border-radius: 18px;
        box-shadow: 0 20px 50px rgba(33, 24, 15, 0.18);
        padding: 18px;
        z-index: 9999;
        display: none;
      }
      #happy-routes-safety-prompt.show { display: block; }
      .hr-safety-kicker {
        font: 700 11px/1.2 Arial, sans-serif;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        color: #9b5d2e;
        margin-bottom: 8px;
      }
      .hr-safety-title {
        font: 700 22px/1.2 Arial, sans-serif;
        margin: 0 0 8px;
        color: #1f3529;
      }
      .hr-safety-copy {
        font: 14px/1.5 Arial, sans-serif;
        margin: 0 0 14px;
        color: #5e5145;
      }
      .hr-safety-meta {
        font: 12px/1.4 Arial, sans-serif;
        color: #7d6f61;
        margin-bottom: 14px;
      }
      .hr-safety-actions {
        display: flex;
        gap: 10px;
        align-items: center;
      }
      .hr-safety-btn {
        border: none;
        border-radius: 12px;
        background: linear-gradient(135deg, #1f6b4f, #2f8d68);
        color: #fff;
        padding: 11px 16px;
        font: 700 14px/1 Arial, sans-serif;
        cursor: pointer;
      }
      .hr-safety-status {
        font: 12px/1.4 Arial, sans-serif;
        color: #7d6f61;
        min-height: 16px;
      }
    `;
    document.head.appendChild(style);

    const shell = document.createElement("div");
    shell.id = "happy-routes-safety-prompt";
    shell.innerHTML = `
      <div class="hr-safety-kicker">Safety Check</div>
      <h2 class="hr-safety-title">Are you safe?</h2>
      <p class="hr-safety-copy">Keep using the app normally. Tap OK within <span id="hr-safety-countdown">15</span> seconds or SOS will be sent automatically.</p>
      <div class="hr-safety-meta" id="hr-safety-meta"></div>
      <div class="hr-safety-actions">
        <button class="hr-safety-btn" id="hr-safety-ok-btn" type="button">OK</button>
        <div class="hr-safety-status" id="hr-safety-status"></div>
      </div>
    `;
    document.body.appendChild(shell);
    document.getElementById("hr-safety-ok-btn").addEventListener("click", respondSafe);
  }

  function setPromptStatus(message) {
    const el = document.getElementById("hr-safety-status");
    if (el) el.textContent = message || "";
  }

  function setPromptMeta(message) {
    const el = document.getElementById("hr-safety-meta");
    if (el) el.textContent = message || "";
  }

  function hidePrompt() {
    const shell = document.getElementById("happy-routes-safety-prompt");
    if (shell) shell.classList.remove("show");
    state.promptVisible = false;
    clearInterval(state.countdownTimer);
    setPromptStatus("");
  }

  function showPrompt() {
    ensurePromptShell();
    const shell = document.getElementById("happy-routes-safety-prompt");
    shell.classList.add("show");
    state.promptVisible = true;
  }

  async function requestJson(url, options) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(data.message || data.error || "Request failed");
      error.status = response.status;
      error.payload = data;
      throw error;
    }
    return data;
  }

  async function pushLocation() {
    if (!navigator.geolocation) return;
    try {
      const location = await new Promise((resolve, reject) => {
        navigator.geolocation.getCurrentPosition(
          (pos) => resolve({
            latitude: pos.coords.latitude,
            longitude: pos.coords.longitude,
            accuracy: Math.round(pos.coords.accuracy || 0),
          }),
          reject,
          { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
        );
      });
      await requestJson("/api/safety-monitoring/location", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(location),
      });
    } catch (error) {
      console.debug("Safety monitor location update skipped.", error);
    }
  }

  function scheduleFromState() {
    clearTimeout(state.promptTimer);
    clearTimeout(state.timeoutTimer);
    clearInterval(state.countdownTimer);

    if (!state.monitoring || !state.monitoring.active) {
      hidePrompt();
      return;
    }

    if (state.monitoring.awaiting_response) {
      const deadlineAt = parseIso(state.monitoring.response_deadline_at);
      const promptStartedAt = parseIso(state.monitoring.prompt_started_at);
      const stayName = state.monitoring.stay_name || "your stay";
      const secondsLeft = Math.max(0, Math.ceil(((deadlineAt || Date.now()) - Date.now()) / 1000));

      showPrompt();
      setPromptMeta(`Monitoring is active for ${stayName}.`);
      const countdownEl = document.getElementById("hr-safety-countdown");
      if (countdownEl) countdownEl.textContent = String(secondsLeft);
      state.timeoutTriggered = false;

      state.countdownTimer = setInterval(() => {
        const remaining = Math.max(0, Math.ceil(((deadlineAt || Date.now()) - Date.now()) / 1000));
        const countdownNode = document.getElementById("hr-safety-countdown");
        if (countdownNode) countdownNode.textContent = String(remaining);
      }, 250);

      const timeoutDelay = Math.max(0, (deadlineAt || Date.now()) - Date.now());
      state.timeoutTimer = setTimeout(() => {
        triggerTimeout();
      }, timeoutDelay);

      if (promptStartedAt && Date.now() - promptStartedAt > 1000) {
        setPromptStatus("");
      }
      return;
    }

    hidePrompt();
    const nextPromptAt = parseIso(state.monitoring.next_prompt_at);
    if (!nextPromptAt) return;
    const delay = Math.max(0, nextPromptAt - Date.now());
    state.promptTimer = setTimeout(() => {
      startPrompt();
    }, delay);
  }

  async function syncStatus() {
    try {
      const data = await requestJson("/api/safety-monitoring/status");
      state.monitoring = data;
      scheduleFromState();
      await pushLocation();
    } catch (error) {
      console.debug("Safety monitor sync failed.", error);
    } finally {
      state.syncTimer = setTimeout(syncStatus, 15000);
    }
  }

  async function startPrompt() {
    try {
      const data = await requestJson("/api/safety-monitoring/prompt", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      state.monitoring = data.monitoring;
      scheduleFromState();
    } catch (error) {
      if (error.status === 409 && error.payload && error.payload.monitoring) {
        state.monitoring = error.payload.monitoring;
        scheduleFromState();
        return;
      }
      console.debug("Safety prompt start failed.", error);
      await syncStatus();
    }
  }

  async function respondSafe() {
    setPromptStatus("Saving your response...");
    try {
      const data = await requestJson("/api/safety-monitoring/respond", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      state.monitoring = data.monitoring;
      hidePrompt();
      scheduleFromState();
    } catch (error) {
      setPromptStatus("Could not record response. Retrying...");
      console.debug("Safety response failed.", error);
      setTimeout(syncStatus, 1500);
    }
  }

  async function triggerTimeout() {
    if (state.timeoutTriggered) return;
    state.timeoutTriggered = true;
    setPromptStatus("No response recorded. Sending SOS...");
    await pushLocation();
    try {
      const data = await requestJson("/api/safety-monitoring/timeout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      state.monitoring = data.monitoring;
    } catch (error) {
      if (error.status === 409 && error.payload && error.payload.monitoring) {
        state.monitoring = error.payload.monitoring;
      } else {
        console.debug("Automatic SOS trigger failed.", error);
      }
    }
    hidePrompt();
    scheduleFromState();
  }

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) syncStatus();
  });

  window.addEventListener("focus", function () {
    syncStatus();
  });

  window.addEventListener("happyRoutes:safety-monitoring-activated", function () {
    syncStatus();
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", syncStatus, { once: true });
  } else {
    syncStatus();
  }
})();
