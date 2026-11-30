import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { confirmLowConfidence, endCallAfterVoiceError, VoiceIO, browserRecognize } from "../voice.js";

const STATE_LABEL = {
  idle: "Ready",
  connecting: "Connecting…",
  speaking: "Speaking",
  listening: "Listening",
  thinking: "Thinking",
  ended: "Call ended",
};

const START_CALL = {
  "ml-IN": "കോൾ ആരംഭിക്കുക",
  "hi-IN": "कॉल शुरू करें",
  "ta-IN": "அழைப்பைத் தொடங்குங்கள்",
};
const IDLE_TEXT = {
  "ml-IN": "ആരോഗ്യ വിവരങ്ങൾ പങ്കുവെക്കാനുള്ള കോൾ ആരംഭിക്കുക.",
  "hi-IN": "स्वास्थ्य की जानकारी साझा करने के लिए कॉल शुरू करें।",
  "ta-IN": "உடல்நலத் தகவலைப் பகிர அழைப்பைத் தொடங்குங்கள்.",
};

function Wave({ level, active, speaking, language }) {
  const bars = 19;
  const signal = Math.max(0, Math.min(1, Number(level) || 0));
  return (
    <div className="voice-meter" aria-label={`${language?.native || "Voice"} · ${Math.round(signal * 100)}% input level`}>
      <div className={`voice-bars ${active ? "is-active" : ""} ${speaking ? "is-speaking" : ""}`} aria-hidden="true">
        {Array.from({ length: bars }).map((_, i) => {
          const shape = 0.18 + Math.abs(Math.sin((i / (bars - 1)) * Math.PI)) * 0.82;
          return <span key={i} style={{ height: `${Math.max(4, signal * shape * 34)}px`, "--bar-index": i }} />;
        })}
      </div>
      <span className="voice-meter-static">Level {Math.round(signal * 100)}%</span>
    </div>
  );
}

export default function CallPanel({ patient, language, providers, onUpdate, onEnded, onCallActiveChange }) {
  const [state, setState] = useState("idle");
  const [phase, setPhase] = useState("idle");
  const [msgs, setMsgs] = useState([]);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState(null);
  const [emergency, setEmergency] = useState(false);
  const [typing, setTyping] = useState(false);
  const [draft, setDraft] = useState("");
  const io = useRef(null);
  const abort = useRef(false);
  const callId = useRef(null);
  const typedResolve = useRef(null);
  const scroller = useRef(null);
  const useSarvam = providers?.sarvam;

  useEffect(() => { scroller.current?.scrollTo({ top: 1e6 }); }, [msgs, state]);
  useEffect(() => () => { abort.current = true; io.current?.close(); onCallActiveChange?.(false); }, [onCallActiveChange]);

  const push = (m) => setMsgs((xs) => [...xs, { ...m, key: Math.random() }]);

  async function speak(agent) {
    push({ role: "agent", text: agent.text, english: agent.english, approx: agent.approximate_voice });
    setState("speaking");
    return io.current.play({ audio: agent.audio, text: agent.text, lang: agent.browser_lang });
  }

  async function hear() {
    setState("listening");
    if (typing) {
      return new Promise((res) => { typedResolve.current = res; }).then((t) => ({ text: t }));
    }
    if (useSarvam) {
      const blob = await io.current.listen({ abort });
      return blob ? { audio: blob } : { text: "__silence__" };
    }
    const browserLang = language?.browser || "en-IN";
    const listen = async () => {
      setState("listening");
      return browserRecognize(browserLang);
    };
    const result = await listen();
    const text = await confirmLowConfidence(result, language?.code, async (prompt) =>
      speak({ text: prompt, english: prompt, browser_lang: browserLang }), listen);
    return { text };
  }

  async function run() {
    onCallActiveChange?.(true);
    setError(null);
    setEmergency(false);
    setMsgs([]);
    abort.current = false;
    setState("connecting");
    try {
      if (!io.current) io.current = new VoiceIO();
      await io.current.init(!typing && useSarvam);
      io.current.onLevel = (l) => setLevel(l);
      const first = await api.startCall(patient.id);
      callId.current = first.call_id;
      setPhase(first.phase);
      onUpdate && onUpdate(first);
      await speak(first.agent);
      let done = false;
      while (!done && !abort.current) {
        const input = await hear();
        if (abort.current) break;
        setState("thinking");
        const res = input.audio ? await api.turnAudio(callId.current, input.audio) : await api.turnText(callId.current, input.text);
        setPhase(res.phase);
        if (res.heard?.transcript) push({ role: "caller", text: res.heard.transcript, english: res.heard.english });
        onUpdate && onUpdate(res);
        if (res.emergency) setEmergency(true);
        done = res.done;
        await speak(res.agent);
      }
    } catch (e) {
      setError(e.message || String(e));
      await endCallAfterVoiceError(api.endCall, callId.current);
    } finally {
      setState("ended");
      onCallActiveChange?.(false);
      onEnded && onEnded();
    }
  }

  async function hangUp() {
    abort.current = true;
    onCallActiveChange?.(false);
    io.current?.stopPlayback();
    typedResolve.current && typedResolve.current("__silence__");
    if (callId.current) { try { await api.endCall(callId.current); } catch { /* ignore */ } }
    setState("ended");
  }

  const live = !["idle", "ended"].includes(state);
  const latestAgent = [...msgs].reverse().find((m) => m.role === "agent");
  const latestCaller = [...msgs].reverse().find((m) => m.role === "caller");
  const isSpeaking = state === "speaking";
  const isListening = state === "listening";
  const answerLabel = START_CALL[language?.code] || "Start the call";
  const isReadback = phase === "readback";
  const readbackText = latestAgent?.text
    ?.replace(/^Let me check that I understood\.\s*/i, "")
    ?.replace(/^ഞാൻ ശരിയായി മനസ്സിലാക്കിയോ എന്ന് നോക്കട്ടെ\.\s*/u, "")
    ?.replace(/\s+Is that right\?\s*$/i, "")
    ?.replace(/\s+ശരിയാണോ\??\s*$/u, "");
  const readbackLines = isReadback && readbackText
    ? readbackText.split(/(?<=\.)\s+(?=(?:There was|Report values:))/i).filter(Boolean)
    : [];
  const readbackConfirmation = latestAgent?.text?.includes("ശരിയാണോ") ? "ശരിയാണോ?" : "Is that right?";

  return (
    <section className="call-stage" aria-label="Voice check-in">
      <div className="call-heading">
        <div className="call-person">
          <h2>{patient.name}</h2>
          <span className="language-chip native">{language?.native || language?.name || patient.language}</span>
        </div>
        <p className="call-context">{[patient.age, patient.sex].filter(Boolean).join(" · ")}</p>
      </div>

      {emergency && (
        <div className="emergency-notice" role="alert">
          Take {patient.name} to the nearest hospital now. Call 108.
        </div>
      )}

      <div ref={scroller} className="call-content" aria-live="polite">
        <p className={`call-status ${emergency ? "is-emergency" : ""}`}>{STATE_LABEL[state]}</p>
        <div className={`call-question native ${isReadback ? "is-readback" : ""}`}>
          {isReadback ? (
            <>
              <ul className="call-readback-list">{readbackLines.map((line, i) => <li key={i}>{line}</li>)}</ul>
              <span className={`call-confirmation ${readbackConfirmation === "ശരിയാണോ?" ? "native" : ""}`}>{readbackConfirmation}</span>
            </>
          ) : latestAgent?.text || (state === "idle" ? IDLE_TEXT[language?.code] || `Start a check-in call with ${patient.name}.` : "")}
          {!isReadback && latestAgent?.english && latestAgent.english !== latestAgent.text && (
            <span className="call-translation">{latestAgent.english}</span>
          )}
        </div>
        <div className="call-caption native" aria-live="polite">
          <span className="caption-label">{latestCaller ? "You said" : "Your words"}</span>
          <span>{latestCaller?.text || "Your words will appear here as the call continues."}</span>
        </div>
        {state === "thinking" && <div className="thinking-dots" aria-label="Thinking"><i /><i /><i /></div>}
      </div>

      {error && (
        <div className="call-error" role="status">
          <span>Voice unavailable. {error}</span>
          <a href="#type-mode">Type instead</a>
        </div>
      )}

      <div className="call-controls">
        <div className={`voice-pill ${!live && !error ? "is-idle" : ""} ${error ? "has-error" : ""} ${state === "thinking" && !error ? "is-thinking" : ""}`}>
          {live ? (
            <>
              {state === "thinking" ? <div className="pill-thinking" aria-label="Thinking"><i /><i /><i /></div> :
                <Wave level={level} active={isSpeaking || (isListening && level > 0)} speaking={isSpeaking} language={language} />}
              <span className="pill-state">{isListening ? "Listening" : isSpeaking ? "Speaking" : state === "connecting" ? "Connecting" : ""}</span>
              <button type="button" onClick={hangUp} className="pill-end">End call</button>
            </>
          ) : error ? (
            <span className="pill-error-label">Voice unavailable</span>
          ) : (
            <button type="button" onClick={run} className="pill-answer">{answerLabel}</button>
          )}
        </div>
        <label id="type-mode" className="type-mode">
          <input type="checkbox" checked={typing} onChange={(e) => setTyping(e.target.checked)} disabled={live} />
          Type instead
        </label>
        {typing && live && state === "listening" && (
          <form className="typing-form" onSubmit={(e) => { e.preventDefault(); if (draft.trim()) { typedResolve.current?.(draft.trim()); setDraft(""); } }}>
            <input autoFocus value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Type what the caregiver says…"
              className="native" aria-label="Type what the caregiver says" />
            <button type="submit">Send</button>
          </form>
        )}
      </div>
    </section>
  );
}
