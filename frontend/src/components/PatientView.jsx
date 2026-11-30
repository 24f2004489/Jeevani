import React, { useCallback, useEffect, useState } from "react";
import { api, fmtDate } from "../api.js";
import CallPanel from "./CallPanel.jsx";
import Differential, { PhenoChip } from "./Differential.jsx";

export default function PatientView({ id, config, onCallActiveChange }) {
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [diff, setDiff] = useState(null);
  const [why, setWhy] = useState(null);
  const [fresh, setFresh] = useState(new Set());
  const [liveObs, setLiveObs] = useState([]);

  const load = useCallback(() => api.patient(id).then((d) => { setLoadError(null); setData(d); setDiff(d.differential); setLiveObs([]); })
    .catch((e) => { setData(null); setLoadError(e.message); }), [id]);
  useEffect(() => { load(); }, [load]);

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
          <a href="#/patients" className="quiet-link">← All patients</a>
          <h1>{p.name}</h1>
          <div className="patient-meta">
            {[p.age, p.sex, p.clinic].filter(Boolean).join(" · ")} · speaks <span className="native">{language?.name} ({language?.native})</span>
          </div>
          {p.notes && <div className="patient-notes">{p.notes}</div>}
        </div>
        <div className="patient-links">
          <a href={`#/patient/${p.id}/brief`} className="quiet-button">
            Doctor brief →
          </a>
        </div>
      </div>
      {data.flags.filter((f) => f.kind === "emergency" && !f.resolved).map((f) => (
        <div key={f.id} className="emergency-flag">
          <span><b>Emergency reported</b> on {fmtDate(f.ts)}: {f.detail}</span>
          <button onClick={() => api.resolveFlag(f.id).then(load)} className="quiet-button">Mark reviewed</button>
        </div>
      ))}

      <div className="patient-workspace">
        <CallPanel patient={p} language={language} providers={config?.providers} onUpdate={onUpdate} onEnded={() => {}} onCallActiveChange={onCallActiveChange} />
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
