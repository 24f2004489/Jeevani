import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { VoiceIO, browserRecognize } from "../voice.js";

const STATE_LABEL = {
  idle: "Ready to call",
  connecting: "Connecting…",
  speaking: "Jeevani is speaking",
  listening: "Listening…",
  thinking: "Understanding…",
  ended: "Call ended",
};

function Wave({ level, active, color }) {
  const bars = 28;
  return (
    <div className="flex h-12 items-center justify-center gap-[3px]">
      {Array.from({ length: bars }).map((_, i) => {
        const shape = Math.sin((i / bars) * Math.PI);
        const h = active ? Math.max(4, Math.min(48, (level * 900 + 6) * shape * (0.6 + Math.random() * 0.5))) : 4;
        return <span key={i} className={`w-[4px] rounded-full ${color} transition-all duration-75`} style={{ height: h }} />;
      })}
    </div>
  );
}

export default function CallPanel({ patient, language, providers, onUpdate, onEnded }) {
  const [state, setState] = useState("idle");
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

  useEffect(() => { scroller.current?.scrollTo({ top: 1e6, behavior: "smooth" }); }, [msgs, state]);
  useEffect(() => () => { abort.current = true; io.current?.close(); }, []);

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
    const t = await browserRecognize(language?.browser || "en-IN");
    return { text: t || "__silence__" };
  }

  async function run() {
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
      onUpdate && onUpdate(first);
      await speak(first.agent);
      let done = false;
      while (!done && !abort.current) {
        const input = await hear();
        if (abort.current) break;
        setState("thinking");
        const res = input.audio ? await api.turnAudio(callId.current, input.audio) : await api.turnText(callId.current, input.text);
        if (res.heard?.transcript) push({ role: "caller", text: res.heard.transcript, english: res.heard.english });
        onUpdate && onUpdate(res);
        if (res.emergency) setEmergency(true);
        done = res.done;
        await speak(res.agent);
      }
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setState("ended");
      onEnded && onEnded();
    }
  }

  async function hangUp() {
    abort.current = true;
    io.current?.stopPlayback();
    typedResolve.current && typedResolve.current("__silence__");
    if (callId.current) { try { await api.endCall(callId.current); } catch { /* ignore */ } }
    setState("ended");
  }

  const live = !["idle", "ended"].includes(state);
  const color = state === "speaking" ? "bg-clay-500" : state === "listening" ? "bg-leaf-500" : "bg-stone-300";

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-3xl border border-stone-200 bg-white shadow-sm">
      <div className="border-b border-stone-100 bg-gradient-to-br from-leaf-900 to-leaf-700 px-5 py-4 text-white">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-xs uppercase tracking-wider text-leaf-100/80">Weekly check-in · {useSarvam ? "Sarvam voice" : "browser voice"}</div>
            <div className="text-lg font-semibold">{patient.caregiver || "Caregiver"} · {patient.phone || "—"}</div>
            <div className="native text-sm text-leaf-100">{language?.native} {language && !language.native_tts && useSarvam ? "· approximate voice" : ""}</div>
          </div>
          <div className="text-right">
            <div className="text-sm font-medium">{STATE_LABEL[state]}</div>
          </div>
        </div>
        <div className="mt-2"><Wave level={level} active={state === "listening" || state === "speaking"} color={state === "speaking" ? "bg-clay-400" : "bg-white/90"} /></div>
      </div>

      {emergency && (
        <div className="bg-red-600 px-5 py-3 text-sm font-semibold text-white">
          ⚠ Emergency words detected — family told to go to the nearest hospital / call 108 or 112. Red flag raised for the doctor.
        </div>
      )}

      <div ref={scroller} className="flex-1 space-y-3 overflow-y-auto px-5 py-4" style={{ minHeight: 320, maxHeight: 520 }}>
        {msgs.length === 0 && state === "idle" && (
          <div className="flex h-full flex-col items-center justify-center py-10 text-center text-stone-500">
            <p className="max-w-sm text-sm">
              Press call. Jeevani greets the family in <b>{language?.name}</b>, asks for consent, then asks one short
              question at a time. Just speak — no buttons, no typing.
            </p>
          </div>
        )}
        {msgs.map((m) => (
          <div key={m.key} className={`chip-in flex ${m.role === "agent" ? "justify-start" : "justify-end"}`}>
            <div className={`max-w-[85%] rounded-2xl px-4 py-2.5 ${m.role === "agent" ? "rounded-tl-sm bg-stone-100" : "rounded-tr-sm bg-leaf-600 text-white"}`}>
              <div className="native text-[15px] leading-snug">{m.text}</div>
              {m.english && m.english !== m.text && (
                <div className={`mt-1 text-xs ${m.role === "agent" ? "text-stone-500" : "text-leaf-100"}`}>{m.english}</div>
              )}
            </div>
          </div>
        ))}
        {state === "thinking" && (
          <div className="flex justify-start"><div className="rounded-2xl bg-stone-100 px-4 py-3 text-stone-500">
            <span className="dot">●</span> <span className="dot">●</span> <span className="dot">●</span></div></div>
        )}
      </div>

      {error && <div className="mx-5 mb-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

      <div className="border-t border-stone-100 px-5 py-4">
        {typing && live && state === "listening" && (
          <form className="mb-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (draft.trim()) { typedResolve.current?.(draft.trim()); setDraft(""); } }}>
            <input autoFocus value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Type what the caregiver says…"
              className="native flex-1 rounded-lg border border-stone-300 px-3 py-2 text-sm" />
            <button className="rounded-lg bg-stone-800 px-3 text-sm text-white">Send</button>
          </form>
        )}
        <div className="flex items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-xs text-stone-400">
            <input type="checkbox" checked={typing} onChange={(e) => setTyping(e.target.checked)} disabled={live} />
            staff test mode (type instead of speak)
          </label>
          {!live ? (
            <button onClick={run} className="relative flex items-center gap-2 rounded-full bg-leaf-600 px-6 py-3 font-semibold text-white shadow-lg shadow-leaf-600/30 hover:bg-leaf-700">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor"><path d="M6.6 10.8a15.1 15.1 0 006.6 6.6l2.2-2.2a1 1 0 011-.25 11.4 11.4 0 003.6.57 1 1 0 011 1V20a1 1 0 01-1 1A17 17 0 013 4a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.45.57 3.57a1 1 0 01-.25 1z" /></svg>
              {state === "ended" ? "Call again" : "Start check-in call"}
            </button>
          ) : (
            <div className="flex items-center gap-3">
              <span className={`relative inline-flex h-3 w-3 ${state === "listening" ? "text-leaf-500 pulse-ring" : ""}`}>
                <span className={`relative h-3 w-3 rounded-full ${color}`} />
              </span>
              <button onClick={hangUp} className="rounded-full bg-red-600 px-6 py-3 font-semibold text-white hover:bg-red-700">End call</button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
