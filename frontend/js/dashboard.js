/* ══════════════════════════════════════════════════════
   dashboard.js — Practice Scenarios, History, Leaderboard
══════════════════════════════════════════════════════ */

// ── State ──────────────────────────────────────────────────
let scenarios    = [];
let editingId    = null;
let deletingId   = null;
let personaCount = 0;

// ── Init ───────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  await loadStats();
  await loadScenarios();
  initTabs();
  initModal();
  initDeleteModal();
  lucide.createIcons();
});

// ── Dashboard Stats ───────────────────────────────────────
async function loadStats() {
  try {
    const s = await Api.getStats();
    document.getElementById("stat-sessions").textContent    = s.total_sessions;
    document.getElementById("stat-avg").textContent         = s.avg_score ? `${s.avg_score}%` : "—";
    document.getElementById("stat-time").textContent        = s.practice_minutes ? `${s.practice_minutes} min` : "—";
    const imp = s.improvement_pct;
    document.getElementById("stat-improvement").textContent = imp !== undefined && imp !== 0
      ? `${imp > 0 ? "+" : ""}${imp}%` : "—";
  } catch (e) {
    console.warn("Stats unavailable:", e.message);
  }
}

// ── Scenario Cards ────────────────────────────────────────
async function loadScenarios() {
  try {
    scenarios = await Api.getScenarios();
  } catch (e) {
    scenarios = [];
  }
  renderScenarios();
}

function renderScenarios() {
  const grid  = document.getElementById("scenario-grid");
  const empty = document.getElementById("scenarios-empty");
  grid.innerHTML = "";

  if (!scenarios.length) {
    empty.style.display = "block";
    return;
  }
  empty.style.display = "none";

  scenarios.forEach(sc => {
    const avgScore   = sc.avg_score || 0;
    const completed  = sc.completed || 0;
    const badgeClass = { beginner: "beginner", intermediate: "intermediate", advanced: "advanced" }[sc.difficulty] || "intermediate";
    const personas   = sc.personas || [];
    const firstPersona = personas[0];

    const card = document.createElement("div");
    card.className = "scenario-card";
    card.innerHTML = `
      <div class="card-top">
        <span class="badge ${badgeClass}">${sc.difficulty || "intermediate"}</span>
        <div class="avg-score-wrap">
          <div class="avg-score-val ${avgScore === 0 ? "low" : ""}">${avgScore}%</div>
          <div class="avg-score-label">avg score</div>
        </div>
      </div>
      <div class="card-title">${esc(sc.title)}</div>
      <div class="card-desc">${esc(sc.description || "")}</div>
      <div class="card-meta">
        <span><i data-lucide="clock" width="12" height="12"></i> ${sc.duration_minutes || 15} min</span>
        <span><i data-lucide="check-circle" width="12" height="12"></i> ${completed} completed</span>
      </div>
      <div class="card-actions">
        <button class="btn-practice" data-id="${sc._id}" data-title="${esc(sc.title)}" data-persona="${firstPersona ? esc(firstPersona.name) : ""}">
          <i data-lucide="play" width="13" height="13"></i> Start Practice
        </button>
        <button class="btn-icon" title="Edit" data-edit="${sc._id}">
          <i data-lucide="pencil" width="13" height="13"></i>
        </button>
        <button class="btn-icon danger" title="Delete" data-delete="${sc._id}" data-name="${esc(sc.title)}">
          <i data-lucide="trash-2" width="13" height="13"></i>
        </button>
      </div>
    `;

    // Start Practice
    card.querySelector(".btn-practice").addEventListener("click", (e) => {
      const id = e.currentTarget.dataset.id;
      window.location.href = `session.html?scenario_id=${id}`;
    });

    // Edit
    card.querySelector("[data-edit]").addEventListener("click", () => openEditModal(sc));

    // Delete
    card.querySelector("[data-delete]").addEventListener("click", (e) => {
      deletingId = e.currentTarget.dataset.id;
      document.getElementById("delete-name").textContent = e.currentTarget.dataset.name;
      document.getElementById("delete-modal").classList.add("open");
    });

    grid.appendChild(card);
  });

  lucide.createIcons();
}

// ── Tabs ───────────────────────────────────────────────────
function initTabs() {
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", async () => {
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));
      btn.classList.add("active");
      const pane = document.getElementById(`pane-${btn.dataset.tab}`);
      pane.classList.add("active");

      if (btn.dataset.tab === "history") await loadHistory();
      if (btn.dataset.tab === "leaderboard") await loadLeaderboard();
    });
  });
}

// ── Session History ───────────────────────────────────────
async function loadHistory() {
  const tbody = document.getElementById("history-tbody");
  const empty = document.getElementById("history-empty");
  tbody.innerHTML = "<tr><td colspan='4' style='padding:20px;text-align:center;color:var(--gray-400)'>Loading…</td></tr>";

  try {
    const rows = await Api.getSessionHistory();
    tbody.innerHTML = "";
    if (!rows.length) {
      empty.style.display = "block";
      document.getElementById("history-table").style.display = "none";
      return;
    }
    rows.forEach(r => {
      const score = r.overall_score || 0;
      const pillClass = score >= 70 ? "high" : score >= 40 ? "mid" : "low";
      const date = r.generated_at ? new Date(r.generated_at).toLocaleDateString() : "—";
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><code style="font-size:.75rem;background:var(--gray-100);padding:2px 6px;border-radius:4px;">${r.session_id}</code></td>
        <td>${esc(r.persona || "Unknown")}</td>
        <td><span class="score-pill ${pillClass}">${score}%</span></td>
        <td>${date}</td>
      `;
      tbody.appendChild(tr);
    });
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan='4' style='color:var(--danger);padding:16px;'>${e.message}</td></tr>`;
  }
}

// ── Leaderboard ───────────────────────────────────────────
async function loadLeaderboard() {
  const list  = document.getElementById("leaderboard-list");
  const empty = document.getElementById("lb-empty");
  list.innerHTML = "";

  try {
    const items = await Api.getLeaderboard();
    if (!items.length) { empty.style.display = "block"; return; }
    empty.style.display = "none";

    items.forEach(item => {
      const rankClass = item.rank === 1 ? "gold" : item.rank === 2 ? "silver" : item.rank === 3 ? "bronze" : "other";
      const medal = { 1: "🥇", 2: "🥈", 3: "🥉" }[item.rank] || `#${item.rank}`;
      const div = document.createElement("div");
      div.className = "lb-item";
      div.innerHTML = `
        <div class="lb-rank ${rankClass}">${medal}</div>
        <div class="lb-info">
          <div class="lb-name">${esc(item.persona || "Unknown")}</div>
          <div class="lb-sub">Session ${item.session_id} · ${item.difficulty || ""}</div>
        </div>
        <div class="lb-score">${item.overall_score}%</div>
      `;
      list.appendChild(div);
    });
  } catch (e) {
    list.innerHTML = `<p style="color:var(--danger);padding:16px;">${e.message}</p>`;
  }
}

// ── Create / Edit Modal ───────────────────────────────────
function initModal() {
  document.getElementById("btn-create-scenario").addEventListener("click", openCreateModal);
  document.getElementById("modal-close").addEventListener("click",  closeModal);
  document.getElementById("modal-cancel").addEventListener("click", closeModal);
  document.getElementById("modal-save").addEventListener("click",   saveScenario);
  document.getElementById("btn-add-persona").addEventListener("click", () => addPersonaItem());
  document.getElementById("scenario-modal").addEventListener("click", e => {
    if (e.target === e.currentTarget) closeModal();
  });
}

function openCreateModal() {
  editingId = null;
  document.getElementById("modal-title").textContent = "Create Scenario";
  clearForm();
  addPersonaItem(); // start with 1 blank persona
  document.getElementById("scenario-modal").classList.add("open");
  lucide.createIcons();
}

function openEditModal(sc) {
  editingId = sc._id;
  document.getElementById("modal-title").textContent = "Edit Scenario";
  clearForm();

  document.getElementById("sc-title").value      = sc.title || "";
  document.getElementById("sc-desc").value        = sc.description || "";
  document.getElementById("sc-difficulty").value  = sc.difficulty || "intermediate";
  document.getElementById("sc-duration").value    = String(sc.duration_minutes || 15);
  document.getElementById("sc-category").value    = sc.category || "Discovery";
  document.getElementById("sc-skills").value      = (sc.skills || []).join(", ");

  (sc.personas || []).forEach(p => addPersonaItem(p));

  document.getElementById("scenario-modal").classList.add("open");
  lucide.createIcons();
}

function closeModal() {
  document.getElementById("scenario-modal").classList.remove("open");
  editingId = null;
}

function clearForm() {
  ["sc-title","sc-desc","sc-skills"].forEach(id => document.getElementById(id).value = "");
  document.getElementById("sc-difficulty").value = "intermediate";
  document.getElementById("sc-duration").value   = "15";
  document.getElementById("sc-category").value   = "Discovery";
  document.getElementById("personas-list").innerHTML = "";
  personaCount = 0;
}

function addPersonaItem(data = {}) {
  personaCount++;
  const idx = personaCount;
  const list = document.getElementById("personas-list");
  const wrap = document.createElement("div");
  wrap.className = "persona-item";
  wrap.dataset.personaIdx = idx;

  const colorOpts = ["#6366f1","#10b981","#f59e0b","#ef4444","#8b5cf6","#06b6d4"].map(c =>
    `<option value="${c}" ${(data.avatar_color||"#6366f1")===c?"selected":""}>${c}</option>`
  ).join("");

  wrap.innerHTML = `
    <div class="persona-item-header" data-target="pb-${idx}">
      <span style="font-size:.82rem;font-weight:600;color:var(--gray-700);">
        <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${data.avatar_color||"#6366f1"};margin-right:6px;"></span>
        ${data.name || `Persona ${idx}`}
      </span>
      <div style="display:flex;gap:6px;align-items:center;">
        <button class="btn-icon" onclick="removePersona(${idx})" title="Remove"><i data-lucide="trash-2" width="12" height="12"></i></button>
        <i data-lucide="chevron-down" width="14" height="14" style="color:var(--gray-400);"></i>
      </div>
    </div>
    <div class="persona-item-body open" id="pb-${idx}">
      <div>
        <label class="form-label">Name</label>
        <input class="form-input persona-name" type="text" placeholder="e.g., Oindrila" value="${esc(data.name||'')}" />
      </div>
      <div class="form-row">
        <div>
          <label class="form-label">Role</label>
          <input class="form-input persona-role" type="text" placeholder="e.g., CIO" value="${esc(data.role||'')}" />
        </div>
        <div>
          <label class="form-label">Company</label>
          <input class="form-input persona-company" type="text" placeholder="e.g., SMBH" value="${esc(data.company||'')}" />
        </div>
      </div>
      <div>
        <label class="form-label">Personality / Behaviour</label>
        <input class="form-input persona-personality" type="text" placeholder="e.g., skeptical but open to ideas" value="${esc(data.personality||'')}" />
      </div>
      <div>
        <label class="form-label">Common Objections</label>
        <input class="form-input persona-objections" type="text" placeholder="e.g., too expensive, need approval" value="${esc(data.objections||'')}" />
      </div>
      <div>
        <label class="form-label">Avatar Color</label>
        <select class="form-select persona-color">${colorOpts}</select>
      </div>
    </div>
  `;

  // toggle collapse
  wrap.querySelector(".persona-item-header").addEventListener("click", function(e) {
    if (e.target.closest(".btn-icon")) return;
    const body = document.getElementById(this.dataset.target);
    body.classList.toggle("open");
  });

  list.appendChild(wrap);
  lucide.createIcons();
}

function removePersona(idx) {
  const el = document.querySelector(`[data-persona-idx="${idx}"]`);
  if (el) el.remove();
}

async function saveScenario() {
  const title = document.getElementById("sc-title").value.trim();
  const desc  = document.getElementById("sc-desc").value.trim();
  if (!title || !desc) { alert("Title and Description are required."); return; }

  const skillsRaw = document.getElementById("sc-skills").value.trim();
  const skills = skillsRaw ? skillsRaw.split(",").map(s => s.trim()).filter(Boolean) : [];

  // collect personas
  const personaItems = document.querySelectorAll(".persona-item");
  const personas = [];
  personaItems.forEach(item => {
    const name = item.querySelector(".persona-name")?.value.trim() || "Unnamed";
    personas.push({
      name,
      role:        item.querySelector(".persona-role")?.value.trim()        || "",
      company:     item.querySelector(".persona-company")?.value.trim()     || "",
      personality: item.querySelector(".persona-personality")?.value.trim() || "",
      objections:  item.querySelector(".persona-objections")?.value.trim()  || "",
      avatar_color:item.querySelector(".persona-color")?.value              || "#6366f1",
    });
  });

  const payload = {
    title,
    description:       desc,
    difficulty:        document.getElementById("sc-difficulty").value,
    duration_minutes:  parseInt(document.getElementById("sc-duration").value),
    category:          document.getElementById("sc-category").value,
    skills,
    personas,
  };

  const saveBtn = document.getElementById("modal-save");
  saveBtn.disabled = true;
  saveBtn.innerHTML = `<i data-lucide="loader-2" width="14" height="14"></i> Saving…`;
  lucide.createIcons();

  try {
    if (editingId) {
      await Api.updateScenario(editingId, payload);
    } else {
      await Api.createScenario(payload);
    }
    closeModal();
    await loadScenarios();
    await loadStats();
  } catch (e) {
    alert("Error: " + e.message);
  } finally {
    saveBtn.disabled = false;
    saveBtn.innerHTML = `<i data-lucide="save" width="14" height="14"></i> Save Scenario`;
    lucide.createIcons();
  }
}

// ── Delete Modal ──────────────────────────────────────────
function initDeleteModal() {
  document.getElementById("delete-cancel").addEventListener("click", () => {
    document.getElementById("delete-modal").classList.remove("open");
    deletingId = null;
  });
  document.getElementById("delete-confirm").addEventListener("click", async () => {
    if (!deletingId) return;
    try {
      await Api.deleteScenario(deletingId);
      document.getElementById("delete-modal").classList.remove("open");
      deletingId = null;
      await loadScenarios();
      await loadStats();
    } catch (e) {
      alert("Error: " + e.message);
    }
  });
  document.getElementById("delete-modal").addEventListener("click", e => {
    if (e.target === e.currentTarget) {
      document.getElementById("delete-modal").classList.remove("open");
      deletingId = null;
    }
  });
}

// ── Utility ───────────────────────────────────────────────
function esc(str) {
  return String(str || "")
    .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;").replace(/'/g,"&#39;");
}
