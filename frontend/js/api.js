/* ══════════════════════════════════════════════════════
   api.js — Centralized API client
   All calls point to FastAPI at localhost:8000
══════════════════════════════════════════════════════ */

const API = "http://localhost:8000";

async function apiFetch(path, opts = {}) {
  const res = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...opts.headers },
    ...opts,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "API error");
  }
  return res.json();
}

// ── Dashboard Stats ────────────────────────────────────────
const Api = {
  getStats:          ()          => apiFetch("/dashboard/stats"),
  getScenarios:      ()          => apiFetch("/scenarios"),
  createScenario:    (data)      => apiFetch("/scenarios", { method: "POST", body: JSON.stringify(data) }),
  updateScenario:    (id, data)  => apiFetch(`/scenarios/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteScenario:    (id)        => apiFetch(`/scenarios/${id}`, { method: "DELETE" }),

  startSession:      (data)      => apiFetch("/session/start", { method: "POST", body: JSON.stringify(data) }),
  sendMessage:       (sid, text) => apiFetch(`/session/${sid}/message`, { method: "POST", body: JSON.stringify({ text }) }),
  endSession:        (sid)       => apiFetch(`/session/${sid}/end`, { method: "POST" }),
  getTranscript:     (sid)       => apiFetch(`/session/${sid}/transcript`),

  getLeaderboard:    ()          => apiFetch("/leaderboard"),
  getWeakestSkills:  ()          => apiFetch("/weakest-skills"),
  getPersonaAnalytics: ()        => apiFetch("/persona-analytics"),
  getSessionHistory: ()          => apiFetch("/session-history"),

  audioUrl: (sid)                => `${API}/session/${sid}/audio`,
};

window.Api = Api;
