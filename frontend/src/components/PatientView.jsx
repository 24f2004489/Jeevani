import React, { useCallback, useEffect, useState } from "react";
import { api, fmtDate } from "../api.js";
import CallPanel from "./CallPanel.jsx";
import Differential, { PhenoChip } from "./Differential.jsx";

export default function PatientView({ id, config }) {
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [diff, setDiff] = useState(null);
  const [why, setWhy] = useState(null);
  const [fresh, setFresh] = useState(new Set());
  const [liveObs, setLiveObs] = useState([]);

  const [phone, setPhone] = useState(null);
  const load = useCallback(() => api.patient(id).then((d) => { setLoadError(null); setData(d); setDiff(d.differential); setLiveObs([]); })
    .catch((e) => { setData(null); setLoadError(e.message); }), [id]);
  useEffect(() => { load(); }, [load]);
  // while a real phone call runs, refresh findings and differential every few seconds
  const finished = (s) => ["closed", "failed", "no-answer", "declined", "emergency"].includes(s);
  useEffect(() => {
    if (!phone?.call_id || finished(phone.status)) return;
    const t = setInterval(async () => {
      try {
        const r = await api.syncCall(phone.call_id);
        setPhone((p) => ({ ...p, ...r }));
        if (finished(r.status)) {
          if (r.new_observations?.length) setFresh(new Set(r.new_observations.map((o) => o.id)));
          load();
        }
      } catch { /* keep polling */ }
    }, 5000);
    const stop = setTimeout(() => clearInterval(t), 10 * 60 * 1000);
    return () => { clearInterval(t); clearTimeout(stop); };
  }, [phone?.call_id, phone?.status, load]);
  const callPhone = async () => {
    setPhone({ status: "dialling" });
    try { setPhone({ ...(await api.phoneCall(id)) }); } catch (e) { setPhone({ error: e.message }); }
  };

  if (!data) return <div className="patient-page"><div className="list-state">{loadError ? `Could not load patient. ${loadError}` : "Loading patient…"}</div></div>;
  const p = data.patient;
  const language = config?.languages.find((l) => l.code === p.language);
  const allObs = [...data.observations, ...liveObs];

  const onUpdate = (res) => {
    if (res.differential) setDiff(res.differential);
    setWhy(res.why || null);
    if (res.new_observations?.length) {
      setLiveObs((xs) => [...xs, ...res.new_observations]);
      setFresh(new Set(res.new_observations.map((o) => o.id)));
    }
  };

  // group history by call date
  const byDay = {};
  data.observations.forEach((o) => { (byDay[fmtDate(o.ts)] ||= []).push(o); });

  return (
    <div className="patient-page">
      <div className="patient-actions">
        <div>
          <a href="#/" className="quiet-link">← All patients</a>
          <h1>{p.name}</h1>
          <div className="patient-meta">
            {[p.age, p.sex, p.clinic].filter(Boolean).join(" · ")} · speaks <span className="native">{language?.name} ({language?.native})</span>
          </div>
          {p.notes && <div className="patient-notes">{p.notes}</div>}
        </div>
        <div className="patient-links">
          {config?.providers?.phone && (
            <button onClick={callPhone} className="quiet-button">
              Call {p.phone} (real phone)
            </button>
          )}
          <a href={`#/patient/${p.id}/brief`} className="quiet-button">
            Doctor brief →
          </a>
        </div>
      </div>
      {phone && (
        <div className={`phone-status ${phone.error ? "has-error" : ""}`}>
          {phone.error ? `Phone call failed: ${phone.error}` : (
            <div>
              <div className="font-semibold">
                Real phone call · {phone.status}
                {!finished(phone.status) && " — findings appear here when the call ends."}
              </div>
              {phone.questions?.length > 0 && (
                <div className="mt-1">Planned questions (highest information gain):{" "}
                  {phone.questions.map((q) => <span key={q.hpo} className="native mr-2">“{q.native}” <span className="text-stone-400">({q.label}, {q.gain_bits} bits)</span></span>)}
                </div>
              )}
              {phone.summary && <div className="mt-1">{phone.summary}</div>}
            </div>
          )}
        </div>
      )}

      {data.flags.filter((f) => f.kind === "emergency" && !f.resolved).map((f) => (
        <div key={f.id} className="emergency-flag">
          <span><b>Emergency reported</b> on {fmtDate(f.ts)}: {f.detail}</span>
          <button onClick={() => api.resolveFlag(f.id).then(load)} className="quiet-button">Mark reviewed</button>
        </div>
      ))}

      <div className="patient-workspace">
        <CallPanel patient={p} language={language} providers={config?.providers} onUpdate={onUpdate} onEnded={() => {}} />
        <Differential diff={diff} why={why} observations={allObs} freshIds={fresh} nDiseases={diff?.n_diseases || config?.kb.diseases} />
      </div>

      <section className="history-section">
        <h2>Check-in history</h2>
        <div className="history-list">
          {Object.entries(byDay).reverse().map(([day, items]) => (
            <div key={day} className="history-row">
              <div className="history-date">{day}</div>
              <div className="history-chips">
                {items.map((o) => <PhenoChip key={o.id} o={o} />)}
              </div>
            </div>
          ))}
          {data.observations.length === 0 && <div className="empty-note">No check-ins yet. Start the first call above.</div>}
        </div>
      </section>
    </div>
  );
}
