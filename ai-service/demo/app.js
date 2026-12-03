/* LeapTutor AI demo client.
   Plays the role of the LeapOS frontend: it sends the identity headers the main backend would send.
   Voice uses the browser's built-in Web Speech API (free, no key). Best in Chrome or Edge. */

const TUTOR_ID = "tut_demo_german";
const TENANT = "germanleap";
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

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
}
$$("#nav button").forEach((b) => b.addEventListener("click", () => show(b.dataset.view)));
$$("[data-goto]").forEach((b) => b.addEventListener("click", () => show(b.dataset.goto)));

$("#identity").addEventListener("change", (e) => {
  const [role, id, name] = e.target.value.split("|");
  me = { role, id, name };
  applyRole();
  resetChat();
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
      b.title = "No AI model connected. Start Ollama to enable the live model.";
    } else {
      b.textContent = `Live AI · ${h.llm.model}`;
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
function resetChat() {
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
}
$("#newChat").onclick = resetChat;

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
            <span>${data.grounded ? "grounded in course notes" : "not from course notes"} · ${esc(data.provider)} · ${data.latency_ms} ms</span>
            <button title="Helpful" data-v="1">👍</button><button title="Not helpful" data-v="-1">👎</button>`;
          foot.querySelectorAll("button").forEach((b) => b.onclick = async () => {
            await api(`/v1/messages/${data.message_id}/feedback`, { method: "POST", body: JSON.stringify({ value: +b.dataset.v }) }).catch(() => {});
            toast("Thanks! Feedback helps us improve the tutor.");
          });
          ai.appendChild(foot);
          renderSources(meta?.sources || [], data.citations);
          if (!data.memory.errors.length && data.memory.correct.length) renderMistakes([], data.memory.correct);
          loadMemoryMini();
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

// ---------------------------------------------------------------- SPEAKING ROOM
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let session = null, recog = null, listening = false, germanVoice = null;

function pickVoice(lang = "de-DE") {
  const voices = speechSynthesis.getVoices();
  germanVoice = voices.find((v) => v.lang === lang && /Google|Microsoft|Natural/i.test(v.name)) || voices.find((v) => v.lang?.startsWith(lang.slice(0, 2))) || null;
}
if ("speechSynthesis" in window) { pickVoice(); speechSynthesis.onvoiceschanged = () => pickVoice(); }
function speak(text, lang = "de-DE") {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window)) return resolve();
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang; if (germanVoice) u.voice = germanVoice;
    u.rate = parseFloat($("#rate").value || "0.9");
    u.onend = resolve; u.onerror = resolve;
    speechSynthesis.speak(u);
  });
}

async function loadScenarios() {
  if (session) return;
  $("#speechSupport").textContent = SR ? "🎙️ Voice works in this browser. Allow microphone access when asked."
    : "⚠️ This browser has no built-in speech recognition. Use Chrome or Edge for voice, or type your answers.";
  const list = await api("/v1/speaking/scenarios");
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

async function startSession(id) {
  try {
    session = await api("/v1/speaking/sessions", { method: "POST", body: JSON.stringify({ scenario_id: id }) });
  } catch (e) { return toast(e.message); }
  $("#scenarioPicker").classList.add("hidden"); $("#reportView").classList.add("hidden"); $("#sessionView").classList.remove("hidden");
  $("#sessTitle").textContent = session.scenario.title;
  $("#sessPersona").textContent = session.scenario.persona;
  $("#turns").innerHTML = "";
  $("#tipList").innerHTML = session.scenario.tips.map((t) => `<li title="Click to hear it">🔈 ${esc(t)}</li>`).join("");
  $$("#tipList li").forEach((li, i) => li.onclick = () => speak(session.scenario.tips[i], session.scenario.speech_lang));
  renderGoals(session.goals);
  pickVoice(session.scenario.speech_lang);
  addTurn("ai", session.ai_text);
  await speak(session.ai_text, session.scenario.speech_lang);
}
function renderGoals(state) {
  $("#goalList").innerHTML = session.scenario.goals.length
    ? session.scenario.goals.map((g) => `<li class="${state[g.id] ? "done" : ""}">${esc(g.text)}</li>`).join("")
    : "<li>Just talk! Lena will keep the conversation going.</li>";
}
function addTurn(who, text, extra = "") {
  const d = document.createElement("div");
  d.className = `turn ${who}`;
  d.innerHTML = `<span class="who">${who === "ai" ? "AI partner" : "You"}${extra}</span>${esc(text)}`;
  $("#turns").appendChild(d); $("#turns").scrollTop = $("#turns").scrollHeight;
}

async function sendTurn(text, confidence = null) {
  text = text.trim(); if (!text || !session) return;
  addTurn("learner", text, confidence != null ? ` · clarity ${Math.round(confidence * 100)}%` : "");
  $("#micStatus").textContent = "Thinking...";
  try {
    const r = await api(`/v1/speaking/sessions/${session.session_id}/turns`, { method: "POST", body: JSON.stringify({ text, confidence }) });
    if (r.feedback.errors.length) {
      const f = document.createElement("div"); f.className = "turn-fix";
      f.innerHTML = `💡 <b>${esc(r.feedback.corrected)}</b><br>${esc(r.feedback.errors[0].explanation)}`;
      $("#turns").appendChild(f);
    }
    session.goals = r.goals; renderGoals(r.goals);
    r.goals_completed_now.forEach((gid) => toast(`🎯 Goal reached: ${session.scenario.goals.find((g) => g.id === gid).text}`));
    addTurn("ai", r.ai_text);
    $("#micStatus").textContent = "AI is speaking...";
    await speak(r.ai_text, session.scenario.speech_lang);
    $("#micStatus").textContent = r.scene_complete ? "🎉 Scene complete! Click 'End & get report'." : "Tap the mic and answer";
  } catch (e) { toast(e.message); $("#micStatus").textContent = "Tap the mic and speak German"; }
}

$("#micBtn").onclick = () => {
  if (!SR) return toast("Voice input needs Chrome or Edge. You can type your answer below.");
  if (listening) { recog?.stop(); return; }
  speechSynthesis.cancel();
  recog = new SR();
  recog.lang = session?.scenario.speech_lang || "de-DE";
  recog.interimResults = true; recog.maxAlternatives = 1; recog.continuous = false;
  recog.onstart = () => { listening = true; $("#micBtn").classList.add("listening"); $("#micStatus").textContent = "Listening... (take your time)"; };
  recog.onresult = (e) => {
    let interim = "", final = null, conf = null;
    for (const r of e.results) {
      if (r.isFinal) { final = (final || "") + r[0].transcript; conf = r[0].confidence || null; }
      else interim += r[0].transcript;
    }
    $("#interim").textContent = interim || final || "";
    if (final) { recog._final = final; recog._conf = conf; }
  };
  recog.onerror = (e) => { if (e.error !== "no-speech" && e.error !== "aborted") toast(`Microphone: ${e.error}`); };
  recog.onend = () => {
    listening = false; $("#micBtn").classList.remove("listening"); $("#interim").textContent = "";
    if (recog._final) sendTurn(recog._final, recog._conf); else $("#micStatus").textContent = "Didn't catch that. Tap and try again.";
  };
  recog.start();
};
$("#speakTypeForm").addEventListener("submit", (e) => { e.preventDefault(); sendTurn($("#speakInput").value); $("#speakInput").value = ""; });

$("#endSession").onclick = async () => {
  if (!session) return;
  speechSynthesis.cancel();
  const rep = await api(`/v1/speaking/sessions/${session.session_id}/end`, { method: "POST" });
  const lang = session.scenario.speech_lang;
  session = null;
  $("#sessionView").classList.add("hidden"); $("#reportView").classList.remove("hidden");
  $("#reportBody").innerHTML = `
    <div class="stats">
      <div class="stat"><div class="v">${rep.goals_completed.length}/${rep.goals_completed.length + rep.goals_missed.length}</div><div class="l">scene goals</div></div>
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
$("#memStudent").onchange = () => loadMemory();

async function loadMemory() {
  const sid = memoryStudent();
  $("#drillArea").innerHTML = "";
  $("#startDrills").classList.toggle("hidden", me.role !== "student");
  const [p, tl] = await Promise.all([api(`/v1/memory/${sid}/profile`), api(`/v1/memory/${sid}/timeline?limit=12`)]);
  $("#memHeadline").innerHTML = p.headline
    ? `<div class="big">🧬</div><div><b>${esc(p.headline)}</b><div class="small" style="opacity:.8">${p.total_errors} mistakes analysed · ${p.skills_tracked} patterns tracked · ${p.due_count} due for review</div></div>`
    : `<div class="big">🌱</div><div><b>No patterns yet.</b><div class="small" style="opacity:.8">Chat or speak in German and the memory builds itself.</div></div>`;
  $("#dna").innerHTML = p.skills.length ? p.skills.map((s) => {
    const ex = s.recent_examples[0];
    const trend = { better: "↘ fewer mistakes this week", worse: "↗ more mistakes this week", steady: "→ steady" }[s.trend];
    return `<div class="skill">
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
resetChat();
