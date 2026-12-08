/* LeapTutor voice conversation engine ("voice orb").
 *
 * Feels like talking, not like pressing buttons:
 *  - hands-free: the mic stays open, an on-device voice activity detector (VAD) decides when you start/stop
 *  - fast endpointing: your turn is sent ~0.65 s after you stop (0.8 s for A1/A2 roleplays, 0.25 s once a practice
 *    phrase is fully heard),
 *    timed by the on-device voice detector, not by the recogniser's late final results
 *  - instant hand-off: all parts of a reply are queued in the speech engine at once (no gap between English and
 *    German), and a soft chime marks "your turn" the moment the AI stops
 *  - better listening: up to 5 recognition alternatives go to the server, and the practice phrase is used as a
 *    recognition hint where the browser supports it
 *  - streaming: the server sends instant feedback, then each sentence as soon as it is ready; we start speaking
 *    sentence 1 while sentence 2 is still being generated
 *  - barge-in: talk over the AI (or tap the orb) and it stops and listens
 *  - teacher-like patience: gentle nudges in German if you go quiet, with a phrase you could say
 *  - the orb reacts to YOUR voice level (listening), breathes while thinking, and pulses with the AI's speech
 *
 * Everything runs in the browser with free built-in APIs (Web Audio, Web Speech). Per animation frame we read
 * one 512-sample buffer and draw one path: a few % of one CPU core. No audio is uploaded by our code; only text.
 */
(function () {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

  const STATE_STYLE = {
    idle:      { a: "#8b97ad", b: "#c9d2e3", label: "Tap the orb to start talking" },
    listening: { a: "#456bfa", b: "#38c6f4", label: "Your turn… just talk" },
    hearing:   { a: "#2f5bff", b: "#22d3ee", label: "I'm listening…" },
    thinking:  { a: "#7958e8", b: "#b39dff", label: "Thinking…" },
    speaking:  { a: "#7958e8", b: "#f472b6", label: "Speaking. Talk anytime to interrupt" },
    paused:    { a: "#8b97ad", b: "#c9d2e3", label: "Paused. Tap the orb to continue" },
  };

  function lerp(a, b, t) { return a + (b - a) * t; }

  class Orb {
    constructor(canvas) {
      this.c = canvas; this.ctx = canvas.getContext("2d");
      this.level = 0; this.target = 0; this.t = 0; this.state = "idle"; this.running = false;
      this.colA = "#8b97ad"; this.colB = "#c9d2e3";
    }
    start() { if (!this.running) { this.running = true; this._last = performance.now(); requestAnimationFrame((n) => this.frame(n)); } }
    stop() { this.running = false; }
    setLevel(x) { this.target = Math.max(0, Math.min(1, x)); }
    frame(now) {
      if (!this.running) return;
      const dt = Math.min(0.05, (now - this._last) / 1000); this._last = now; this.t += dt;
      // fast attack, slow release: feels responsive but calm
      const k = this.target > this.level ? 18 : 5;
      this.level += (this.target - this.level) * Math.min(1, k * dt);
      this.draw();
      requestAnimationFrame((n) => this.frame(n));
    }
    draw() {
      const { ctx, c } = this; const W = c.width, H = c.height, cx = W / 2, cy = H / 2;
      ctx.clearRect(0, 0, W, H);
      const st = this.state; let lvl = this.level;
      if (st === "thinking") lvl = 0.12 + 0.08 * Math.sin(this.t * 3.2);
      if (st === "idle" || st === "paused") lvl = 0.04 + 0.03 * Math.sin(this.t * 1.5);
      const base = W * 0.27 * (1 + lvl * 0.28);
      const wobble = W * (0.012 + lvl * 0.06);
      // glow
      const glow = ctx.createRadialGradient(cx, cy, base * 0.6, cx, cy, base * 1.6);
      glow.addColorStop(0, this.colB + "55"); glow.addColorStop(1, this.colB + "00");
      ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(cx, cy, base * 1.6, 0, Math.PI * 2); ctx.fill();
      // organic blob: sum of slow sine waves around the circle
      const N = 96; ctx.beginPath();
      for (let i = 0; i <= N; i++) {
        const a = (i / N) * Math.PI * 2;
        const r = base + wobble * (Math.sin(a * 3 + this.t * 2.1) * 0.6 + Math.sin(a * 5 - this.t * 2.9) * 0.4 + Math.sin(a * 2 + this.t * 1.3) * 0.5);
        const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r;
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      const rot = this.t * (st === "thinking" ? 1.6 : 0.4);
      const g = ctx.createLinearGradient(cx + Math.cos(rot) * base, cy + Math.sin(rot) * base, cx - Math.cos(rot) * base, cy - Math.sin(rot) * base);
      g.addColorStop(0, this.colA); g.addColorStop(1, this.colB);
      ctx.fillStyle = g; ctx.fill();
      // inner highlight
      const hl = ctx.createRadialGradient(cx - base * 0.35, cy - base * 0.4, 2, cx - base * 0.2, cy - base * 0.2, base);
      hl.addColorStop(0, "rgba(255,255,255,0.55)"); hl.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = hl; ctx.fill();
    }
    setState(st) {
      this.state = st;
      const s = STATE_STYLE[st] || STATE_STYLE.idle;
      this.colA = s.a; this.colB = s.b;
    }
  }

  class VoiceConversation {
    /**
     * opts: { session, headers(), canvas, level, callbacks: {onState, onUserText, onInterim, onFeedback,
     *         onAiSentence, onAiDone, onLatency, onError, onNudge, onSafety, onLimit, onEnded} }
     */
    constructor(opts) {
      this.o = opts; this.cb = opts.callbacks || {};
      this.lang = opts.session.scenario.speech_lang || "de-DE";
      // Teacher mode: explanations in this.lang (English), German parts (<de>, <practice>) in targetLang.
      // We listen in English for questions and switch to German while the learner repeats a phrase.
      this.mode = opts.session.scenario.mode || "roleplay";
      this.targetLang = opts.session.scenario.target_lang || this.lang;
      this.recLang = this.lang; this.practice = null;
      this.orb = new Orb(opts.canvas);
      this.state = "idle"; this.active = false; this.muted = false;
      this.pending = 0; this.ttsGen = 0; this.speakingNow = false; this.streamDone = true; this.abort = null;
      this.alts = [];
      this.finalText = ""; this.interimText = ""; this.lastHeard = 0; this.lastSpeechAt = 0;
      this.nudges = 0; this.interruptedFlag = false; this.bargeEnabled = true;
      // beginners get more time to think mid-sentence
      const beginner = /A1|A2/.test(opts.session.scenario.level || "");
      this.endpointMs = beginner ? 800 : 650;   // roleplay: end of turn after this much silence (voice detector)
      // recognition hints for roleplays: the scene's useful phrases (browsers that support Web Speech phrases)
      this.hints = [...(opts.session.scenario.tips || []), ...(opts.session.scenario.goals || []).map((g) => g.say)]
        .filter(Boolean).slice(0, 12);
      this.rate = beginner ? 0.9 : 1.0;
      this.noiseFloor = 0.006; this.voiceFrames = 0;
      this.pickVoice();
      if ("speechSynthesis" in window) speechSynthesis.onvoiceschanged = () => this.pickVoice();
    }

    // ------------------------------------------------------------------ lifecycle
    async start(openingText) {
      this.orb.start();
      try {
        this.stream = await navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
        });
        this.ac = new (window.AudioContext || window.webkitAudioContext)();
        const src = this.ac.createMediaStreamSource(this.stream);
        this.an = this.ac.createAnalyser(); this.an.fftSize = 512; this.an.smoothingTimeConstant = 0.2;
        src.connect(this.an); this.buf = new Float32Array(this.an.fftSize);
        this.micOk = true;
      } catch (e) {
        this.micOk = false;
        this.cb.onError?.("Microphone not available: you can still type your answers.");
      }
      if (!SR) this.cb.onError?.("This browser has no speech recognition (use Chrome or Edge). Typing works.");
      this.active = true;
      this.tick = setInterval(() => this.loop(), 30); // VAD + endpointing at ~33 Hz (cheap)
      if (openingText) this.enqueue(openingText, true); else this.listen();
    }

    stop() {
      this.active = false; clearInterval(this.tick);
      this.abort?.abort(); this.stopRecognition(true);
      this.cancelSpeech(); this.orb.setState("idle"); this.orb.stop();
      this.stream?.getTracks().forEach((t) => t.stop()); this.ac?.close().catch(() => {});
    }

    // run `fn` once the speech queue is empty (or after 15 s at most)
    whenQuiet(fn) {
      const t0 = performance.now();
      const check = () => (!("speechSynthesis" in window) || !speechSynthesis.speaking || performance.now() - t0 > 15000)
        ? (this.stop(), fn()) : setTimeout(check, 200);
      setTimeout(check, 300);
    }

    togglePause() {
      if (!this.active) return;
      if (this.state === "paused") { this.listen(); return; }
      if (this.state === "speaking") { this.interrupt(); return; } // tap = interrupt
      this.stopRecognition(true); this.setState("paused");
    }

    setMuted(m) { this.muted = m; if (m) this.stopRecognition(true); else if (this.state === "listening") this.listen(); }

    setState(st) {
      this.state = st; this.orb.setState(st === "listening" && this.voiceFrames > 3 ? "hearing" : st);
      this.cb.onState?.(st, (STATE_STYLE[st] || {}).label);
    }

    // ------------------------------------------------------------------ audio level + VAD + endpointing
    rms() {
      if (!this.an) return 0;
      this.an.getFloatTimeDomainData(this.buf);
      let s = 0; for (let i = 0; i < this.buf.length; i++) s += this.buf[i] * this.buf[i];
      return Math.sqrt(s / this.buf.length);
    }

    loop() {
      if (!this.active) return;
      const now = performance.now();
      const r = this.muted ? 0 : this.rms();
      const speakingAI = this.state === "speaking";
      // adaptive noise floor (only learn while nobody is talking)
      if (!speakingAI && r < this.noiseFloor * 2.5) this.noiseFloor = lerp(this.noiseFloor, Math.max(0.002, r), 0.02);
      const thr = Math.max(0.012, this.noiseFloor * 3) * (speakingAI ? 2.4 : 1); // higher bar while AI talks (echo)
      const isVoice = r > thr;
      this.voiceFrames = isVoice ? this.voiceFrames + 1 : Math.max(0, this.voiceFrames - 1);
      if (isVoice) this.lastSpeechAt = now;

      // orb level
      if (speakingAI) {
        const fake = 0.35 + 0.22 * Math.sin(now / 90) + 0.15 * Math.sin(now / 37) + (this.boundaryKick || 0);
        this.boundaryKick = (this.boundaryKick || 0) * 0.85;
        this.orb.setLevel(fake);
      } else if (this.state === "listening") {
        // measured for the report: when the learner started talking (response time) and for how long
        if (isVoice && this.voiceFrames >= 3 && !this.firstVoiceAt && now - this.listenStartedAt > 250) this.firstVoiceAt = now - 90;
        this.orb.setLevel(Math.min(1, (r / (thr * 4))));
        this.orb.setState(this.voiceFrames > 3 ? "hearing" : "listening");
      } else this.orb.setLevel(0);

      // barge-in. The browser's echo cancellation does not always remove the AI's own voice coming out of the
      // speakers, so learn how loud that echo is on this mic while the AI talks, and only interrupt on speech clearly
      // louder than it for ~0.4 s. (Off by default in the teacher lesson: there the learner listens first.)
      if (speakingAI) {
        if (now - (this.speakStartedAt || 0) > 150) this.echo = lerp(this.echo || 0, r, r > (this.echo || 0) ? 0.08 : 0.004);
        const loud = r > Math.max(thr, (this.echo || 0) * 2.2);
        this.bargeFrames = loud ? (this.bargeFrames || 0) + 1 : Math.max(0, (this.bargeFrames || 0) - 2);
        if (this.bargeEnabled && this.bargeFrames >= 13 && now - (this.speakStartedAt || 0) > 600) {
          this.bargeFrames = 0; this.voiceFrames = 0; this.interrupt(); return;
        }
      } else this.bargeFrames = 0;

      if (this.state === "listening") {
        const said = (this.finalText + " " + this.interimText).trim();
        const haveText = said.length > 0;
        // Endpoint on the on-device voice detector (it knows you stopped right away), not on the recogniser: its
        // final result arrives ~0.5 s late and used to restart the wait. Teacher mode: questions end after 0.65 s;
        // a repeat that already contains the whole practice phrase is sent after 0.25 s.
        let endMs = this.endpointMs;
        if (this.mode === "teacher") endMs = this.recLang === this.lang ? 650 : (this.heardPractice(said) ? 250 : 850);
        const vadQuiet = now - (this.micOk ? this.lastSpeechAt : this.lastHeard);
        const recQuiet = now - this.lastHeard;
        if (haveText && ((vadQuiet > endMs && recQuiet > Math.min(endMs, 250)) || recQuiet > endMs + 1200)) {
          this.commitTurn(); return;
        }
        // teacher-like nudges when the learner stays silent
        if (!haveText && now - this.listenStartedAt > 9000 && this.nudges === 0) { this.nudges = 1; this.nudge(0); }
        else if (!haveText && now - this.listenStartedAt > 22000 && this.nudges === 1) { this.nudges = 2; this.nudge(1); }
      }
    }

    // ------------------------------------------------------------------ speech recognition
    listen(handOff = false) {
      if (!this.active) return;
      this.finalText = ""; this.interimText = ""; this.alts = [];
      this.listenStartedAt = performance.now(); this.lastHeard = 0; this.firstVoiceAt = null;
      this.setState("listening");
      if (handOff) this.chime();
      if (!SR || this.muted) return;
      this.stopRecognition(true);
      const rec = new SR();
      rec.lang = this.recLang || this.lang; rec.continuous = true; rec.interimResults = true; rec.maxAlternatives = 5;
      // recognition hint: the phrase the learner is repeating (Web Speech "phrases", newer Chrome/Edge)
      if (this.practice && this.recLang !== this.lang && !this.noPhrases && window.SpeechRecognitionPhrase && "phrases" in rec) {
        try { rec.phrases = [new window.SpeechRecognitionPhrase(this.practice, 5.0)]; } catch { this.noPhrases = true; }
      } else if (this.mode !== "teacher" && this.hints.length && !this.noPhrases && window.SpeechRecognitionPhrase && "phrases" in rec) {
        try { rec.phrases = this.hints.map((h) => new window.SpeechRecognitionPhrase(h, 2.0)); } catch { this.noPhrases = true; }
      }
      rec.onresult = (e) => {
        let interim = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const res = e.results[i];
          if (res.isFinal) {
            this.finalText += (this.finalText ? " " : "") + res[0].transcript.trim(); this.conf = res[0].confidence || this.conf;
            this.alts.push(Array.from(res, (a) => a.transcript.trim()).filter(Boolean));
          }
          else interim += res[0].transcript;
        }
        this.interimText = interim; this.lastHeard = performance.now();
        this.cb.onInterim?.((this.finalText + " " + interim).trim());
      };
      rec.onerror = (e) => {
        if (e.error === "phrases-not-supported") { this.noPhrases = true; return; } // restarts without the hint
        if (!["no-speech", "aborted"].includes(e.error)) this.cb.onError?.(`Speech recognition: ${e.error}`);
      };
      rec.onend = () => { if (this.rec === rec) { this.rec = null; if (this.active && this.state === "listening" && !this.muted) setTimeout(() => this.state === "listening" && !this.rec && this.restartRec(), 120); } };
      this.rec = rec;
      try { rec.start(); } catch { /* already started */ }
    }

    restartRec() {
      // Chrome ends continuous recognition after silence; keep the text we have and resume
      const keep = this.finalText, alts = this.alts;
      this.listenRecOnly(); this.finalText = keep; this.alts = alts;
    }
    listenRecOnly() {
      if (!SR) return;
      const prevFinal = this.finalText, started = this.listenStartedAt, nudges = this.nudges, fv = this.firstVoiceAt;
      this.listen(); this.finalText = prevFinal; this.listenStartedAt = started; this.nudges = nudges; this.firstVoiceAt = fv;
    }

    // the whole practice phrase is already in what we heard: no need to wait for more
    heardPractice(said) {
      if (!this.practice) return false;
      const norm = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ß/g, "ss").match(/[a-z]+/g) || [];
      const heard = new Set(norm(said));
      return norm(this.practice).every((w) => heard.has(w));
    }

    // other full-utterance hypotheses: the k-th alternative of every recognised segment
    alternatives(primary) {
      const out = [];
      for (let k = 1; k < 5; k++) {
        if (!this.alts.some((a) => a.length > k)) break;
        const t = [...this.alts.map((a) => a[Math.min(k, a.length - 1)]), this.interimText].join(" ").replace(/\s+/g, " ").trim();
        if (t && t !== primary && !out.includes(t)) out.push(t);
      }
      return out;
    }

    // soft two-note chime: "your turn" (quiet, short, below the voice detector's interest)
    chime() {
      if (!this.ac) return;
      try {
        if (this.ac.state === "suspended") this.ac.resume();
        const t = this.ac.currentTime, o = this.ac.createOscillator(), g = this.ac.createGain();
        o.type = "sine"; o.frequency.setValueAtTime(660, t); o.frequency.setValueAtTime(990, t + 0.07);
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.05, t + 0.015);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.16);
        o.connect(g).connect(this.ac.destination); o.start(t); o.stop(t + 0.17);
      } catch { /* sound is optional */ }
    }

    stopRecognition(abort) {
      const rec = this.rec; this.rec = null;
      if (rec) { try { abort ? rec.abort() : rec.stop(); } catch { /* ignore */ } }
    }

    // ------------------------------------------------------------------ turns
    commitTurn(typedText) {
      const text = (typedText ?? (this.finalText + " " + this.interimText)).replace(/\s+/g, " ").trim();
      if (!text) return;
      const alternatives = typedText ? [] : this.alternatives(text);
      // real timings for the report (voice detector): response time and speaking time
      const timing = typedText || !this.micOk || !this.firstVoiceAt ? {} : {
        wait_ms: Math.max(0, Math.round(this.firstVoiceAt - this.listenStartedAt)),
        speech_ms: Math.max(0, Math.round(this.lastSpeechAt - this.firstVoiceAt)),
      };
      this.stopRecognition(true);
      this.finalText = ""; this.interimText = ""; this.alts = []; this.nudges = 0;
      this.cb.onUserText?.(text, typedText ? null : (this.conf ?? null));
      this.sendTurn(text, typedText ? null : (this.conf ?? null), alternatives, timing);
      this.conf = null;
    }

    async sendTurn(text, confidence, alternatives = [], timing = {}) {
      this.cancelSpeech(); this.streamDone = false;
      this.setState("thinking");
      this.turnStartedAt = performance.now(); this.firstAudioLogged = false;
      const interrupted = this.interruptedFlag; this.interruptedFlag = false;
      this.abort?.abort(); const ctrl = new AbortController(); this.abort = ctrl;
      try {
        const res = await fetch(`/v1/speaking/sessions/${this.o.session.session_id}/turns/stream`, {
          method: "POST", headers: this.o.headers(), signal: ctrl.signal,
          body: JSON.stringify({ text, confidence, interrupted, alternatives, ...timing }),
        });
        if (!res.ok) {
          const d = await res.json().catch(() => ({}));
          if (res.status === 429) {   // usage limit: stop listening, show the message (and the report the server closed with)
            this.stop(); this.setState("paused"); this.cb.onLimit?.(d.detail || {}); return;
          }
          throw new Error(d.detail?.message || d.detail || res.status);
        }
        const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
        while (true) {
          const { value, done } = await reader.read(); if (done) break;
          buf += dec.decode(value, { stream: true }); let i;
          while ((i = buf.indexOf("\n\n")) >= 0) {
            const block = buf.slice(0, i); buf = buf.slice(i + 2);
            const ev = (block.match(/^event: (.*)$/m) || [])[1];
            const data = JSON.parse((block.match(/^data: (.*)$/m) || [])[1] || "{}");
            if (ev === "feedback") this.cb.onFeedback?.(data);
            else if (ev === "sentence") this.enqueue(data.text, false, data.lang);
            else if (ev === "safety") {
              // distress: stop tutoring now. No more listening or speaking, microphone released, no auto-restart.
              this.stop(); this.setState("paused"); this.cb.onSafety?.(data); return;
            }
            else if (ev === "done") {
              // teacher asked the learner to repeat a German phrase: recognise the next turn in German
              this.practice = data.practice || null;
              this.recLang = this.practice ? (data.target_lang || this.targetLang) : this.lang;
              this.cb.onPractice?.(this.practice);
              this.cb.onAiDone?.(data);
              // the chosen duration has passed: the server closed the scene; let the closing line finish, then the report
              if (data.session_ended) { this.ended = data; this.active = false; this.stopRecognition(true); this.whenQuiet(() => this.cb.onEnded?.(data)); }
            }
            else if (ev === "error") throw new Error(data.message);
          }
        }
      } catch (e) {
        if (e.name !== "AbortError") { this.cb.onError?.(e.message); this.listen(); }
      } finally {
        if (this.abort === ctrl) { this.streamDone = true; if (!this.speakingNow && !this.pending && this.state !== "listening") this.listen(true); }
      }
    }

    // ------------------------------------------------------------------ text-to-speech queue
    pickVoice() {
      if (!("speechSynthesis" in window)) return;
      // after an online voice failed, use voices installed on this computer (they need no network)
      const vs = speechSynthesis.getVoices().filter((v) => !this.useLocal || v.localService);
      const best = (L) => vs.find((v) => v.lang === L && /Natural|Online|Google/i.test(v.name))
        || vs.find((v) => v.lang === L) || vs.find((v) => v.lang?.startsWith(L.slice(0, 2))) || null;
      this.voice = best(this.lang);
      this.voiceTarget = best(this.targetLang);
    }

    // "We say <de>Hallo</de>. Now you: <practice>Hallo</practice>" -> English / German / English / German parts
    segments(text) {
      const out = []; const re = /<(de|practice)>([\s\S]*?)<\/\1>/g; let last = 0, m;
      const strip = (s) => s.replace(/<\/?[a-z]+>/gi, "").replace(/^[\s.,;:!?]+/, "").trim();
      const push = (say, lang, slow) => { say = strip(say); if (/[\p{L}\p{N}]/u.test(say)) out.push({ say, lang, slow }); };
      while ((m = re.exec(text))) {
        push(text.slice(last, m.index), this.lang, false);
        push(m[2], this.targetLang, this.mode === "teacher"); // German a bit slower when it is being taught
        last = re.lastIndex;
      }
      push(text.slice(last), this.lang, false);
      return out;
    }

    // Every part goes into the browser's speech queue right away: the engine plays them back to back (and online
    // voices fetch the next part while the current one plays), so there is no pause between English and German
    // and the hand-off to the learner happens the moment the last part ends.
    enqueue(text, isOpening = false, lang = null) {
      // `lang` from the server overrides the scene language (safety guidance is always English)
      const parts = lang ? [{ say: text, lang, slow: false }] : this.segments(text);
      this.cb.onAiSentence?.(text, isOpening);
      if (!("speechSynthesis" in window)) { if (this.streamDone !== false) this.listen(true); return; }
      parts.forEach((p, i) => this.speakPart({ ...p, caption: i === 0 ? text : null }));
    }

    speakPart(item) {
      if (!this.active) return;
      const gen = this.ttsGen;
      if (!this.speakingNow) {                       // don't transcribe our own voice
        this.stopRecognition(true); this.setState("speaking"); this.speakStartedAt = performance.now(); this.anyStarted = false;
      }
      this.speakingNow = true; this.pending++;
      if (gen !== this.queueGen) { this.queueGen = gen; this.queue = []; }
      this.queue.push(item);
      const u = new SpeechSynthesisUtterance(item.say);
      (this.utts ||= []).push(u); if (this.utts.length > 30) this.utts.shift(); // keep a reference: Chromium drops events of collected utterances
      const isTarget = item.lang !== this.lang;
      u.lang = item.lang; const v = isTarget ? this.voiceTarget : this.voice; if (v) u.voice = v;
      u.rate = parseFloat(document.getElementById("rate")?.value || this.rate) * (item.slow ? 0.85 : 1);
      let started = false, finished = false;
      u.onstart = () => {
        if (gen !== this.ttsGen || started) return; started = true; this.anyStarted = true;
        if (item.caption) this.cb.onCaption?.(item.caption);
        if (!this.firstAudioLogged && this.turnStartedAt) {
          this.firstAudioLogged = true; this.cb.onLatency?.(Math.round(performance.now() - this.turnStartedAt));
        }
        // safety net: some browsers never fire onend; never let the conversation freeze
        this.armWatchdog(2500 + (item.say.split(/\s+/).length * 600) / (u.rate || 1));
      };
      u.onboundary = () => { this.boundaryKick = 0.35; };
      u.onerror = (e) => {
        if (gen !== this.ttsGen || finished) return;
        // the voice itself failed (e.g. an online voice without network): say the rest with a local voice
        if (!["interrupted", "canceled"].includes(e?.error) && this.voiceFallback(gen)) return;
        u.onend();
      };
      u.onend = () => {
        if (gen !== this.ttsGen || finished) return; finished = true;
        if (!started) { started = true; if (item.caption) this.cb.onCaption?.(item.caption); }
        const at = this.queue.indexOf(item); if (at >= 0) this.queue.splice(at, 1);
        this.pending = Math.max(0, this.pending - 1);
        if (this.pending) { this.armWatchdog(5000); return; }   // next part should start right away
        this.speechFinished();
      };
      if (this.pending === 1) this.armWatchdog(this.useLocal ? 5000 : 7000); // nothing playing yet: it must start soon
      try { speechSynthesis.resume(); } catch { /* not paused */ }       // Chromium can get stuck "paused"
      speechSynthesis.speak(u);
    }

    // The voice didn't play (error, or nothing started): retry the unspoken parts once with this computer's own
    // voices; if that also fails, tell the learner instead of going silent.
    voiceFallback(gen) {
      if (gen !== this.ttsGen) return false;
      const rest = (this.queue || []).slice();
      if (!this.useLocal && rest.length) {
        this.useLocal = true; this.pickVoice();
        this.cancelSpeech(); this.speakingNow = false;
        rest.forEach((it) => this.speakPart(it));
        return true;
      }
      this.cb.onError?.("Anna's voice could not play. Check that your speakers are on, then reload the page.");
      return false;
    }

    speechFinished() {
      clearTimeout(this.watchdog); this.speakingNow = false;
      if (this.streamDone !== false && this.active) this.listen(true); // your turn, immediately
    }

    armWatchdog(ms, extending = false) {
      clearTimeout(this.watchdog);
      if (!extending) this.watchdogExtends = 0;
      const gen = this.ttsGen;
      this.watchdog = setTimeout(() => {
        if (gen !== this.ttsGen) return;
        // still talking (slow Natural voices pause between words and run past the estimate): never cut the voice
        // off, check again shortly. Only a voice that has really gone silent is skipped.
        if (this.anyStarted && "speechSynthesis" in window && speechSynthesis.speaking && !speechSynthesis.paused
            && (this.watchdogExtends = (this.watchdogExtends || 0) + 1) <= 40) { this.armWatchdog(1000, true); return; }
        if (!this.anyStarted && this.voiceFallback(gen)) return;   // nothing was heard at all: try a local voice
        this.cancelSpeech(); this.speechFinished();
      }, ms);
    }

    cancelSpeech() {
      this.ttsGen++; this.pending = 0; this.speakingNow = false; clearTimeout(this.watchdog);
      if ("speechSynthesis" in window) speechSynthesis.cancel();
    }

    interrupt() {
      this.cancelSpeech();
      this.abort?.abort(); this.streamDone = true;
      this.interruptedFlag = true;
      this.cb.onInterrupted?.();
      this.listen();
    }

    nudge(n) {
      const tips = this.o.session.scenario.tips || [];
      let line;
      if (this.mode === "teacher") {
        line = n === 0 ? "Take your time, there's no rush."
          : this.practice ? `Let's try it together. Listen: <practice>${this.practice}</practice>`
          : `You can ask me, for example: ${tips[Math.floor(Math.random() * tips.length)] || "how do I say thank you?"}`;
      } else {
        line = n === 0 ? "Kein Stress, nimm dir Zeit." : (tips.length ? `Du kannst zum Beispiel sagen: ${tips[Math.floor(Math.random() * tips.length)]}` : "Sag einfach etwas, ich helfe dir.");
      }
      this.cb.onNudge?.(line);
      this.streamDone = true; this.turnStartedAt = null;
      this.enqueue(line);
    }

    typed(text) { if (this.state === "speaking") this.interrupt(); this.commitTurn(text); }
  }

  window.VoiceConversation = VoiceConversation;
})();
