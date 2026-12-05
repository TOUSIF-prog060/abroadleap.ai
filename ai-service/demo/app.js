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
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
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
  applyRole();
  restoreChat();
  startMemoryStream();
  show(role === "teacher" ? "studio" : "chat");
});
function applyRole() {
  $$(".staff-only").forEach((el) => el.classList.toggle("hidden", me.role === "student"));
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

async function loadScenarios() {
  if (session) return;
  $("#speechSupport").textContent = SR ? "🎙️ Hands-free voice works in this browser. Allow microphone access when asked."
    : "⚠️ This browser has no built-in speech recognition. Use Chrome or Edge for voice, or type your answers.";
  const list = (await api("/v1/speaking/scenarios")).filter((s) => s.mode !== "teacher"); // teacher = big button above
  $("#scenarioGrid").innerHTML = list.map((s) => `
    <div class="card scenario" data-id="${s.id}">
      <span class="pill lvl">${esc(s.level)}</span>
      <h3>${esc(s.title)}</h3>
      <p>${esc(s.setting)}</p>
      <p><b>You talk to:</b> ${esc(s.persona)}</p>
      <p class="small">${s.goals.length ? `🎯 ${s.goals.length} goals` : "Open conversation"}</p>
    </div>`).join("");
  $$(".scenario").forEach((c) => c.onclick = () => startSession(c.dataset.id));
}

function setStageStatus(st, label) {
  $("#stageStatus").textContent = label || "";
  $("#stageStatus").dataset.state = st;
  $("#orbToggle").textContent = st === "paused" ? "▶" : "⏸";
}
function renderGoals(state) {
  if (session.scenario.mode === "teacher") {
    $("#goalChips").innerHTML = session.practice
      ? `<span class="goal-chip practice-chip">🎯 Now say: <b>${esc(session.practice)}</b> · listening in German</span>`
      : `<span class="goal-chip">🧑‍🏫 Ask in English how to say anything · listening in English</span>`;
    return;
  }
  $("#goalChips").innerHTML = session.scenario.goals.length
    ? session.scenario.goals.map((g) => `<span class="goal-chip ${state[g.id] ? "done" : ""}">${state[g.id] ? "✓" : "○"} ${esc(g.text)}</span>`).join("")
    : `<span class="goal-chip">💬 Free conversation: talk about anything</span>`;
}
function addTurn(who, text, extra = "") {
  const d = document.createElement("div");
  d.className = `turn ${who}`;
  const aiName = session?.scenario.mode === "teacher" ? "Teacher" : "AI partner";
  d.innerHTML = `<span class="who">${who === "ai" ? aiName : "You"}${extra}</span>${who === "ai" ? renderSpoken(text) : esc(text)}`;
  $("#turns").appendChild(d); $("#turns").scrollTop = $("#turns").scrollHeight;
  return d;
}
let currentAiTurn = null;

async function startSession(id) {
  try {
    // tutor_id: teacher mode teaches from this tutor's course books (ignored by roleplay scenarios)
    session = await api("/v1/speaking/sessions", { method: "POST", body: JSON.stringify({ scenario_id: id, tutor_id: TUTOR_ID }) });
  } catch (e) { return toast(e.message); }
  const isTeacher = session.scenario.mode === "teacher";
  session.practice = null;
  $("#speakInput").placeholder = isTeacher ? "Type a question in English, or the German phrase…" : "Type your answer in German…";
  $("#scenarioPicker").classList.add("hidden"); $("#reportView").classList.add("hidden"); $("#sessionView").classList.remove("hidden");
  $("#sessTitle").textContent = session.scenario.title;
  $("#sessPersona").textContent = session.scenario.persona;
  $("#turns").innerHTML = ""; $("#caption").innerHTML = "&nbsp;"; $("#latency").textContent = "⚡ –";
  $("#rate").value = /A1|A2/.test(session.scenario.level) ? "0.9" : "1";
  $("#tipList").innerHTML = session.scenario.tips.map((t) => `<li title="Click to hear it">🔈 ${esc(t)}</li>`).join("");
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
        if (d.goals) { session.goals = d.goals; renderGoals(d.goals); }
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
      onLatency: (ms) => { $("#latency").textContent = `⚡ ${ms} ms`; $("#latency").className = `lat-chip ${ms < 1200 ? "good" : ms < 2500 ? "ok" : "slow"}`; },
      onInterrupted: () => { currentAiTurn?.classList.add("cut"); currentAiTurn = null; },
      onNudge: () => { currentAiTurn = null; },
      onError: (m) => toast(m, 4500),
    },
  });
  voice.bargeEnabled = $("#bargeIn").checked;
  await voice.start(session.ai_text);
}

$("#startTeacher").onclick = () => startSession("teacher");
$("#orb").onclick = () => voice?.togglePause();
$("#orbToggle").onclick = () => voice?.togglePause();
$("#muteBtn").onclick = () => {
  if (!voice) return; voice.setMuted(!voice.muted);
  $("#muteBtn").textContent = voice.muted ? "🔇" : "🎙️"; $("#muteBtn").classList.toggle("off", voice.muted);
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
  const phraseList = (arr) => arr.map((p) => `<li><b>${esc(p)}</b> <button class="ghost" data-hear-phrase="${esc(p)}">🔊</button></li>`).join("");
  $("#reportBody").innerHTML = `
    ${teach ? `
    <h3>🗣️ Phrases you said correctly</h3>
    ${rep.phrases_learned?.length ? `<ul>${phraseList(rep.phrases_learned)}</ul>` : "<p class='muted'>None yet. Ask the teacher for a phrase and repeat it.</p>"}
    ${rep.phrases_to_review?.length ? `<h3>🔁 Practise these again</h3><ul>${phraseList(rep.phrases_to_review)}</ul>` : ""}` : ""}
    <div class="stats">
      ${teach ? `<div class="stat"><div class="v">${rep.phrases_learned?.length ?? 0}</div><div class="l">phrases learned</div></div>`
        : `<div class="stat"><div class="v">${rep.goals_completed.length}/${rep.goals_completed.length + rep.goals_missed.length}</div><div class="l">scene goals</div></div>`}
      <div class="stat"><div class="v">${rep.words_spoken}</div><div class="l">words spoken</div></div>
      <div class="stat"><div class="v">${rep.learner_turns}</div><div class="l">your turns</div></div>
      <div class="stat"><div class="v">${rep.clarity_score ?? "–"}${rep.clarity_score != null ? "%" : ""}</div><div class="l">clarity (indicative)</div></div>
    </div>
    <h3>✅ What went well</h3><ul>${rep.strengths.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
    <h3>🛠️ Corrections from this conversation</h3>
    ${rep.corrections.length ? rep.corrections.map((c, i) => `
      <div class="corr">
        <div><s style="color:var(--red)">${esc(c.you_said)}</s></div>
        <div><b style="color:var(--mint)">${esc(c.better)}</b></div>
        <div class="muted small">${esc(c.why)}</div>
        <div class="row2"><button class="ghost" data-hear="${i}">🔊 Hear it</button><button class="ghost" data-say="${i}">🎙️ Say it</button></div>
        <div class="pron" id="pron-${i}"></div>
      </div>`).join("") : "<p class='muted'>No mistakes detected. Sehr gut!</p>"}
    <h3>🎯 Focus next</h3><p>${rep.focus_next.map(esc).join(", ") || "Keep practising!"}</p>
    ${rep.memory_headline ? `<p class="muted small">🧬 ${esc(rep.memory_headline)}</p>` : ""}
    <p class="muted small">${esc(rep.clarity_note)}</p>`;
  $$("[data-hear-phrase]").forEach((b) => b.onclick = () => speak(b.dataset.hearPhrase, target));
  $$("[data-hear]").forEach((b) => b.onclick = () => speak(rep.corrections[+b.dataset.hear].better, lang));
  $$("[data-say]").forEach((b) => b.onclick = () => practiseSaying(rep.corrections[+b.dataset.say].better, `#pron-${b.dataset.say}`, lang));
};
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
      <div class="small muted">${esc(x.student_id)} · ${esc(x.reason)} · ${new Date(x.created_at * 1000).toLocaleString()}</div>
      <div class="q">${esc(x.question)}</div>
      <textarea rows="2" id="rep-${x.id}" placeholder="Your answer to the student"></textarea>
      <button class="ghost" data-esc="${x.id}">Send answer</button></div>`).join("") : "No open questions.";
  $$("[data-esc]").forEach((b) => b.onclick = async () => {
    const reply = $(`#rep-${b.dataset.esc}`).value.trim(); if (!reply) return;
    await api(`/v1/escalations/${b.dataset.esc}/resolve`, { method: "POST", body: JSON.stringify({ reply }) });
    toast("Answer sent to the student's chat."); loadEscalations();
  });
}

// ---------------------------------------------------------------- CLASS INSIGHTS
async function loadInsights() {
  const [o, u] = await Promise.all([api("/v1/memory/class-overview"), api("/v1/admin/usage")]);
  const max = Math.max(1, ...o.patterns.map((p) => p.errors));
  $("#patterns").innerHTML = o.patterns.length ? o.patterns.map((p) => `
    <div class="skill"><div class="skill-top"><span class="skill-name">${esc(p.label)}</span><span class="muted small">${p.students} student(s) · ${p.errors} mistakes</span></div>
    <div class="bar" style="margin-top:6px"><div style="width:${(100 * p.errors) / max}%;background:var(--violet)"></div></div>
    <div class="skill-meta">avg mastery ${pct(p.avg_mastery)}%</div></div>`).join("") : "<p class='muted'>No data yet.</p>";
  $("#studentsAtt").innerHTML = `<table><tr><th>Student</th><th>Avg mastery</th><th>Mistakes</th></tr>${o.students.map((s) =>
    `<tr><td>${esc(s.student_id)}</td><td>${pct(s.avg_mastery)}%</td><td>${s.errors}</td></tr>`).join("")}</table>`;
  $("#usage").innerHTML = u.length ? `<table><tr><th>Feature</th><th>Provider</th><th>Calls</th><th>Avg ms</th></tr>${u.map((r) =>
    `<tr><td>${esc(r.feature)}</td><td>${esc(r.provider)}</td><td>${r.calls}</td><td>${r.avg_latency_ms ?? "-"}</td></tr>`).join("")}</table>` : "No AI calls yet.";
}

// ---------------------------------------------------------------- boot
applyRole();
loadHealth();
loadTutorHeader();
restoreChat();
startMemoryStream();
