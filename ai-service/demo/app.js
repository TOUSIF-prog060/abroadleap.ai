/* LeapTutor AI demo client.
   Plays the role of the LeapOS frontend: it sends the identity headers the main backend would send.
   Voice uses the browser's built-in Web Speech API (free, no key). Best in Chrome or Edge. */

const TUTOR_ID = "tut_demo_german";
const TENANT = "germanleap";
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// Teacher replies mark German with <de>…</de> and the phrase to repeat with <practice>…</practice>:
// escape everything first, then turn only those two tags back into styling.
const renderSpoken = (s) => esc(s)
  .replace(/&lt;practice&gt;([\s\S]*?)&lt;\/practice&gt;/g, '<b class="say-practice">$1</b>')
  .replace(/&lt;de&gt;([\s\S]*?)&lt;\/de&gt;/g, '<b class="say-de">$1</b>')
  .replace(/&lt;\/?(de|practice)&gt;/g, "");

// Line icons (24px grid, 1.8 stroke): one consistent set for navigation, scenes and the report.
const ICONS = {
  chat: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z",
  speech: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z M8.5 10.5h7 M8.5 13.5h4.5",
  mic: "M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3z M19 11a7 7 0 0 1-14 0 M12 18v3",
  micoff: "M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3z M19 11a7 7 0 0 1-14 0 M12 18v3 M3 3l18 18",
  test: "M9 3.5h6v3H9z M7 5H5v16h14V5h-2 M9 13l2 2 4-4",
  memory: "M7 3c0 5 10 5 10 9s-10 4-10 9 M17 3c0 5-10 5-10 9s10 4 10 9 M8.5 7h7 M8.5 17h7",
  studio: "M4 6h10 M18 6h2 M16 4v4 M4 12h4 M12 12h8 M10 10v4 M4 18h12 M18 16v4",
  insights: "M4 20V11 M10 20V4 M16 20v-7 M21 20H3",
  check: "M5 12.5l4.5 4.5L19 7",
  keyboard: "M3 6h18v12H3z M6.5 10h1 M10.5 10h1 M14.5 10h1 M7 14h10",
  speaker: "M4 9h4l5-4v14l-5-4H4z M16.5 8.5a5 5 0 0 1 0 7 M19 6a8.5 8.5 0 0 1 0 12",
  arrow: "M5 12h14 M13 6l6 6-6 6",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0",
  target: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2",
  bakery: "M4 11a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4c0 1.5-1 2-2 2v6H6v-6c-1 0-2-.5-2-2z M10 10v3 M14 10v3",
  restaurant: "M7 3v8 M5 3v5a2 2 0 0 0 4 0V3 M7 11v10 M17 21V3c-2 1-3 4-3 7s1 3 3 3",
  train: "M6 4h12a2 2 0 0 1 2 2v9a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3V6a2 2 0 0 1 2-2z M4 11h16 M8 14.5h.01 M16 14.5h.01 M7 21l2-3 M17 21l-2-3",
  hotel: "M3 19V6 M21 19v-6a3 3 0 0 0-3-3h-8v5 M3 15h18 M6.5 12h.01",
  map: "M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z M12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  doctor: "M6 3v6a4 4 0 0 0 8 0V3 M10 13v3a5 5 0 0 0 10 0v-1.5 M20 14.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z",
  pharmacy: "M10.5 20.5l10-10a5 5 0 0 0-7-7l-10 10a5 5 0 0 0 7 7z M8.5 8.5l7 7",
  home: "M3 11l9-7 9 7 M5 10v10h14V10 M10 20v-6h4v6",
  building: "M3 21h18 M4 10h16 M12 3l8 5H4z M6 10v8 M10 10v8 M14 10v8 M18 10v8",
  briefcase: "M4 7h16v12H4z M9 7V5h6v2 M4 12h16",
  coffee: "M4 8h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z M17 9h1.5a2.5 2.5 0 0 1 0 5H17 M8 2.5V5 M12 2.5V5",
  teacher: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0",
  spark: "M12 3v4 M12 17v4 M3 12h4 M17 12h4 M6 6l2.5 2.5 M15.5 15.5L18 18 M6 18l2.5-2.5 M15.5 8.5L18 6",
  alert: "M12 3l9.5 17h-19z M12 10v4 M12 17.5h.01",
  globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M3 12h18 M12 3c2.5 2.5 3.5 5.5 3.5 9s-1 6.5-3.5 9c-2.5-2.5-3.5-5.5-3.5-9s1-6.5 3.5-9z",
  list: "M8 6h13 M8 12h13 M8 18h13 M3.5 6h.01 M3.5 12h.01 M3.5 18h.01",
};
const icon = (name) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name] || ICONS.chat}"/></svg>`;
function hydrateIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    if (el.querySelector(":scope > svg.i")) return;
    el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon));
  });
}
const VIEW_TITLES = { chat: "AI Tutor", speaking: "Speaking Room", tests: "Practice Tests", memory: "Learner Memory",
  studio: "Tutor Studio", insights: "Class Insights" };

let me = { role: "student", id: "stu_aarav", name: "Aarav" };
let conversationId = null;
let providerName = "offline";

// ---------------------------------------------------------------- API helpers
function headers(json = true) {
  const h = { "X-Tenant-Id": TENANT, "X-User-Id": me.id, "X-User-Role": me.role };
  if (json) h["Content-Type"] = "application/json";
  return h;
}
async function api(path, opts = {}) {
  const res = await fetch(path, { ...opts, headers: { ...headers(!(opts.body instanceof FormData)), ...(opts.headers || {}) } });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail?.message || (typeof data.detail === "string" ? data.detail : `HTTP ${res.status}`));
    err.status = res.status; err.detail = data.detail; throw err;
  }
  return data;
}
function toast(msg, ms = 3200) {
  const t = $("#toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.add("hidden"), ms);
}
const pct = (x) => Math.round((x || 0) * 100);
const barColor = (m, status) => (status === "strong" || m >= 0.75 ? "var(--mint)" : m < 0.4 ? "var(--red)" : "var(--amber)");
const exampleHtml = (e) => e.span && e.fix
  ? `<s>${esc(e.span)}</s> → <b>${esc(e.fix)}</b> <span class="muted">in “${esc(e.original)}”</span>`
  : `<s>${esc(e.original)}</s> → <b>${esc(e.corrected)}</b>`;

// ---------------------------------------------------------------- navigation & identity
function show(view) {
  $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${view}`));
  $$("#nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  $("#crumb").textContent = VIEW_TITLES[view] || "";
  if (view === "memory") loadMemory();
  if (view === "studio") loadStudio();
  if (view === "insights") loadInsights();
  if (view === "speaking") loadScenarios();
  if (view === "chat") loadMemoryMini();
  if (view === "tests") loadTests();
}
$$("#nav button").forEach((b) => b.addEventListener("click", () => show(b.dataset.view)));
$$("[data-goto]").forEach((b) => b.addEventListener("click", () => show(b.dataset.goto)));

$("#identity").addEventListener("change", (e) => {
  const [role, id, name] = e.target.value.split("|");
  me = { role, id, name };
  voiceConsent = null;   // consent is per user
  applyRole();
  restoreChat();
  startMemoryStream();
  show(role === "teacher" ? "studio" : "chat");
});
function applyRole() {
  $$(".staff-only").forEach((el) => el.classList.toggle("hidden", me.role === "student"));
  $("#whoAvatar").textContent = (me.name.replace(/^Frau /, "")[0] || "?").toUpperCase();
}

async function loadHealth() {
  try {
    const h = await (await fetch("/v1/health")).json();
    providerName = h.llm.provider;
    const b = $("#providerBadge");
    if (h.llm.provider === "offline") {
      b.textContent = "Offline mode · rules + course notes";
      b.className = "badge offline";
      b.title = h.note || "No AI model connected. Add OPENAI_API_KEY to ai-service/.env to enable ChatGPT.";
      if (h.note) b.textContent = "Offline mode · add OpenAI key";
    } else {
      b.textContent = `ChatGPT · ${h.llm.model}`;
      b.className = "badge live";
      b.title = `LLM: ${h.llm.provider} ${h.llm.model} | Embeddings: ${h.embeddings.provider} ${h.embeddings.model}`;
    }
  } catch { $("#providerBadge").textContent = "AI service unreachable"; }
}

// ---------------------------------------------------------------- AI TUTOR CHAT
const SUGGESTIONS = [
  "When do I use sein in the Perfekt?",
  "Gestern ich habe nach Berlin gefahren.",
  "Ich möchte ein Kaffee, bitte.",
  "Explain the dative prepositions",
  "Ich bin kalt und ich gehe zu Hause.",
];
const convKey = () => `lt_conv_${me.id}`;

async function loadConversations() {
  const box = $("#convList");
  try {
    const list = await api(`/v1/conversations?tutor_id=${TUTOR_ID}&limit=15`);
    box.innerHTML = list.length ? list.map((c) => `
      <button class="conv-item ${c.id === conversationId ? "active" : ""}" data-conv="${c.id}">
        <div>${esc(c.title || "Tutor chat")}</div>
        <div class="m">${new Date(c.last_message_at * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })} · ${c.message_count} msgs${c.mistakes ? ` · 🧬 ${c.mistakes}` : ""}</div>
      </button>`).join("") : "No past conversations yet.";
    $$("[data-conv]").forEach((b) => b.onclick = () => openConversation(b.dataset.conv));
  } catch { box.textContent = "-"; }
}

async function openConversation(id) {
  let msgs;
  try { msgs = await api(`/v1/conversations/${id}/messages`); } catch { localStorage.removeItem(convKey()); return; }
  conversationId = id; localStorage.setItem(convKey(), id);
  $("#askTeacher").disabled = false;
  $("#messages").innerHTML = "";
  let lastUser = null;
  for (const m of msgs) {
    if (m.role === "user") { lastUser = addBubble("user", esc(m.content)); continue; }
    if (lastUser) {
      const errs = (m.detected_errors || []);
      if (errs.length) { const node = addBubble("ai", ""); renderMistakesBefore(node, errs); node.remove(); }
      lastUser = null;
    }
    const b = addBubble(`ai ${m.provider === "teacher" ? "teacher" : ""}`, renderCites(m.content));
    if (m.citations?.length) {
      const foot = document.createElement("div"); foot.className = "msg-foot";
      foot.innerHTML = m.citations.map((c) => `<span class="chip">📖 ${c.ref}: ${esc(c.section.split(" > ").slice(-1)[0])}</span>`).join("");
      b.appendChild(foot);
    }
  }
  loadConversations();
}

function resetChat(keepStored = false) {
  if (!keepStored) localStorage.removeItem(convKey());
  conversationId = null;
  $("#askTeacher").disabled = true;
  $("#messages").innerHTML = `<div class="empty-chat"><h3>Practise German with your course tutor</h3>
    <p>Ask about any lesson, or write sentences in German. Every mistake is remembered and turned into personal practice.</p>
    <div class="suggestions" id="suggestions"></div></div>`;
  const s = $("#suggestions");
  SUGGESTIONS.forEach((q) => {
    const b = document.createElement("button"); b.textContent = q;
    b.onclick = () => sendMessage(q); s.appendChild(b);
  });
  $("#sourcesPanel").innerHTML = "Sources the tutor reads for each answer appear here.";
  loadMemoryMini();
  loadConversations();
}
$("#newChat").onclick = () => resetChat();
async function restoreChat() {
  resetChat(true);
  const saved = localStorage.getItem(convKey());
  if (saved) await openConversation(saved);
}

async function loadTutorHeader() {
  try {
    const t = await api(`/v1/tutors/${TUTOR_ID}`);
    $("#tutorName").textContent = t.name;
    $("#tutorMeta").textContent = `Level ${t.level} · ${t.sources} course source(s) · ${t.chunks} knowledge chunks`;
  } catch (e) { $("#tutorName").textContent = "Tutor unavailable"; }
}

function addBubble(cls, html) {
  const box = $("#messages");
  box.querySelector(".empty-chat")?.remove();
  const d = document.createElement("div");
  d.className = `msg ${cls}`; d.innerHTML = html; box.appendChild(d);
  box.scrollTop = box.scrollHeight;
  return d;
}
function renderCites(text) {
  return esc(text).replace(/\[(S\d+)\]/g, '<span class="cite">$1</span>');
}
function renderMistakes(errors, correct) {
  const box = $("#messages");
  if (errors.length) {
    const wrap = document.createElement("div"); wrap.className = "mistakes";
    wrap.innerHTML = errors.map((e) => `<div class="mistake">
      <div class="fix"><s>${esc(e.span)}</s> → <b>${esc(e.fix)}</b></div>
      <div>${esc(e.explanation)}</div>
      <div class="saved">🧬 Saved to Learner Memory · ${esc(e.label)}</div></div>`).join("");
    box.appendChild(wrap);
  } else if (correct.length) {
    const d = document.createElement("div"); d.className = "correct-note";
    d.textContent = "✓ Correct use noted in your Learner Memory"; box.appendChild(d);
  }
  box.scrollTop = box.scrollHeight;
}
function renderSources(sources, citations = []) {
  const used = new Set(citations.map((c) => c.ref));
  $("#sourcesPanel").innerHTML = sources.length ? sources.slice(0, 4).map((s) => `
    <div class="src ${used.has(s.ref) ? "used" : ""}">
      <div class="t">${s.ref} · ${esc(s.section.split(" > ").slice(-1)[0])} ${used.has(s.ref) ? "· cited" : ""}</div>
      <div class="p">${esc(s.preview)}…</div>
      <div class="p">relevance ${s.score} · vector ${s.cosine} · keyword ${s.bm25}</div>
    </div>`).join("") : "No matching course material for this message.";
}

async function sendMessage(text) {
  text = text.trim(); if (!text) return;
  $("#msgInput").value = ""; $("#sendBtn").disabled = true;
  addBubble("user", esc(text));
  const ai = addBubble("ai typing", "");
  let full = "";
  try {
    const res = await fetch(`/v1/tutors/${TUTOR_ID}/chat`, {
      method: "POST", headers: headers(),
      body: JSON.stringify({ message: text, conversation_id: conversationId, preview: me.role !== "student" }),
    });
    if (!res.ok) { const d = await res.json().catch(() => ({})); throw new Error(d.detail || res.status); }
    const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
    let meta = null;
    while (true) {
      const { value, done } = await reader.read(); if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const block = buf.slice(0, i); buf = buf.slice(i + 2);
        const ev = (block.match(/^event: (.*)$/m) || [])[1];
        const data = JSON.parse((block.match(/^data: (.*)$/m) || [])[1] || "{}");
        if (ev === "meta") {
          meta = data; conversationId = data.conversation_id; $("#askTeacher").disabled = false;
          localStorage.setItem(convKey(), conversationId);
          renderSources(data.sources);
          renderMistakesBefore(ai, data.detected_errors);
        } else if (ev === "token") {
          full += data.text; ai.innerHTML = renderCites(full);
          $("#messages").scrollTop = $("#messages").scrollHeight;
        } else if (ev === "done") {
          ai.classList.remove("typing");
          if (data.answer) ai.innerHTML = renderCites(data.answer);
          const foot = document.createElement("div"); foot.className = "msg-foot";
          foot.innerHTML = `${data.citations.map((c) => `<span class="chip">📖 ${c.ref}: ${esc(c.section.split(" > ").slice(-1)[0])}</span>`).join("")}
            <span class="ai-label">AI-generated · may make mistakes</span>
            <span>${data.grounded ? "grounded in course notes" : "not from course notes"} · ${esc(data.provider)} · ${data.latency_ms} ms</span>
            ${data.handover_offered ? `<button class="handover" title="Send this question to your teacher">🙋 Ask my teacher</button>` : ""}
            <button title="Helpful" data-v="1">👍</button><button title="Not helpful" data-v="-1">👎</button>`;
          foot.querySelector(".handover")?.addEventListener("click", () => $("#askTeacher").click());
          foot.querySelectorAll("button[data-v]").forEach((b) => b.onclick = async () => {
            await api(`/v1/messages/${data.message_id}/feedback`, { method: "POST", body: JSON.stringify({ value: +b.dataset.v }) }).catch(() => {});
            toast("Thanks! Feedback helps us improve the tutor.");
          });
          ai.appendChild(foot);
          renderSources(meta?.sources || [], data.citations);
          if (!data.memory.errors.length && data.memory.correct.length) renderMistakes([], data.memory.correct);
          loadConversations();
        } else if (ev === "error") { throw new Error(data.message); }
      }
    }
  } catch (e) {
    ai.classList.remove("typing"); ai.textContent = `⚠️ ${e.message}`;
  } finally { $("#sendBtn").disabled = false; $("#msgInput").focus(); }
}
function renderMistakesBefore(aiNode, errors) {
  if (!errors.length) return;
  const wrap = document.createElement("div"); wrap.className = "mistakes";
  wrap.innerHTML = errors.map((e) => `<div class="mistake">
      <div class="fix"><s>${esc(e.span)}</s> → <b>${esc(e.fix)}</b></div>
      <div>${esc(e.explanation)}</div>
      <div class="saved">🧬 Saved to Learner Memory · ${esc(e.label)}</div></div>`).join("");
  aiNode.before(wrap);
}
$("#composer").addEventListener("submit", (e) => { e.preventDefault(); sendMessage($("#msgInput").value); });
$("#askTeacher").onclick = async () => {
  if (!conversationId) return;
  try {
    await api(`/v1/tutors/${TUTOR_ID}/ask-teacher`, { method: "POST", body: JSON.stringify({ conversation_id: conversationId }) });
    toast("🙋 Sent to your teacher. You'll see the answer in this chat.");
  } catch (e) { toast(e.message); }
};

async function loadMemoryMini() {
  if (me.role !== "student") { $("#memoryMini").innerHTML = "Teacher preview chats are not saved to any student's memory."; return; }
  try {
    const p = await api(`/v1/memory/${me.id}/profile`);
    const skills = p.skills.filter((s) => s.status !== "strong").slice(0, 3);
    $("#memoryMini").innerHTML = skills.length ? skills.map((s) => `
      <div class="mini-skill"><span>${esc(s.label)}</span><span>${pct(s.mastery)}%</span></div>
      <div class="bar"><div style="width:${pct(s.mastery)}%;background:${barColor(s.mastery)}"></div></div>`).join("")
      + `<p class="small">The tutor watches for these in every reply.</p>`
      : `<p>No weak patterns yet. Write some German sentences and the tutor will start learning how you learn.</p>`;
  } catch { $("#memoryMini").textContent = "-"; }
}

// ---------------------------------------------------------------- SPEAKING ROOM (voice orb)
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let session = null, voice = null;

function speak(text, lang = "de-DE") {   // used by the report's "Hear it" and phrase tips
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window)) return resolve();
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text); u.lang = lang;
    const v = speechSynthesis.getVoices().find((x) => x.lang === lang && /Natural|Online|Google/i.test(x.name)) || speechSynthesis.getVoices().find((x) => x.lang === lang);
    if (v) u.voice = v;
    u.rate = parseFloat($("#rate").value || "0.9"); u.onend = resolve; u.onerror = resolve;
    speechSynthesis.speak(u);
  });
}

let scenarioList = [], levelFilter = "all";
async function loadScenarios() {
  if (session) return;
  $("#speechSupport").textContent = SR ? "Hands-free voice works in this browser. Allow microphone access when asked."
    : "This browser has no built-in speech recognition. Use Chrome or Edge for voice, or type your answers.";
  scenarioList = (await api("/v1/speaking/scenarios")).filter((s) => s.mode !== "teacher"); // teacher = hero above
  renderScenarios();
  loadConsent().catch(() => {});
}

// ---------------------------------------------------------------- VOICE CONSENT (AI-FR-10)
// Asked before the first session; withdrawable any time from the Speaking Room. The server refuses voice
// sessions without it (403 consent_required), so this screen is a convenience, not the enforcement.
let voiceConsent = null;   // {active, version, guardian_required}
async function loadConsent() {
  voiceConsent = (await api("/v1/consents")).required.voice_processing;
  const line = $("#consentLine");
  line.innerHTML = voiceConsent.active
    ? `${icon("check")} Voice processing: you agreed. <a href="#" id="revokeConsent">Withdraw consent</a>`
    : "Voice processing: we'll ask for your consent before your first session.";
  $("#revokeConsent")?.addEventListener("click", async (e) => {
    e.preventDefault();
    await api("/v1/consents/voice_processing", { method: "DELETE" });
    toast("Consent withdrawn. Voice sessions stay off until you agree again.");
    loadConsent();
  });
  return voiceConsent;
}
function askConsent() {
  const guardian = voiceConsent?.guardian_required;
  return new Promise((resolve) => {
    const m = document.createElement("div"); m.className = "consent-modal"; m.setAttribute("role", "dialog"); m.setAttribute("aria-modal", "true");
    m.innerHTML = `<div class="card consent-card">
      <h2>Before you start speaking</h2>
      <ul>
        <li><b>You talk to an AI practice partner</b>, not a person.</li>
        <li><b>Speech recognition runs in your browser.</b> In Chrome and Edge your voice is usually sent to the
          browser maker's servers (Google or Microsoft) to turn it into text. Our service never receives your audio, only the text.</li>
        <li><b>We store the transcript</b> of each session (what you said and what the AI said) to give you feedback.
          Your teachers can see it.</li>
        <li><b>Feedback is indicative practice</b>, not an official score (no Goethe, telc, IELTS or CEFR result).</li>
        <li>You can withdraw this consent any time in the Speaking Room.</li>
      </ul>
      ${guardian ? `<label class="check-row"><input type="checkbox" id="consentGuardian" />
        I am this learner's parent or guardian and I agree on their behalf.</label>` : ""}
      <div class="consent-actions">
        <button class="ghost" id="consentNo">Not now</button>
        <button class="primary" id="consentYes"${guardian ? " disabled" : ""}>I agree</button>
      </div>
      <p class="muted small">Consent text version ${esc(voiceConsent?.version || "")}</p></div>`;
    document.body.appendChild(m);
    const done = (ok) => { m.remove(); resolve(ok); };
    if (guardian) $("#consentGuardian").onchange = (e) => { $("#consentYes").disabled = !e.target.checked; };
    $("#consentNo").onclick = () => done(false);
    $("#consentYes").onclick = async () => {
      try {
        await api("/v1/consents", { method: "POST", body: JSON.stringify({
          type: "voice_processing", version: voiceConsent.version, granted_by: guardian ? "guardian" : "self" }) });
        await loadConsent(); done(true);
      } catch (e) { toast(e.message); done(false); }
    };
  });
}
async function ensureConsent() {
  if (!voiceConsent) await loadConsent().catch(() => {});
  return voiceConsent?.active || askConsent();
}
function renderScenarios() {
  const list = scenarioList.filter((s) => levelFilter === "all" || s.level === levelFilter || s.level.includes(levelFilter) && s.level.includes("-"));
  const lvlClass = (l) => (/^(A1|A2|B1)$/.test(l) ? `lvl-${l}` : "lvl-mix");
  $("#scenarioGrid").innerHTML = list.map((s) => `
    <div class="scenario ${lvlClass(s.level)}" data-id="${s.id}" tabindex="0" role="button" aria-label="Start ${esc(s.title)}">
      <div class="sc-top"><div class="sc-icon">${icon(s.icon)}</div><span class="lvl-badge">${esc(s.level)} · ${s.minutes || 5} min</span></div>
      <h3>${esc(s.title)}</h3>
      <p class="setting">${esc(s.setting)}</p>
      <div class="sc-meta">
        <span>${icon("user")}${esc(s.persona.split(",")[0])}</span>
        <span>${icon("target")}${s.goals.length ? `${s.goals.length} goals` : "Open chat"}</span>
        <span class="sc-go">Start ${icon("arrow")}</span>
      </div>
    </div>`).join("");
  $$(".scenario").forEach((c) => {
    c.onclick = () => startSession(c.dataset.id);
    c.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); startSession(c.dataset.id); } };
  });
}
$$("#levelFilter button").forEach((b) => b.onclick = () => {
  levelFilter = b.dataset.level;
  $$("#levelFilter button").forEach((x) => x.classList.toggle("on", x === b));
  renderScenarios();
});

function setStageStatus(st, label) {
  $("#stageStatus").textContent = label || "";
  $("#stageStatus").dataset.state = st;
  $("#orbToggle").textContent = st === "paused" ? "▶" : "⏸";
}
function renderGoals(state) {
  if (session.scenario.mode === "teacher") {
    $("#goalChips").innerHTML = session.practice
      ? `<span class="goal-chip practice-chip">${icon("mic")} Now say: <b>${esc(session.practice)}</b> · listening in German</span>`
      : `<span class="goal-chip">${icon("speech")} Ask in English how to say anything · listening in English</span>`;
    return;
  }
  $("#goalChips").innerHTML = session.scenario.goals.length
    ? session.scenario.goals.map((g) => `<span class="goal-chip ${state[g.id] ? "done" : ""}" title="${esc(g.say ? "You could say: " + g.say : "")}"><span class="dot"></span>${esc(g.text)}</span>`).join("")
    : `<span class="goal-chip">${icon("chat")} Free conversation: talk about anything</span>`;
}
function addTurn(who, text, extra = "") {
  const d = document.createElement("div");
  d.className = `turn ${who}`;
  const aiName = session?.scenario.mode === "teacher" ? "Teacher" : "AI partner";
  d.innerHTML = `<span class="spk">${who === "ai" ? aiName : "You"}${extra}</span>${who === "ai" ? renderSpoken(text) : esc(text)}`;
  $("#turns").appendChild(d); $("#turns").scrollTop = $("#turns").scrollHeight;
  return d;
}
let currentAiTurn = null;

async function startSession(id) {
  if (!(await ensureConsent())) return toast("Voice practice needs your consent first.");
  try {
    // tutor_id: teacher mode teaches from this tutor's course books (ignored by roleplay scenarios)
    session = await api("/v1/speaking/sessions", { method: "POST", body: JSON.stringify({ scenario_id: id, tutor_id: TUTOR_ID }) });
  } catch (e) {
    if (e.detail?.code === "consent_required") { voiceConsent = { ...e.detail, active: false }; if (await askConsent()) return startSession(id); }
    return toast(e.message, 5000);
  }
  $("#supportPanel")?.classList.add("hidden"); $("#usageBanner")?.remove();
  const isTeacher = session.scenario.mode === "teacher";
  session.practice = null;
  $("#speakInput").placeholder = isTeacher ? "Type a question in English, or the German phrase…" : "Type your answer in German…";
  $("#scenarioPicker").classList.add("hidden"); $("#reportView").classList.add("hidden"); $("#sessionView").classList.remove("hidden");
  $("#sessTitle").textContent = session.scenario.title;
  $("#sessPersona").textContent = session.scenario.persona;
  $("#turns").innerHTML = ""; $("#caption").innerHTML = "&nbsp;"; $("#latency").textContent = "– ms"; $("#latency").className = "lat-chip";
  $("#rate").value = /A1|A2/.test(session.scenario.level) ? "0.9" : "1";
  $("#tipList").innerHTML = session.scenario.tips.map((t) => `<li title="Click to hear it">${icon(isTeacher ? "speech" : "speaker")}${esc(t)}</li>`).join("");
  // roleplay tips are German phrases to hear; teacher tips are questions, so clicking one asks it
  $$("#tipList li").forEach((li, i) => li.onclick = () => isTeacher ? voice?.typed(session.scenario.tips[i])
    : speak(session.scenario.tips[i], session.scenario.speech_lang));
  if (isTeacher) $$("#tipList li").forEach((li) => li.title = "Click to ask the teacher");
  renderGoals(session.goals);
  currentAiTurn = null;

  voice = new VoiceConversation({
    session, headers, canvas: $("#orb"),
    callbacks: {
      onState: (st, label) => setStageStatus(st, label),
      onInterim: (t) => { $("#caption").innerHTML = `<span class="you">You:</span> ${esc(t)}`; },
      onUserText: (t, conf) => { addTurn("learner", t, conf != null ? ` · clarity ${Math.round(conf * 100)}%` : ""); currentAiTurn = null; },
      onFeedback: (d) => {
        if (d.usage_warning) showUsageBanner(d.usage_warning.message);
        if (d.goals) { session.goals = d.goals; renderGoals(d.goals); }
        // the understanding layer picked a different recognition alternative: show what it went with
        const lastYou = [...$$("#turns .turn.learner")].pop();
        if (d.heard && lastYou && !lastYou.textContent.endsWith(d.heard)) {
          const n = document.createElement("div"); n.className = "turn-note";
          n.textContent = `understood as “${d.heard}”`; $("#turns").appendChild(n);
        }
        if (d.understood?.english) {
          const n = document.createElement("div"); n.className = "turn-fix help";
          n.innerHTML = "That was English. Try the sentence your partner suggests, in German.";
          $("#turns").appendChild(n);
        }
        (d.goals_completed_now || []).forEach((gid) => toast(`🎯 Goal reached: ${session.scenario.goals.find((g) => g.id === gid).text}`));
        if (d.feedback?.errors.length) {
          const e = d.feedback.errors[0];
          const f = document.createElement("div"); f.className = "turn-fix";
          f.innerHTML = `💡 <s>${esc(e.span)}</s> → <b>${esc(e.fix)}</b><br>${esc(e.explanation)}<div class="saved">🧬 saved to Learner Memory</div>`;
          $("#turns").appendChild(f);
          const pop = $("#fixPop"); pop.innerHTML = `💡 <b>${esc(e.fix)}</b>`; pop.classList.remove("hidden");
          clearTimeout(pop._h); pop._h = setTimeout(() => pop.classList.add("hidden"), 4500);
        }
        if (d.scene_complete) toast("🎉 All goals done! Say goodbye, then 'End & get report'.", 5000);
        const p = d.pronunciation;
        if (p && !p.off_topic) {   // teacher mode: result of the repeat-after-me attempt
          const f = document.createElement("div"); f.className = `turn-fix pron ${p.passed ? "ok" : ""}`;
          const cls = (w) => (w.status || (w.ok ? "ok" : "missed")) === "ok" ? "w-ok" : w.status === "close" ? "w-close" : "w-bad";
          const fix = (p.corrections || [])[0];
          const fixLine = fix ? `<br>🔧 <b>${esc(fix.word)}</b>${fix.heard ? ` (you said “${esc(fix.heard)}”)` : ""}: ${esc(fix.tip)}` : "";
          f.innerHTML = (p.passed
            ? `✅ <b>${esc(p.target)}</b>: well said!`
            : `🗣️ Target: <b>${esc(p.target)}</b> · I heard: “${esc(p.heard)}”<br>${p.words.map((w) => `<span class="${cls(w)}">${esc(w.word)}</span>`).join(" ")}
               <span class="muted"> · try ${p.attempt} of ${p.max_attempts}</span>`) + fixLine;
          $("#turns").appendChild(f);
        }
        if (d.sources?.length) {
          const s = document.createElement("div"); s.className = "turn-src small muted";
          s.textContent = "📖 From your books: " + [...new Set(d.sources.map((x) => x.title + (x.page ? `, p. ${x.page}` : "")))].join(" · ");
          $("#turns").appendChild(s);
        }
      },
      onPractice: (phrase) => { if (session) { session.practice = phrase; renderGoals(session.goals || {}); } },
      onAiSentence: (t) => {
        if (!currentAiTurn) currentAiTurn = addTurn("ai", t);
        else currentAiTurn.innerHTML += " " + renderSpoken(t);
        $("#turns").scrollTop = $("#turns").scrollHeight;
      },
      onCaption: (t) => { $("#caption").innerHTML = `<span class="ai">${esc(session?.scenario.persona.split(",")[0] || "AI")}:</span> ${renderSpoken(t)}`; },
      onAiDone: () => {},
      onLatency: (ms) => { $("#latency").textContent = `${ms} ms to reply`; $("#latency").className = `lat-chip ${ms < 1200 ? "good" : ms < 2500 ? "ok" : "slow"}`; },
      onInterrupted: () => { currentAiTurn?.classList.add("cut"); currentAiTurn = null; },
      onNudge: () => { currentAiTurn = null; },
      onError: (m) => toast(m, 4500),
      onSafety: (d) => showSupportPanel(d.message),
      onEnded: (d) => {   // the chosen session length has passed: the server ended it with the report
        if (!session) return;
        const sc = session.scenario; voice = null; session = null;
        $("#sessionView").classList.add("hidden"); $("#reportView").classList.remove("hidden");
        renderReport(d.report, { lang: sc.speech_lang, target: sc.target_lang || sc.speech_lang, teach: sc.mode === "teacher" });
      },
      onLimit: (d) => {   // hard usage limit: the server already ended the session; show its report
        toast(d.message || "Usage limit reached.", 6000);
        const sc = session.scenario; voice = null; session = null;
        if (d.report) {
          $("#sessionView").classList.add("hidden"); $("#reportView").classList.remove("hidden");
          renderReport(d.report, { lang: sc.speech_lang, target: sc.target_lang || sc.speech_lang, teach: sc.mode === "teacher" });
        }
      },
    },
  });
  // teacher lesson: Anna must finish the phrase (her own voice from the speakers used to cut her off); tap the orb to stop her
  $("#bargeIn").checked = !isTeacher;
  voice.bargeEnabled = $("#bargeIn").checked;
  await voice.start(session.ai_text);
}

// Soft usage limit: a small banner on the voice stage (the session keeps going).
function showUsageBanner(message) {
  let b = $("#usageBanner");
  if (!b) {
    b = document.createElement("div"); b.id = "usageBanner"; b.className = "usage-banner"; b.setAttribute("role", "status");
    $(".voice-stage").prepend(b);
  }
  b.textContent = message;
}

// Safety red line: the session is paused on the server, the microphone is already released (voice.js).
// Support guidance only, no tutoring and no automatic restart.
function showSupportPanel(message) {
  voice = null; session = null;
  let p = $("#supportPanel");
  if (!p) {
    p = document.createElement("div"); p.id = "supportPanel"; p.className = "card support-panel"; p.setAttribute("role", "alertdialog");
    $("#view-speaking").appendChild(p);
  }
  p.innerHTML = `<h2>Let's pause here</h2><p>${esc(message || "")}</p>
    <p class="muted small">The practice session has stopped. A teacher at your institute has been told so someone can check in with you.</p>
    <button class="primary" id="supportBack">Back to the Speaking Room</button>`;
  $("#sessionView").classList.add("hidden"); $("#reportView").classList.add("hidden"); p.classList.remove("hidden");
  $("#supportBack").onclick = () => { p.classList.add("hidden"); $("#scenarioPicker").classList.remove("hidden"); };
}

$("#startTeacher").onclick = () => startSession("teacher");
$("#orb").onclick = () => voice?.togglePause();
$("#orbToggle").onclick = () => voice?.togglePause();
$("#muteBtn").onclick = () => {
  if (!voice) return; voice.setMuted(!voice.muted);
  $("#muteBtn").innerHTML = icon(voice.muted ? "micoff" : "mic"); $("#muteBtn").classList.toggle("off", voice.muted);
};
$("#typeToggle").onclick = () => { $("#speakTypeForm").classList.toggle("hidden"); $("#speakInput").focus(); };
$("#bargeIn").onchange = (e) => { if (voice) voice.bargeEnabled = e.target.checked; };
$("#speakTypeForm").addEventListener("submit", (e) => {
  e.preventDefault(); const t = $("#speakInput").value.trim(); if (!t || !voice) return;
  $("#speakInput").value = ""; voice.typed(t);
});

$("#endSession").onclick = async () => {
  if (!session) return;
  voice?.stop(); voice = null;
  const rep = await api(`/v1/speaking/sessions/${session.session_id}/end`, { method: "POST" });
  const lang = session.scenario.speech_lang;
  const target = session.scenario.target_lang || lang;
  const teach = session.scenario.mode === "teacher";
  session = null;
  $("#sessionView").classList.add("hidden"); $("#reportView").classList.remove("hidden");
  renderReport(rep, { lang, target, teach });
};

// The report shows only numbers measured in this session (see app/speaking/report.py for how each is computed).
function renderReport(rep, { lang, target, teach }) {
  const m = rep.metrics || {}, sc = rep.score || {}, comp = sc.components || {};
  const overall = sc.overall ?? null;
  const C = 2 * Math.PI * 54;
  const dur = rep.duration_s >= 60 ? `${Math.floor(rep.duration_s / 60)} min ${rep.duration_s % 60} s` : `${rep.duration_s} s`;
  const delta = sc.delta == null ? "" : `<span class="delta ${sc.delta > 0 ? "up" : sc.delta < 0 ? "down" : "same"}">${sc.delta > 0 ? "▲" : sc.delta < 0 ? "▼" : "="} ${Math.abs(sc.delta)} vs last time (${sc.previous})</span>`;
  const compLabel = { accuracy: teach ? "Pronunciation" : "Accuracy", goals: teach ? "Phrases" : "Goals", fluency: "Fluency", german: teach ? "Word accuracy" : "German use" };
  const tile = (v, l, s = "", cls = "") => `<div class="tile ${cls}"><div class="v">${v}</div><div class="l">${l}</div>${s ? `<div class="s">${s}</div>` : ""}</div>`;
  const na = (v, unit = "") => (v == null ? "–" : `${v}${unit ? `<small>${unit}</small>` : ""}`);
  const maxType = Math.max(1, ...(m.by_type || []).map((t) => t.count));

  const tiles = teach ? [
    tile(rep.phrases_learned?.length ?? 0, "phrases said correctly", `${m.phrases_tried ?? 0} tried · ${m.attempts ?? 0} attempts`, "good"),
    tile(na(m.first_try_pct, "%"), "right on the first try"),
    tile((m.sounds_to_fix || []).length, "sounds to work on", (m.sounds_to_fix || []).map((s) => s.sound).slice(0, 3).join(", "), (m.sounds_to_fix || []).length ? "bad" : ""),
    tile(na(m.avg_response_s, "s"), "avg. time to start speaking"),
  ] : [
    tile(m.mistakes ?? 0, "grammar mistakes", `${m.mistakes_per_100_words ?? 0} per 100 words`, m.mistakes ? "bad" : "good"),
    tile(na(m.error_free_pct, "%"), "sentences without a mistake", `${m.error_free_turns ?? 0} of ${rep.learner_turns}`),
    tile(`${m.goals_done ?? 0}<small>/${m.goals_total ?? 0}</small>`, "scene goals reached"),
    tile(na(m.german_pct, "%"), "spoken in German", m.english_turns ? `${m.english_turns} turn(s) in English` : "no English"),
  ];
  const tiles2 = [
    tile(m.words ?? rep.words_spoken, "words spoken", `${m.unique_words ?? 0} different words`),
    tile(na(m.words_per_minute), "words per minute", m.words_per_minute ? "natural pace is 80–120" : "speak with the mic to measure"),
    tile(na(m.avg_response_s, "s"), "avg. response time", "from the AI's last word to yours"),
    tile(na(m.avg_words_per_turn), "words per answer", `longest: ${m.longest_turn_words ?? 0} words`),
  ];

  $("#reportBody").innerHTML = `
    <div class="rep-hero">
      <div class="ring">
        <svg viewBox="0 0 120 120"><defs><linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a5b4fc"/><stop offset="1" stop-color="#f0abfc"/></linearGradient></defs>
          <circle class="track" cx="60" cy="60" r="54" fill="none" stroke-width="10"/>
          <circle class="val" id="ringVal" cx="60" cy="60" r="54" fill="none" stroke-width="10" stroke-linecap="round" stroke-dasharray="${C}" stroke-dashoffset="${C}"/></svg>
        <div class="num"><div><b>${overall ?? "–"}</b><span>score</span></div></div>
      </div>
      <div class="rep-title">
        <div class="eyebrow">Speaking report · ${esc(rep.level)}</div>
        <h2>${esc(rep.scenario)}</h2>
        <p>${rep.learner_turns} turns · ${dur}${m.speaking_time_s ? ` · you spoke for ${m.speaking_time_s} s` : ""}</p>
        ${delta}
      </div>
      <div class="comp">${Object.keys(compLabel).map((k) => `
        <div class="comp-row"><span>${compLabel[k]} <span class="w">${Math.round((sc.weights?.[k] || 0) * 100)}%</span></span>
          <div class="bar"><div style="width:0%" data-w="${comp[k] ?? 0}"></div></div><b>${comp[k] ?? "–"}</b></div>`).join("")}
      </div>
    </div>
    <div class="tiles">${tiles.join("")}</div>
    <div class="tiles">${tiles2.join("")}</div>
    <div class="rep-grid">
      <div class="side">
        ${teach ? `
        <div class="card"><h3>${icon("check")} Phrases you said correctly <span class="count">${rep.phrases_learned?.length ?? 0}</span></h3>
          ${rep.phrases_learned?.length ? `<ul class="phrase-list">${rep.phrases_learned.map((p) => `<li>${esc(p)}<button class="icon-btn" data-hear-phrase="${esc(p)}" title="Hear it">${icon("speaker")}</button></li>`).join("")}</ul>` : "<p class='muted'>None yet. Ask the teacher for a phrase and repeat it.</p>"}
          ${rep.phrases_to_review?.length ? `<h3 style="margin-top:16px">Practise these again</h3><ul class="phrase-list review">${rep.phrases_to_review.map((p) => `<li>${esc(p)}<button class="icon-btn" data-hear-phrase="${esc(p)}" title="Hear it">${icon("speaker")}</button></li>`).join("")}</ul>` : ""}
        </div>
        <div class="card"><h3>${icon("mic")} Sounds to work on <span class="count">${(m.sounds_to_fix || []).length}</span></h3>
          ${(m.sounds_to_fix || []).length ? m.sounds_to_fix.map((s) => `<div class="mt-row"><div class="mt-top"><span>${esc(s.sound)}</span><span class="n">${s.count}×</span></div><div class="mt-rule">${esc(s.tip)}</div></div>`).join("") : "<p class='muted'>No sound needed correcting. Sehr gut!</p>"}
        </div>` : `
        <div class="card"><h3>${icon("alert")} Mistakes by type <span class="count">${m.mistakes ?? 0} total</span></h3>
          ${(m.by_type || []).length ? m.by_type.map((t) => `
            <div class="mt-row">
              <div class="mt-top"><span>${esc(t.label)}</span><span class="n">${t.count}×</span></div>
              <div class="bar"><div style="width:${(100 * t.count) / maxType}%"></div></div>
              <div class="mt-rule">${esc(t.rule)}</div>
              <div class="ex-pair"><s>${esc(t.example.you_said)}</s><b>${esc(t.example.better)}</b></div>
            </div>`).join("") : "<p class='muted'>No grammar mistakes detected in this conversation. Sehr gut!</p>"}
        </div>`}
        <div class="card"><h3>${icon("list")} Turn by turn <span class="count">${(rep.turn_review || []).length} turns</span></h3>
          <div class="tr-list">${(rep.turn_review || []).map((t) => `
            <div class="tr ${t.mistakes.length || (t.pron && !t.pron.passed) ? "has-err" : ""}">
              <div class="tr-text">${esc(t.text)}</div>
              <div class="tr-tags">
                ${t.mistakes.length ? `<span class="tag err">${t.mistakes.length} mistake${t.mistakes.length > 1 ? "s" : ""}</span>` : (t.pron ? "" : `<span class="tag ok">no mistakes</span>`)}
                ${t.pron ? `<span class="tag ${t.pron.passed ? "ok" : "err"}">${t.pron.passed ? "said right" : "try again"} · ${esc(t.pron.target)}</span>` : ""}
                ${t.goals.map((g) => `<span class="tag goal">goal: ${esc(g)}</span>`).join("")}
                ${t.english ? `<span class="tag en">English</span>` : ""}${t.help ? `<span class="tag en">asked for help</span>` : ""}
                ${t.speech_s ? `<span class="tag">${t.speech_s} s</span>` : ""}<span class="tag">${t.words} words</span>
              </div>
              ${t.mistakes.map((x) => `<div class="ex-pair"><s>${esc(x.you_said)}</s><b>${esc(x.better)}</b><span class="tr-why">${esc(x.label)}: ${esc(x.why)}</span></div>`).join("")}
              ${t.pron?.fixes?.length ? t.pron.fixes.map((f) => `<div class="ex-pair"><span><b>${esc(f.word)}</b>${f.heard ? ` · you said “${esc(f.heard)}”` : ""}</span><span class="tr-why">${esc(f.tip)}</span></div>`).join("") : ""}
            </div>`).join("") || "<p class='muted'>No turns recorded.</p>"}</div>
        </div>
      </div>
      <div class="side">
        <div class="card"><h3>${icon("target")} Fix next</h3>
          ${(rep.fix_next || []).length ? rep.fix_next.map((f, i) => `
            <div class="fix-item"><span class="k">${i + 1}</span><div>
              <div class="t">${esc(f.what)}${f.count ? ` <span class="muted small">· ${f.count}×</span>` : ""}</div>
              <div class="h">${esc(f.how)}</div>
              ${f.example ? `<div class="e">${esc(f.example)}</div>` : ""}</div></div>`).join("") : "<p class='muted'>Nothing to fix from this session. Try a harder scene!</p>"}
        </div>
        <div class="card"><h3>${icon("check")} What went well</h3>
          <ul class="strengths">${rep.strengths.map((s) => `<li>${icon("check")}<span>${esc(s)}</span></li>`).join("")}</ul>
        </div>
        ${rep.corrections?.length ? `<div class="card"><h3>${icon("speaker")} Practise the corrections</h3>
          ${rep.corrections.map((c, i) => rep.corrections.findIndex((x) => x.better === c.better) !== i ? "" : `
            <div class="corr"><div class="ex-pair"><s>${esc(c.you_said)}</s><b>${esc(c.better)}</b></div>
              <div class="row2"><button class="ghost" data-hear="${i}">Hear it</button><button class="ghost" data-say="${i}">Say it</button></div>
              <div class="pron" id="pron-${i}"></div></div>`).join("")}</div>` : ""}
        ${rep.memory_headline ? `<div class="card"><h3>${icon("memory")} Learner Memory</h3><p class="muted small" style="margin:0">${esc(rep.memory_headline)}</p></div>` : ""}
      </div>
    </div>
    <p class="rep-note">${esc(sc.note || "")} Clarity from speech recognition: ${rep.clarity_score ?? "–"}${rep.clarity_score != null ? "%" : ""} (${esc(rep.clarity_note)})</p>`;
  requestAnimationFrame(() => {
    const v = $("#ringVal"); if (v && overall != null) v.style.strokeDashoffset = String(C * (1 - overall / 100));
    $$(".comp-row .bar > div").forEach((d) => { d.style.width = `${d.dataset.w}%`; });
  });
  $$("[data-hear-phrase]").forEach((b) => b.onclick = () => speak(b.dataset.hearPhrase, target));
  $$("[data-hear]").forEach((b) => b.onclick = () => speak(rep.corrections[+b.dataset.hear].better, lang));
  $$("[data-say]").forEach((b) => b.onclick = () => practiseSaying(rep.corrections[+b.dataset.say].better, `#pron-${b.dataset.say}`, lang));
  $("#reportView").scrollIntoView({ behavior: "smooth", block: "start" });
}
$("#backToScenarios").onclick = () => { $("#reportView").classList.add("hidden"); $("#scenarioPicker").classList.remove("hidden"); loadScenarios(); };

function practiseSaying(target, outSel, lang) {
  if (!SR) return toast("Pronunciation practice needs Chrome or Edge.");
  const r = new SR(); r.lang = lang; r.interimResults = false;
  $(outSel).textContent = "Listening...";
  r.onresult = async (e) => {
    const heard = e.results[0][0].transcript, conf = e.results[0][0].confidence || null;
    const res = await api("/v1/speaking/pronunciation-check", { method: "POST", body: JSON.stringify({ target, heard, confidence: conf }) });
    $(outSel).innerHTML = `Score <b>${res.score}</b> · ${res.words.map((w) => `<span class="${w.ok ? "w-ok" : "w-bad"}">${esc(w.word)}</span>`).join(" ")}<br>${esc(res.tip)} <span class="muted">(${esc(res.note)})</span>`;
  };
  r.onerror = () => { $(outSel).textContent = "Didn't catch that, try again."; };
  r.start();
}

// ---------------------------------------------------------------- LEARNER MEMORY
function memoryStudent() { return me.role === "student" ? me.id : $("#memStudent").value; }
$("#memStudent").onchange = () => { loadMemory(); startMemoryStream(); $("#liveFeed").innerHTML = "Waiting for activity…"; };

async function loadMemory() {
  const sid = memoryStudent();
  $("#drillArea").innerHTML = "";
  $("#startDrills").classList.toggle("hidden", me.role !== "student");
  const [p, tl, jr] = await Promise.all([api(`/v1/memory/${sid}/profile`), api(`/v1/memory/${sid}/timeline?limit=12`),
    api(`/v1/memory/${sid}/journey?limit=12`)]);
  const icon = { chat: "💬", speaking: "🎙️", test: "📝" };
  $("#journey").innerHTML = jr.length ? jr.map((j) => `<div class="j"><span class="ic">${icon[j.kind] || "•"}</span><div>
      <div class="t">${esc(j.title)}</div>
      <div class="muted">${esc(j.when)} · ${j.kind === "test" ? `score ${j.score}/${j.max_score}` : `${j.messages} ${j.kind === "chat" ? "messages" : "turns"}`}
      ${j.patterns.length ? ` · worked on ${j.patterns.map(esc).join(", ")}` : ""}</div></div></div>`).join("")
    : "<p class='muted'>No sessions yet.</p>";
  $("#memHeadline").innerHTML = p.headline
    ? `<div class="big">🧬</div><div><b>${esc(p.headline)}</b><div class="small" style="opacity:.8">${p.total_errors} mistakes analysed · ${p.skills_tracked} patterns tracked · ${p.due_count} due for review</div></div>`
    : `<div class="big">🌱</div><div><b>No patterns yet.</b><div class="small" style="opacity:.8">Chat or speak in German and the memory builds itself.</div></div>`;
  $("#dna").innerHTML = p.skills.length ? p.skills.map((s) => {
    const ex = s.recent_examples[0];
    const trend = { better: "↘ fewer mistakes this week", worse: "↗ more mistakes this week", steady: "→ steady" }[s.trend];
    return `<div class="skill" data-cat="${s.category}">
      <div class="skill-top"><span class="skill-name">${esc(s.label)}</span><span class="status ${s.status}">${s.status.replace("_", " ")}</span></div>
      <div class="skill-meta">mastery <b>${pct(s.mastery)}%</b> · ${s.error_count} mistakes · ${s.correct_count} correct
        ${s.seen_in.map((c) => `<span class="chip">${esc(c)}</span>`).join("")} ${s.error_count ? `· ${trend}` : ""} ${s.due_for_review ? '· <b style="color:var(--violet)">due for review</b>' : ""}</div>
      <div class="bar"><div style="width:${pct(s.mastery)}%;background:${barColor(s.mastery, s.status)}"></div></div>
      ${ex ? `<div class="ex">${exampleHtml(ex)}</div>` : `<div class="ex">${esc(s.rule)}</div>`}
    </div>`;
  }).join("") : "<p class='muted'>Nothing tracked yet.</p>";
  $("#timeline").innerHTML = tl.length ? tl.map((t) => `<div class="t-item"><span class="ch">${esc(t.channel)}</span> · ${esc(t.label)}<br>
    <span class="ex-inline">${exampleHtml(t)}</span>
    <span class="muted"> · ${new Date(t.created_at * 1000).toLocaleDateString()}</span></div>`).join("") : "<p class='muted small'>No mistakes recorded.</p>";
}

let drillQueue = [];
$("#startDrills").onclick = async () => {
  const r = await api(`/v1/memory/${me.id}/drills`, { method: "POST", body: JSON.stringify({ count: 5 }) });
  drillQueue = r.drills;
  if (!drillQueue.length) { $("#drillArea").innerHTML = "<p class='muted small'>Nothing to practise yet. Chat or speak first!</p>"; return; }
  nextDrill();
};
function nextDrill() {
  const d = drillQueue.shift();
  if (!d) { $("#drillArea").innerHTML = "<p><b>🎉 Practice done!</b> Your Error DNA has been updated.</p>"; loadMemory(); return; }
  $("#drillArea").innerHTML = `<div class="drill">
      <div class="k">${d.personal ? "⭐ From your own sentence" : "Practice"} · ${esc(d.label)}</div>
      <div class="q">${esc(d.prompt)}</div>
      <form class="composer slim" id="drillForm"><input id="drillInput" autocomplete="off" placeholder="Your answer" /><button class="primary">Check</button></form>
      <div class="small muted">Hint: ${esc(d.hint || "")}</div>
      <div class="res" id="drillRes"></div>
    </div>`;
  $("#drillInput").focus();
  $("#drillForm").onsubmit = async (e) => {
    e.preventDefault();
    const res = await api(`/v1/memory/${me.id}/drills/${d.id}/answer`, { method: "POST", body: JSON.stringify({ answer: $("#drillInput").value }) });
    const box = $("#drillRes");
    box.className = `res ${res.correct ? "ok" : "bad"}`;
    box.innerHTML = res.correct
      ? `✓ Richtig! Mastery now ${pct(res.mastery)}%.`
      : `✗ Expected: <b>${esc(res.expected)}</b><br><span class="muted">${esc(res.explanation || "")}</span>`;
    $("#drillForm button").disabled = true;
    setTimeout(nextDrill, res.correct ? 1300 : 3200);
  };
}

// ---------------------------------------------------------------- PRACTICE TESTS
let currentTest = null, testAnswers = {};

async function loadTests() {
  $("#testRunner").classList.add("hidden"); $("#testResult").classList.add("hidden"); $("#testCatalogue").classList.remove("hidden");
  if (me.role !== "student") { $("#testCatalogue").innerHTML = "<div class='card muted'>Switch to a student to take a practice test.</div>"; return; }
  const [c, hist] = await Promise.all([api("/v1/assessments"), api("/v1/assessments/history")]);
  $("#testCatalogue").innerHTML = `
    <div class="card test-hero"><div><h2 style="color:white">⭐ ${esc(c.adaptive.title)}</h2><p>${esc(c.adaptive.description)}</p></div>
      <button class="primary" id="startAdaptive">Start · ${c.adaptive.questions} questions</button></div>
    <h3>Level checks</h3>
    <div class="test-grid">${c.level.map((l) => `<div class="card test-card" data-level="${l.level}"><h3>${esc(l.title)}</h3><div class="n">${l.questions} mixed questions</div></div>`).join("")}</div>
    <h3>Lesson tests</h3>
    <div class="test-grid">${c.lessons.map((l) => `<div class="card test-card" data-lesson="${l.lesson}"><h3>${esc(l.title)}</h3><div class="n">${l.questions} questions</div></div>`).join("")}</div>
    ${hist.length ? `<div class="card"><h3>Your recent results</h3><table><tr><th>Test</th><th>Score</th><th>When</th></tr>${hist.map((h) =>
      `<tr><td>${esc(h.title)}</td><td>${h.score}/${h.max_score}</td><td>${new Date(h.submitted_at * 1000).toLocaleDateString()}</td></tr>`).join("")}</table></div>` : ""}`;
  $("#startAdaptive").onclick = () => startTest({ kind: "adaptive" });
  $$("[data-level]").forEach((el) => el.onclick = () => startTest({ kind: "level", level: el.dataset.level }));
  $$("[data-lesson]").forEach((el) => el.onclick = () => startTest({ kind: "lesson", lesson: el.dataset.lesson }));
}

async function startTest(body) {
  currentTest = await api("/v1/assessments/start", { method: "POST", body: JSON.stringify(body) });
  testAnswers = {};
  $("#testCatalogue").classList.add("hidden"); $("#testRunner").classList.remove("hidden");
  const kindLabel = { mcq: "Choose one", gap: "Fill the gap", transform: "Write the sentence" };
  $("#testRunner").innerHTML = `<div class="card-head"><h2>${esc(currentTest.title)}</h2><button class="ghost" id="cancelTest">Cancel</button></div>` +
    currentTest.questions.map((q, i) => `<div class="card q-card" id="qc-${q.id}">
      <div class="qh"><span>Question ${i + 1} of ${currentTest.questions.length} · ${kindLabel[q.kind]}</span><span>${esc(q.label)}</span></div>
      <div class="qp">${esc(q.prompt)}</div>
      ${q.kind === "mcq" ? `<div class="opts">${q.options.map((o) => `<button class="opt" data-q="${q.id}" data-o="${esc(o)}">${esc(o)}</button>`).join("")}</div>`
        : `<input data-qi="${q.id}" autocomplete="off" placeholder="Your answer" />`}
      <div class="res-line" id="qr-${q.id}"></div></div>`).join("") +
    `<button class="primary" id="submitTest">Submit and see results</button>`;
  $$(".opt").forEach((b) => b.onclick = () => {
    $$(`.opt[data-q="${b.dataset.q}"]`).forEach((x) => x.classList.remove("sel")); b.classList.add("sel");
    testAnswers[b.dataset.q] = b.dataset.o;
  });
  $$("[data-qi]").forEach((inp) => inp.oninput = () => { testAnswers[inp.dataset.qi] = inp.value; });
  $("#cancelTest").onclick = loadTests;
  $("#submitTest").onclick = submitTest;
}

async function submitTest() {
  const r = await api(`/v1/assessments/attempts/${currentTest.attempt_id}/submit`, { method: "POST", body: JSON.stringify({ answers: testAnswers }) });
  r.questions.forEach((q) => {
    const card = $(`#qc-${q.id}`); card.classList.add(q.correct ? "ok" : "bad");
    $(`#qr-${q.id}`).innerHTML = q.correct ? `✓ <b style="color:var(--mint)">Richtig!</b>`
      : `✗ ${q.your_answer ? `You wrote <s>${esc(q.your_answer)}</s>. ` : "No answer. "}Correct: <b style="color:var(--mint)">${esc(q.expected)}</b><br><span class="muted">${esc(q.explanation)}</span>`;
  });
  $("#submitTest").remove(); $("#cancelTest").textContent = "Back to tests";
  $("#testResult").classList.remove("hidden");
  $("#testResult").innerHTML = `<div class="card" style="margin-top:12px">
      <div class="card-head"><div><div class="score-big">${r.score}/${r.max_score}</div><div class="muted">${r.percent}% · ${esc(r.verdict)}</div></div>
      <button class="primary" id="toMemory">See my Learner Memory →</button></div>
      <h3>🧬 How this test changed your memory</h3>
      ${r.categories.map((c) => { const d = Math.round((c.mastery_after - c.mastery_before) * 100);
        return `<div class="mem-change"><span>${esc(c.label)} <span class="muted">(${c.correct}/${c.total})</span></span>
          <span>${pct(c.mastery_before)}% → <b>${pct(c.mastery_after)}%</b> <span class="delta ${d >= 0 ? "up" : "down"}">${d >= 0 ? "+" : ""}${d}</span></span></div>`; }).join("")}
      <p class="muted small">${esc(r.note)}</p></div>`;
  $("#toMemory").onclick = () => show("memory");
  $("#testRunner").scrollIntoView({ behavior: "smooth" });
}

// ---------------------------------------------------------------- REAL-TIME MEMORY STREAM
let memStream = null, memRefreshTimer = null;

function memoryTarget() { return me.role === "student" ? me.id : $("#memStudent").value; }

async function startMemoryStream() {
  memStream?.abort();
  const ctrl = new AbortController(); memStream = ctrl;
  const sid = memoryTarget();
  let backoff = 1000;
  while (!ctrl.signal.aborted) {
    try {
      const res = await fetch(`/v1/memory/${sid}/stream`, { headers: headers(false), signal: ctrl.signal });
      if (!res.ok) throw new Error(res.status);
      $("#liveDot").classList.add("on"); backoff = 1000;
      const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true }); let i;
        while ((i = buf.indexOf("\n\n")) >= 0) {
          const block = buf.slice(0, i); buf = buf.slice(i + 2);
          if ((block.match(/^event: (.*)$/m) || [])[1] === "memory") onMemoryEvent(JSON.parse(block.match(/^data: (.*)$/m)[1]));
        }
      }
    } catch (e) { if (ctrl.signal.aborted) return; }
    $("#liveDot").classList.remove("on");
    await new Promise((r) => setTimeout(r, backoff)); backoff = Math.min(15000, backoff * 2);
  }
}

function onMemoryEvent(ev) {
  const up = ev.mastery >= ev.previous_mastery;
  const verb = { error: "slip noticed", correct: "used correctly", drill_correct: "drill correct", test_correct: "test answer correct" }[ev.type] || ev.type;
  const feed = $("#liveFeed");
  if (feed.querySelector(".muted-start") || feed.textContent.startsWith("Waiting")) feed.innerHTML = "";
  const item = document.createElement("div");
  item.className = `live-item ${up ? "up" : ""}`;
  item.innerHTML = `<span class="d">${up ? "▲" : "▼"} ${esc(ev.label)}</span> · ${esc(verb)} in ${esc(ev.channel)}
    ${ev.span ? `<br><s>${esc(ev.span)}</s> → <b>${esc(ev.fix)}</b>` : ""}
    <br><span class="muted">mastery ${pct(ev.previous_mastery)}% → ${pct(ev.mastery)}% · ${new Date(ev.at * 1000).toLocaleTimeString()}</span>`;
  feed.prepend(item);
  while (feed.children.length > 12) feed.lastChild.remove();
  clearTimeout(memRefreshTimer);
  memRefreshTimer = setTimeout(async () => {   // debounce: one refresh for a burst of events
    if ($("#view-memory").classList.contains("active")) {
      await loadMemory();
      $$(".skill").forEach((el) => { if (el.dataset.cat === ev.category) el.classList.add("flash"); });
    }
    if ($("#view-chat").classList.contains("active")) loadMemoryMini();
  }, 350);
}

// ---------------------------------------------------------------- TUTOR STUDIO
async function loadStudio() {
  const t = await api(`/v1/tutors/${TUTOR_ID}`);
  const f = $("#tutorForm");
  ["name", "level", "explain_language", "persona", "tone", "teacher_instructions"].forEach((k) => f[k].value = t[k] ?? "");
  f.allow_general_knowledge.checked = t.allow_general_knowledge;
  loadSources(); loadEscalations();
}
$("#tutorForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target;
  const body = {}; ["name", "level", "explain_language", "persona", "tone", "teacher_instructions"].forEach((k) => body[k] = f[k].value);
  body.allow_general_knowledge = f.allow_general_knowledge.checked;
  await api(`/v1/tutors/${TUTOR_ID}`, { method: "PATCH", body: JSON.stringify(body) });
  $("#saveMsg").textContent = "Saved. Applies to the next tutor reply."; loadTutorHeader();
});
async function loadSources() {
  const s = await api(`/v1/tutors/${TUTOR_ID}/sources`);
  $("#sourceList").innerHTML = s.length ? `<table><tr><th>Source</th><th>Status</th><th>Chunks</th></tr>${s.map((x) =>
    `<tr><td>${esc(x.title)}</td><td>${esc(x.status)}${x.error ? ` <span class="muted">(${esc(x.error)})</span>` : ""}</td><td>${x.chunk_count}</td></tr>`).join("")}</table>` : "<p class='muted'>No sources yet.</p>";
}
$("#uploadForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = $("#fileInput").files[0]; if (!file) return toast("Choose a file first");
  const fd = new FormData(); fd.append("file", file);
  try { await api(`/v1/tutors/${TUTOR_ID}/sources`, { method: "POST", body: fd }); toast("✓ Indexed. The tutor can use it now."); }
  catch (err) { toast(err.message); }
  loadSources();
});
$("#searchForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = $("#searchInput").value.trim(); if (!q) return;
  const r = await api(`/v1/tutors/${TUTOR_ID}/search?q=${encodeURIComponent(q)}`);
  $("#searchResults").innerHTML = `<p><b>${r.grounded ? "✓ Answerable from course notes" : "✗ Not covered: the tutor will say so"}</b></p>` +
    r.hits.slice(0, 4).map((h) => `<div class="src"><div class="t">${h.ref} · ${esc(h.section.split(" > ").slice(-1)[0])}</div><div class="p">${esc(h.preview)}…</div><div class="p">score ${h.score} · vector ${h.cosine} · keyword ${h.bm25}</div></div>`).join("");
});
async function loadEscalations() {
  const list = await api("/v1/escalations");
  $("#escCount").textContent = list.length;
  $("#escList").innerHTML = list.length ? list.map((x) => `<div class="esc">
      <div class="small muted">${esc(x.student_id)} · ${esc(x.reason)} · ${esc(x.channel || "chat")} · ${new Date(x.created_at * 1000).toLocaleString()}</div>
      <div class="q">${esc(x.question)}</div>
      <textarea rows="2" id="rep-${x.id}" placeholder="Your answer to the student"></textarea>
      <button class="ghost" data-esc="${x.id}">Send answer</button></div>`).join("") : "No open questions.";
  $$("[data-esc]").forEach((b) => b.onclick = async () => {
    const reply = $(`#rep-${b.dataset.esc}`).value.trim(); if (!reply) return;
    await api(`/v1/escalations/${b.dataset.esc}/resolve`, { method: "POST", body: JSON.stringify({ reply }) });
    toast(list.find((x) => x.id === b.dataset.esc)?.conversation_id ? "Answer sent to the student's chat." : "Marked as handled."); loadEscalations();
  });
}

// ---------------------------------------------------------------- CLASS INSIGHTS
async function loadInsights() {
  const [o, u, nt] = await Promise.all([api("/v1/memory/class-overview"), api("/v1/admin/usage"), api("/v1/admin/notifications")]);
  // AI-AC-05: limits reached (soft = warning, hard = blocked), one notice per student/tenant, metric and period
  $("#notifications").innerHTML = nt.length ? nt.map((n) => `<div class="ntf ${n.level}">
      <b>${n.level === "hard" ? "Limit reached" : "Nearing limit"}</b> · ${esc(n.user_id || "whole institute")} · ${esc(n.metric.replace(/_/g, " "))}
      (${n.used} / ${n.limit_value}) · ${esc(n.period)}<div class="muted">${esc(n.message)}</div></div>`).join("")
    : "<p class='muted'>No usage alerts.</p>";
  const max = Math.max(1, ...o.patterns.map((p) => p.errors));
  $("#patterns").innerHTML = o.patterns.length ? o.patterns.map((p) => `
    <div class="skill"><div class="skill-top"><span class="skill-name">${esc(p.label)}</span><span class="muted small">${p.students} student(s) · ${p.errors} mistakes</span></div>
    <div class="bar" style="margin-top:6px"><div style="width:${(100 * p.errors) / max}%;background:var(--violet)"></div></div>
    <div class="skill-meta">avg mastery ${pct(p.avg_mastery)}%</div></div>`).join("") : "<p class='muted'>No data yet.</p>";
  $("#studentsAtt").innerHTML = `<table><tr><th>Student</th><th>Avg mastery</th><th>Mistakes</th></tr>${o.students.map((s) =>
    `<tr><td>${esc(s.student_id)}</td><td>${pct(s.avg_mastery)}%</td><td>${s.errors}</td></tr>`).join("")}</table>`;
  $("#usage").innerHTML = u.length ? `<table><tr><th>Feature</th><th>Provider</th><th>Calls</th><th>Avg ms</th><th>Voice min</th></tr>${u.map((r) =>
    `<tr><td>${esc(r.feature)}</td><td>${esc(r.provider)}</td><td>${r.calls}</td><td>${r.avg_latency_ms ?? "-"}</td><td>${r.voice_minutes || "-"}</td></tr>`).join("")}</table>` : "No AI calls yet.";
}

// ---------------------------------------------------------------- boot
hydrateIcons();
applyRole();
loadHealth();
loadTutorHeader();
restoreChat();
startMemoryStream();
