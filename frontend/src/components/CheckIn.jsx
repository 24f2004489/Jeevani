import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function CheckIn() {
  const [patients, setPatients] = useState(null);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState("");
  useEffect(() => {
    api.patients().then((list) => { setPatients(list); if (list.length) setSelected(list[0].id); })
      .catch((e) => { setError(e.message); setPatients([]); });
  }, []);
  return (
    <section className="checkin-page">
      <div className="checkin-intro"><p className="eyebrow">Weekly voice check-in</p><h1>Start with the family's story.</h1><p>Choose a patient to open their workspace. The call starts only when you press the voice control there.</p></div>
      <div className="checkin-layout">
        <div className="checkin-select-card">
          <div className="checkin-step"><span>01</span><div><h2>Choose a patient</h2><p>Select whose check-in you want to start.</p></div></div>
          {error && <p className="form-error">Could not load patients. {error}</p>}
          {!patients ? <p className="list-state">Loading patients…</p> : patients.length === 0 ? <div className="checkin-empty"><p>No patients yet.</p><a className="btn" href="#/patients">Open patient records</a></div> : <>
            <div className="checkin-options">{patients.map((p) => <label className={`checkin-option ${String(selected) === String(p.id) ? "is-selected" : ""}`} key={p.id}><input type="radio" name="checkin-patient" value={p.id} checked={String(selected) === String(p.id)} onChange={() => setSelected(p.id)} /><span className="checkin-avatar">{p.name?.charAt(0)?.toUpperCase()}</span><span><b>{p.name}</b><small>{[p.age, p.sex, p.language].filter(Boolean).join(" · ")}</small></span><span className="checkin-radio" /></label>)}</div>
            <a className="btn checkin-continue" href={selected ? `#/checkin/${selected}` : "#/patients"}>Open check-in workspace <span aria-hidden="true">→</span></a>
          </>}
        </div>
        <div className="checkin-preview"><div className="checkin-preview-top"><span className="preview-live-dot" /> YOUR WORKSPACE</div><div className="preview-wave">{Array.from({ length: 17 }, (_, i) => <i key={i} style={{ "--bar": i }} />)}</div><h2>Your words stay at the centre.</h2><p>Jeevani asks one question at a time, keeps the family's language visible, and updates the clinician's findings as the conversation continues.</p><div className="preview-caption"><span>Designed for voice</span><span>·</span><span>Reviewed by a clinician</span></div></div>
      </div>
    </section>
  );
}
