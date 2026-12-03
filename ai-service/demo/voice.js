/* LeapTutor voice conversation engine ("voice orb").
 *
 * Feels like talking, not like pressing buttons:
 *  - hands-free: the mic stays open, an on-device voice activity detector (VAD) decides when you start/stop
 *  - fast endpointing: your turn is sent ~0.8 s after you stop (1.1 s for beginners), not after a long silence timeout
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
    listening: { a: "#456bfa", b: "#38c6f4", label: "Listening… just talk" },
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
     *         onAiSentence, onAiDone, onLatency, onError, onNudge} }
     */
    constructor(opts) {
      this.o = opts; this.cb = opts.callbacks || {};
      this.lang = opts.session.scenario.speech_lang || "de-DE";
      this.orb = new Orb(opts.canvas);
      this.state = "idle"; this.active = false; this.muted = false;
      this.queue = []; this.speakingNow = false; this.streamDone = true; this.abort = null;
      this.finalText = ""; this.interimText = ""; this.lastHeard = 0; this.lastSpeechAt = 0;
      this.nudges = 0; this.interruptedFlag = false; this.bargeEnabled = true;
      // beginners get more time to think mid-sentence
      const beginner = /A1|A2/.test(opts.session.scenario.level || "");
      this.endpointMs = beginner ? 1100 : 800;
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
      if ("speechSynthesis" in window) speechSynthesis.cancel();
      this.queue = []; this.orb.setState("idle"); this.orb.stop();
      this.stream?.getTracks().forEach((t) => t.stop()); this.ac?.close().catch(() => {});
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
        this.orb.setLevel(Math.min(1, (r / (thr * 4))));
        this.orb.setState(this.voiceFrames > 3 ? "hearing" : "listening");
      } else this.orb.setLevel(0);

      // barge-in: ~250 ms of clear voice over the AI
      if (speakingAI && this.bargeEnabled && this.voiceFrames >= 8) { this.voiceFrames = 0; this.interrupt(); return; }

      if (this.state === "listening") {
        const haveText = (this.finalText + this.interimText).trim().length > 0;
        const quietFor = now - Math.max(this.lastSpeechAt, this.lastHeard);
        // endpoint: we have words, the VAD says silence and recognition stopped updating
        if (haveText && quietFor > this.endpointMs) { this.commitTurn(); return; }
        // teacher-like nudges when the learner stays silent
        if (!haveText && now - this.listenStartedAt > 9000 && this.nudges === 0) { this.nudges = 1; this.nudge(0); }
        else if (!haveText && now - this.listenStartedAt > 22000 && this.nudges === 1) { this.nudges = 2; this.nudge(1); }
      }
    }

    // ------------------------------------------------------------------ speech recognition
    listen() {
      if (!this.active) return;
      this.finalText = ""; this.interimText = ""; this.listenStartedAt = performance.now(); this.lastHeard = 0;
      this.setState("listening");
      if (!SR || this.muted) return;
      this.stopRecognition(true);
      const rec = new SR();
      rec.lang = this.lang; rec.continuous = true; rec.interimResults = true; rec.maxAlternatives = 1;
      rec.onresult = (e) => {
        let interim = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const res = e.results[i];
          if (res.isFinal) { this.finalText += (this.finalText ? " " : "") + res[0].transcript.trim(); this.conf = res[0].confidence || this.conf; }
          else interim += res[0].transcript;
        }
        this.interimText = interim; this.lastHeard = performance.now();
        this.cb.onInterim?.((this.finalText + " " + interim).trim());
      };
      rec.onerror = (e) => { if (!["no-speech", "aborted"].includes(e.error)) this.cb.onError?.(`Speech recognition: ${e.error}`); };
      rec.onend = () => { if (this.rec === rec) { this.rec = null; if (this.active && this.state === "listening" && !this.muted) setTimeout(() => this.state === "listening" && !this.rec && this.restartRec(), 120); } };
      this.rec = rec;
      try { rec.start(); } catch { /* already started */ }
    }

    restartRec() {
      // Chrome ends continuous recognition after silence; keep the text we have and resume
      const keep = this.finalText;
      this.listenRecOnly(); this.finalText = keep;
    }
    listenRecOnly() {
      if (!SR) return;
      const prevFinal = this.finalText, started = this.listenStartedAt, nudges = this.nudges;
      this.listen(); this.finalText = prevFinal; this.listenStartedAt = started; this.nudges = nudges;
    }

    stopRecognition(abort) {
      const rec = this.rec; this.rec = null;
      if (rec) { try { abort ? rec.abort() : rec.stop(); } catch { /* ignore */ } }
    }

    // ------------------------------------------------------------------ turns
    commitTurn(typedText) {
      const text = (typedText ?? (this.finalText + " " + this.interimText)).replace(/\s+/g, " ").trim();
      if (!text) return;
      this.stopRecognition(true);
      this.finalText = ""; this.interimText = ""; this.nudges = 0;
      this.cb.onUserText?.(text, typedText ? null : (this.conf ?? null));
      this.sendTurn(text, typedText ? null : (this.conf ?? null));
      this.conf = null;
    }

    async sendTurn(text, confidence) {
      if ("speechSynthesis" in window) speechSynthesis.cancel();
      this.queue = []; this.streamDone = false;
      this.setState("thinking");
      this.turnStartedAt = performance.now(); this.firstAudioLogged = false;
      const interrupted = this.interruptedFlag; this.interruptedFlag = false;
      this.abort?.abort(); const ctrl = new AbortController(); this.abort = ctrl;
      try {
        const res = await fetch(`/v1/speaking/sessions/${this.o.session.session_id}/turns/stream`, {
          method: "POST", headers: this.o.headers(), signal: ctrl.signal,
          body: JSON.stringify({ text, confidence, interrupted }),
        });
        if (!res.ok) { const d = await res.json().catch(() => ({})); throw new Error(d.detail || res.status); }
        const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
        while (true) {
          const { value, done } = await reader.read(); if (done) break;
          buf += dec.decode(value, { stream: true }); let i;
          while ((i = buf.indexOf("\n\n")) >= 0) {
            const block = buf.slice(0, i); buf = buf.slice(i + 2);
            const ev = (block.match(/^event: (.*)$/m) || [])[1];
            const data = JSON.parse((block.match(/^data: (.*)$/m) || [])[1] || "{}");
            if (ev === "feedback") this.cb.onFeedback?.(data);
            else if (ev === "sentence") this.enqueue(data.text);
            else if (ev === "done") { this.cb.onAiDone?.(data); }
            else if (ev === "error") throw new Error(data.message);
          }
        }
      } catch (e) {
        if (e.name !== "AbortError") { this.cb.onError?.(e.message); this.listen(); }
      } finally {
        if (this.abort === ctrl) { this.streamDone = true; if (!this.speakingNow && !this.queue.length && this.state !== "listening") this.listen(); }
      }
    }

    // ------------------------------------------------------------------ text-to-speech queue
    pickVoice() {
      if (!("speechSynthesis" in window)) return;
      const vs = speechSynthesis.getVoices(); const L = this.lang;
      this.voice = vs.find((v) => v.lang === L && /Natural|Online|Google/i.test(v.name))
        || vs.find((v) => v.lang === L) || vs.find((v) => v.lang?.startsWith(L.slice(0, 2))) || null;
    }

    enqueue(text, isOpening = false) {
      this.queue.push(text);
      this.cb.onAiSentence?.(text, isOpening);
      if (!this.speakingNow) this.speakNext();
    }

    speakNext() {
      if (!this.active) return;
      const text = this.queue.shift();
      if (!text) {
        this.speakingNow = false;
        if (this.streamDone !== false) this.listen();
        return;
      }
      if (!("speechSynthesis" in window)) { this.speakingNow = false; this.listen(); return; }
      this.speakingNow = true; this.setState("speaking");
      this.stopRecognition(true); // don't transcribe our own voice
      const u = new SpeechSynthesisUtterance(text);
      u.lang = this.lang; if (this.voice) u.voice = this.voice;
      u.rate = parseFloat(document.getElementById("rate")?.value || this.rate);
      u.onstart = () => {
        if (started) return; started = true;
        this.cb.onCaption?.(text);
        if (!this.firstAudioLogged && this.turnStartedAt) {
          this.firstAudioLogged = true; this.cb.onLatency?.(Math.round(performance.now() - this.turnStartedAt));
        }
      };
      u.onboundary = () => { this.boundaryKick = 0.35; };
      // Safety net: some browsers occasionally never fire onend (or have no voice installed).
      // Never let the conversation freeze: move on after the expected duration + margin.
      const expected = 1500 + (text.split(/\s+/).length * 430) / (u.rate || 1);
      let finished = false;
      const next = () => {
        if (finished) return; finished = true; clearTimeout(guard);
        if (!started) u.onstart(); // no voice available: still show the caption + latency
        if (this.speakingNow && this.currentUtterance === u) this.speakNext();
      };
      let started = false;
      const guard = setTimeout(next, expected);
      u.onend = next; u.onerror = next;
      this.currentUtterance = u;
      speechSynthesis.speak(u);
    }

    interrupt() {
      this.currentUtterance = null;
      if ("speechSynthesis" in window) speechSynthesis.cancel();
      this.abort?.abort(); this.queue = []; this.speakingNow = false; this.streamDone = true;
      this.interruptedFlag = true;
      this.cb.onInterrupted?.();
      this.listen();
    }

    nudge(n) {
      const tips = this.o.session.scenario.tips || [];
      const line = n === 0 ? "Kein Stress, nimm dir Zeit." : (tips.length ? `Du kannst zum Beispiel sagen: ${tips[Math.floor(Math.random() * tips.length)]}` : "Sag einfach etwas, ich helfe dir.");
      this.cb.onNudge?.(line);
      this.streamDone = true; this.turnStartedAt = null;
      this.enqueue(line);
    }

    typed(text) { if (this.state === "speaking") this.interrupt(); this.commitTurn(text); }
  }

  window.VoiceConversation = VoiceConversation;
})();
