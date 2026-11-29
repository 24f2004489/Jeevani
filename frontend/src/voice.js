// Hands-free voice loop: microphone capture with voice-activity detection, WAV encoding,
// agent playback with barge-in, and browser speech fallbacks when no API keys are set.

const TARGET_RATE = 16000;

export class VoiceIO {
  constructor() {
    this.ctx = null;
    this.stream = null;
    this.analyser = null;
    this.level = 0;
    this.onLevel = null;
    this._buf = null;
    this._capturing = false;
    this._audio = null;
  }

  async init(mic = true) {
    if (this.ctx || !mic) return;
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 1024;
    src.connect(this.analyser);
    const proc = this.ctx.createScriptProcessor(4096, 1, 1);
    proc.onaudioprocess = (e) => {
      if (this._capturing) this._buf.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    };
    src.connect(proc);
    proc.connect(this.ctx.destination); // required for Chrome to run the processor (outputs silence)
    const data = new Float32Array(this.analyser.fftSize);
    const tick = () => {
      if (!this.analyser) return;
      this.analyser.getFloatTimeDomainData(data);
      let s = 0;
      for (let i = 0; i < data.length; i++) s += data[i] * data[i];
      this.level = Math.sqrt(s / data.length);
      this.onLevel && this.onLevel(this.level);
      requestAnimationFrame(tick);
    };
    tick();
  }

  close() {
    this.stopPlayback();
    this.stream && this.stream.getTracks().forEach((t) => t.stop());
    this.ctx && this.ctx.close();
    this.ctx = this.stream = this.analyser = null;
  }

  // Record one utterance. Resolves a WAV Blob, or null if the caller stayed silent.
  listen({ threshold = 0.022, endSilenceMs = 1300, noSpeechMs = 9000, maxMs = 25000, abort } = {}) {
    return new Promise((resolve) => {
      this._buf = [];
      this._capturing = true;
      const start = performance.now();
      let speechAt = null, lastVoice = null, loud = 0;
      const timer = setInterval(() => {
        const now = performance.now();
        if (abort && abort.current) return finish(false);
        if (this.level > threshold) {
          loud += 50;
          if (loud >= 150 && !speechAt) speechAt = now;
          lastVoice = now;
        } else loud = 0;
        if (!speechAt && now - start > noSpeechMs) return finish(false);
        if (speechAt && now - lastVoice > endSilenceMs) return finish(true);
        if (now - start > maxMs) return finish(!!speechAt);
      }, 50);
      const finish = (ok) => {
        clearInterval(timer);
        this._capturing = false;
        resolve(ok ? encodeWav(this._buf, this.ctx.sampleRate) : null);
      };
    });
  }

  // Play agent speech; resolves {interrupted} — the caller can talk over the agent (barge-in).
  play({ audio, text, lang, bargeIn = true }) {
    this.stopPlayback();
    return new Promise((resolve) => {
      let done = false, loud = 0, watcher = null;
      const end = (interrupted) => {
        if (done) return;
        done = true;
        clearInterval(watcher);
        resolve({ interrupted });
      };
      if (audio) {
        const a = new Audio(`data:audio/wav;base64,${audio}`);
        this._audio = a;
        a.onended = () => end(false);
        a.onerror = () => end(false);
        a.play().catch(() => end(false));
      } else if (text && "speechSynthesis" in window) {
        const u = new SpeechSynthesisUtterance(text);
        u.lang = lang || "en-IN";
        const v = speechSynthesis.getVoices().find((x) => x.lang === u.lang || x.lang.startsWith(u.lang.split("-")[0]));
        if (v) u.voice = v;
        u.rate = 0.95;
        u.onend = () => end(false);
        u.onerror = () => end(false);
        speechSynthesis.speak(u);
        this._audio = { pause: () => speechSynthesis.cancel() };
      } else {
        return end(false);
      }
      if (bargeIn) {
        const t0 = performance.now();
        watcher = setInterval(() => {
          if (performance.now() - t0 < 700) return; // ignore the first echo burst
          loud = this.level > 0.09 ? loud + 50 : 0;
          if (loud >= 350) {
            this.stopPlayback();
            end(true);
          }
        }, 50);
      }
    });
  }

  stopPlayback() {
    if (this._audio) {
      try { this._audio.pause(); } catch { /* ignore */ }
      this._audio = null;
    }
  }
}

// Browser speech recognition (no-key mode).
export function browserRecognize(lang, { noSpeechMs = 9000 } = {}) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return Promise.reject(new Error("This browser has no speech recognition. Use Chrome, or set SARVAM_API_KEY."));
  return new Promise((resolve, reject) => {
    const r = new SR();
    r.lang = lang;
    r.interimResults = false;
    r.maxAlternatives = 1;
    let result = null;
    let failure = null;
    const t = setTimeout(() => r.abort(), noSpeechMs + 15000);
    r.onresult = (e) => {
      const alternative = e.results[0][0];
      result = { transcript: alternative.transcript, confidence: Number.isFinite(alternative.confidence) ? alternative.confidence : null };
    };
    r.onerror = (e) => {
      if (!['no-speech', 'aborted'].includes(e.error)) failure = new Error(`Speech recognition failed: ${e.error || "unknown error"}`);
    };
    r.onend = () => {
      clearTimeout(t);
      if (failure) reject(failure);
      else resolve(result);
    };
    r.start();
  });
}

export async function endCallAfterVoiceError(endCall, callId) {
  if (!callId) return;
  try { await endCall(callId); } catch { /* the session is already unavailable */ }
}

function answerIntent(text) {
  const value = (text || "").trim().toLowerCase();
  if (["അതെ", "ഉണ്ട്", "ശരി"].includes(value) || /^(yes|yeah|yep|haan|han)\b/i.test(value)) return "yes";
  if (["ഇല്ല", "അല്ല"].includes(value) || /^(no|nope|nahi)\b/i.test(value)) return "no";
  return null;
}

export async function confirmLowConfidence(result, language, speak, listen, threshold = 0.65) {
  if (!result?.transcript) return "__silence__";
  if (!Number.isFinite(result.confidence) || result.confidence >= threshold) return result.transcript;

  const prompt = language === "ml-IN"
    ? `ഞാൻ കേട്ടത്: ${result.transcript}. ശരിയാണെങ്കിൽ അതെ എന്ന് പറയൂ. അല്ലെങ്കിൽ വീണ്ടും പറയൂ.`
    : `I heard: ${result.transcript}. If that is right, say yes. Otherwise, say it again.`;
  await speak(prompt);
  const confirmation = await listen();
  if (answerIntent(confirmation?.transcript) === "yes") return result.transcript;
  if (answerIntent(confirmation?.transcript) !== "no") return "__silence__";

  await speak(language === "ml-IN" ? "ശരി. ദയവായി വീണ്ടും പറയൂ." : "Okay. Please say it again.");
  const replacement = await listen();
  return replacement?.transcript || "__silence__";
}

function encodeWav(chunks, rate) {
  let len = 0;
  for (const c of chunks) len += c.length;
  const pcm = new Float32Array(len);
  let o = 0;
  for (const c of chunks) { pcm.set(c, o); o += c.length; }
  // downsample to 16 kHz
  const ratio = rate / TARGET_RATE;
  const outLen = Math.floor(pcm.length / ratio);
  const out = new Int16Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const s0 = Math.floor(i * ratio), s1 = Math.min(pcm.length, Math.floor((i + 1) * ratio));
    let acc = 0;
    for (let j = s0; j < s1; j++) acc += pcm[j];
    const v = Math.max(-1, Math.min(1, acc / Math.max(1, s1 - s0)));
    out[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
  }
  const buf = new ArrayBuffer(44 + out.length * 2);
  const dv = new DataView(buf);
  const w = (p, s) => { for (let i = 0; i < s.length; i++) dv.setUint8(p + i, s.charCodeAt(i)); };
  w(0, "RIFF"); dv.setUint32(4, 36 + out.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
  dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
  dv.setUint32(24, TARGET_RATE, true); dv.setUint32(28, TARGET_RATE * 2, true);
  dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); w(36, "data"); dv.setUint32(40, out.length * 2, true);
  new Int16Array(buf, 44).set(out);
  return new Blob([buf], { type: "audio/wav" });
}
