/* ══════════════════════════════════════════════════════
   session.js — Live session logic
   • Continuous voice mode (Web Speech API)
   • Avatar mouth animation while AI speaks
   • PIP webcam
   • Live transcript
   • End session → scores overlay
══════════════════════════════════════════════════════ */

// ── State ──────────────────────────────────────────────────
let sessionId        = null;
let scenarioData     = null;
let personaData      = null;
let timerInterval    = null;
let timerSeconds     = 0;
let isPaused         = false;
let isAiSpeaking     = false;
let mouthAnimFrame   = null;
let recognition      = null;
let micEnabled       = true;
let camEnabled       = false;
let msgCounter       = 0;    // for timestamps

// ── Boot ───────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  const params     = new URLSearchParams(window.location.search);
  const scenarioId = params.get("scenario_id");

  if (!scenarioId) {
    alert("No scenario selected. Returning to dashboard.");
    window.location.href = "index.html";
    return;
  }

  try {
    const data = await Api.startSession({ scenario_id: scenarioId, persona_index: 0 });
    sessionId   = data.session_id;
    scenarioData = data.scenario;
    personaData  = data.persona;
  } catch (e) {
    alert("Could not start session: " + e.message);
    window.location.href = "index.html";
    return;
  }

  // UI setup
  document.getElementById("nav-scenario-title").textContent = scenarioData?.title || "Role-play Session";
  setPersonaUI(personaData);

  // Timer
  startTimer();

  // Webcam PIP
  initWebcam();

  // Panel tabs
  initPanelTabs();

  // Controls
  document.getElementById("ctrl-mic").addEventListener("click", toggleMic);
  document.getElementById("ctrl-cam").addEventListener("click", toggleCam);
  document.getElementById("btn-pause").addEventListener("click", togglePause);
  document.getElementById("btn-end-session").addEventListener("click", () => {
    document.getElementById("end-confirm-overlay").classList.add("show");
  });
  document.getElementById("btn-cancel-end").addEventListener("click", () => {
    document.getElementById("end-confirm-overlay").classList.remove("show");
  });
  document.getElementById("btn-confirm-end").addEventListener("click", () => {
    document.getElementById("end-confirm-overlay").classList.remove("show");
    endSession();
  });
  document.getElementById("btn-back-dashboard").addEventListener("click", () => window.location.href = "index.html");


  // Continuous voice recognition
  initVoiceRecognition();

  // Initial AI greeting
  await sendAiMessage("Hello! I'm ready to speak with you.");

  lucide.createIcons();
});

// ── Persona UI ─────────────────────────────────────────────
function setPersonaUI(p) {
  if (!p) return;
  const name = p.name || "Customer";
  const role = [p.role, p.company].filter(Boolean).join(" • ");
  document.getElementById("overlay-name").textContent = name;
  document.getElementById("overlay-role").textContent = role;
  document.getElementById("overlay-status").textContent = "Speaking";
  document.getElementById("att-name").textContent = name;
  document.getElementById("att-role").textContent = role || "AI Customer";
  document.getElementById("att-avatar").textContent = name[0]?.toUpperCase() || "A";

  const color = p.avatar_color || "#6366f1";
  document.getElementById("att-avatar").style.background = color;
}

// ── Timer ──────────────────────────────────────────────────
function startTimer() {
  timerInterval = setInterval(() => {
    if (!isPaused) {
      timerSeconds++;
      const mm = String(Math.floor(timerSeconds / 60)).padStart(2, "0");
      const ss = String(timerSeconds % 60).padStart(2, "0");
      document.getElementById("timer-display").textContent = `${mm}:${ss}`;
    }
  }, 1000);
}

// ── Pause / Resume ─────────────────────────────────────────
function togglePause() {
  isPaused = !isPaused;
  const btn = document.getElementById("btn-pause");
  if (isPaused) {
    stopRecognition();
    btn.innerHTML = `<i data-lucide="play" width="14" height="14"></i> Resume`;
    document.getElementById("overlay-status").textContent = "Paused";
  } else {
    startRecognition();
    btn.innerHTML = `<i data-lucide="pause" width="14" height="14"></i> Pause`;
    document.getElementById("overlay-status").textContent = "Listening";
  }
  lucide.createIcons();
}

// ── Webcam PIP ─────────────────────────────────────────────
async function initWebcam() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    const vid = document.getElementById("pip-video");
    vid.srcObject = stream;
    vid.style.display = "block";
    document.getElementById("pip-fallback").style.display = "none";
    camEnabled = true;
    document.getElementById("ctrl-cam").classList.add("active");
  } catch {
    console.warn("Webcam not available.");
  }
}

function toggleCam() {
  const vid = document.getElementById("pip-video");
  const btn = document.getElementById("ctrl-cam");
  if (camEnabled) {
    vid.srcObject?.getTracks().forEach(t => t.stop());
    vid.srcObject = null;
    document.getElementById("pip-fallback").style.display = "flex";
    camEnabled = false;
    btn.classList.remove("active");
  } else {
    initWebcam();
  }
}

// ── Voice Recognition (continuous) ────────────────────────
function initVoiceRecognition() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    console.warn("Web Speech API not available. Falling back to text input.");
    showFallbackInput();
    return;
  }

  recognition = new SR();
  recognition.continuous  = true;
  recognition.interimResults = true;
  recognition.lang        = "en-US";

  let finalBuffer = "";
  let silenceTimer = null;

  recognition.onstart = () => {
    document.getElementById("listening-indicator").style.display = "flex";
    document.getElementById("overlay-status").textContent = "Listening";
  };

  recognition.onresult = (event) => {
    if (isAiSpeaking || isPaused) return;

    let interim = "";
    let final   = "";

    for (let i = event.resultIndex; i < event.results.length; i++) {
      const t = event.results[i][0].transcript;
      if (event.results[i].isFinal) final += t;
      else interim += t;
    }

    if (final) {
      finalBuffer += " " + final.trim();
      clearTimeout(silenceTimer);
      silenceTimer = setTimeout(async () => {
        const text = finalBuffer.trim();
        finalBuffer = "";
        if (text.length > 1) {
          await handleUserMessage(text);
        }
      }, 900);
    }
  };

  recognition.onerror = (e) => {
    if (e.error !== "no-speech" && e.error !== "aborted") {
      console.warn("Speech error:", e.error);
    }
  };

  recognition.onend = () => {
    document.getElementById("listening-indicator").style.display = "none";
    // Auto-restart if not paused or speaking
    if (!isPaused && !isAiSpeaking && micEnabled) {
      try { recognition.start(); } catch {}
    }
  };

  startRecognition();
}

function startRecognition() {
  if (!recognition) return;
  try { recognition.start(); } catch {}
}

function stopRecognition() {
  if (!recognition) return;
  try { recognition.stop(); } catch {}
}

function toggleMic() {
  micEnabled = !micEnabled;
  const btn = document.getElementById("ctrl-mic");
  if (micEnabled) {
    btn.classList.remove("muted");
    btn.innerHTML = `<i data-lucide="mic" width="18" height="18"></i>`;
    startRecognition();
  } else {
    btn.classList.add("muted");
    btn.innerHTML = `<i data-lucide="mic-off" width="18" height="18"></i>`;
    stopRecognition();
  }
  lucide.createIcons();
}

// Fallback text input if browser lacks Speech API
function showFallbackInput() {
  const panel = document.getElementById("ppane-transcript");
  panel.insertAdjacentHTML("beforeend", `
    <div style="display:flex;gap:8px;margin-top:auto;padding-top:12px;border-top:1px solid var(--gray-200);">
      <input id="fallback-input" type="text" class="form-input" placeholder="Type your message…" style="flex:1;" />
      <button id="fallback-send" class="btn btn-primary">Send</button>
    </div>
  `);
  // switch to transcript tab
  document.getElementById("ptab-transcript").click();

  const input = document.getElementById("fallback-input");
  document.getElementById("fallback-send").addEventListener("click", async () => {
    const text = input.value.trim();
    if (text) { input.value = ""; await handleUserMessage(text); }
  });
  input.addEventListener("keydown", async (e) => {
    if (e.key === "Enter") { const text = input.value.trim(); if (text) { input.value = ""; await handleUserMessage(text); } }
  });
}

// ── Message Handling ───────────────────────────────────────
async function handleUserMessage(text) {
  if (isAiSpeaking) return;

  stopRecognition();
  appendTranscriptMsg("user", text);

  document.getElementById("overlay-status").textContent = "Thinking…";
  document.getElementById("speaking-badge").classList.remove("show");

  try {
    const res = await Api.sendMessage(sessionId, text);
    await sendAiMessage(res.reply, res.audio_url);
  } catch (e) {
    console.error("Message error:", e);
    if (!isPaused && micEnabled) startRecognition();
  }
}

async function sendAiMessage(text, audioUrl) {
  if (text && text !== "Hello! I'm ready to speak with you.") {
    appendTranscriptMsg("ai", text);
  }

  isAiSpeaking = true;
  document.getElementById("speaking-badge").classList.add("show");
  document.getElementById("overlay-status").textContent = "Speaking";
  startMouthAnimation();

  // Play TTS audio
  if (audioUrl) {
    await playAudio(`http://localhost:8000${audioUrl.replace("http://localhost:8000","")}`);
  } else {
    // fallback: browser TTS
    await browserTTS(text);
  }

  stopMouthAnimation();
  document.getElementById("speaking-badge").classList.remove("show");
  document.getElementById("overlay-status").textContent = "Listening";
  isAiSpeaking = false;

  if (!isPaused && micEnabled) startRecognition();
}

function playAudio(url) {
  return new Promise((resolve) => {
    const audio = new Audio(url);
    audio.onended  = resolve;
    audio.onerror  = resolve;
    audio.play().catch(resolve);
  });
}

function browserTTS(text) {
  return new Promise((resolve) => {
    if (!window.speechSynthesis) { resolve(); return; }
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.rate  = 1;
    utt.pitch = 1.1;
    utt.onend = resolve;
    utt.onerror = resolve;
    window.speechSynthesis.speak(utt);
  });
}

// ── Avatar Mouth Animation ─────────────────────────────────
function startMouthAnimation() {
  const mouthClosed = document.getElementById("mouth-closed");
  const mouthOpen   = document.getElementById("mouth-open");
  let frame = 0;

  function animate() {
    frame++;
    if (frame % 6 < 3) {
      mouthClosed.style.display = "none";
      mouthOpen.style.display   = "block";
    } else {
      mouthClosed.style.display = "block";
      mouthOpen.style.display   = "none";
    }
    mouthAnimFrame = requestAnimationFrame(animate);
  }
  mouthAnimFrame = requestAnimationFrame(animate);
}

function stopMouthAnimation() {
  if (mouthAnimFrame) cancelAnimationFrame(mouthAnimFrame);
  document.getElementById("mouth-closed").style.display = "block";
  document.getElementById("mouth-open").style.display   = "none";
}

// ── Transcript ─────────────────────────────────────────────
function appendTranscriptMsg(role, text) {
  // Switch to transcript tab to show message
  const isTranscriptActive = document.getElementById("ppane-transcript").style.display !== "none";
  
  msgCounter++;
  const elapsed = timerSeconds;
  const mm = String(Math.floor(elapsed / 60)).padStart(2, "0");
  const ss = String(elapsed % 60).padStart(2, "0");
  const timeStr = `${mm}:${ss}`;

  const isUser = role === "user";
  const name   = isUser ? "You" : (personaData?.name || "Customer");
  const initials = isUser ? "OD" : (personaData?.name?.[0]?.toUpperCase() || "A");
  const avatarClass = isUser ? "user" : "ai";

  const div = document.createElement("div");
  div.className = "transcript-msg";
  div.innerHTML = `
    <div class="msg-avatar ${avatarClass}">${initials}</div>
    <div class="msg-content-wrap">
      <div class="msg-header">
        <span class="msg-name">${name}</span>
        <span class="msg-time">${timeStr}</span>
      </div>
      <div class="msg-text">${esc(text)}</div>
    </div>
  `;

  const container = document.getElementById("transcript-messages");
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

// ── Panel Tabs ─────────────────────────────────────────────
function initPanelTabs() {
  const tabs  = ["coaching", "transcript", "metrics", "attendees"];
  document.querySelectorAll(".panel-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".panel-tab").forEach(b => b.classList.remove("active"));
      tabs.forEach(t => { document.getElementById(`ppane-${t}`).style.display = "none"; });
      btn.classList.add("active");
      document.getElementById(`ppane-${btn.dataset.panel}`).style.display = "flex";
    });
  });
}

// ── End Session ────────────────────────────────────────────
async function endSession() {
  clearInterval(timerInterval);

  stopRecognition();
  window.speechSynthesis?.cancel();
  stopMouthAnimation();

  const endBtn = document.getElementById("btn-end-session");
  endBtn.disabled = true;
  endBtn.textContent = "Evaluating…";

  try {
    const result = await Api.endSession(sessionId);
    showScoreOverlay(result);
  } catch (e) {
    alert("Could not end session: " + e.message);
    endBtn.disabled = false;
    endBtn.textContent = "End Session";
  }
}

function showScoreOverlay(result) {
  const scores = result.scores || {};
  const overall = scores.overall || 0;
  const comm    = scores.communication || 0;
  const conf    = scores.confidence    || 0;
  const obj     = scores.objection     || 0;

  document.getElementById("score-ring-val").textContent = `${overall}%`;
  document.getElementById("sc-comm").textContent    = `${comm}%`;
  document.getElementById("sc-conf").textContent    = `${conf}%`;
  document.getElementById("sc-obj").textContent     = `${obj}%`;
  document.getElementById("sc-overall").textContent = `${overall}%`;

  // Animate ring
  const circle = document.getElementById("score-circle");
  const circumference = 314;
  const offset = circumference - (overall / 100) * circumference;
  setTimeout(() => {
    circle.style.transition = "stroke-dashoffset 1s ease";
    circle.style.strokeDashoffset = offset;
  }, 100);

  // Show eval text (stripped of score lines)
  const evalLines = (result.evaluation || "").split("\n")
    .filter(l => !l.match(/OVERALL_SCORE|COMMUNICATION_SCORE|CONFIDENCE_SCORE|OBJECTION_SCORE/))
    .join("\n").trim();
  document.getElementById("eval-text").textContent = evalLines;

  // Fill live metrics bars too
  updateMetricBars(comm, conf, obj, overall);
  
  document.getElementById("score-overlay").classList.add("show");
  lucide.createIcons();
}

function updateMetricBars(comm, conf, obj, overall) {
  document.getElementById("m-comm").textContent    = `${comm}%`;
  document.getElementById("m-conf").textContent    = `${conf}%`;
  document.getElementById("m-obj").textContent     = `${obj}%`;
  document.getElementById("m-overall").textContent = `${overall}%`;
  document.getElementById("bar-comm").style.width    = `${comm}%`;
  document.getElementById("bar-conf").style.width    = `${conf}%`;
  document.getElementById("bar-obj").style.width     = `${obj}%`;
  document.getElementById("bar-overall").style.width = `${overall}%`;
}

// ── Utility ─────────────────────────────────────────────────
function esc(str) {
  return String(str || "")
    .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}
