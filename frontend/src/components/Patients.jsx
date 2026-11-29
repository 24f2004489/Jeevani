import React, { useEffect, useState } from "react";
import { api, timeAgo } from "../api.js";

function EnrolForm({ languages, onDone, onCancel }) {
  const [f, setF] = useState({ name: "", age: "", sex: "female", language: "ml-IN", phone: "", caregiver: "", clinic: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { onDone(await api.createPatient(f)); } catch (x) { setErr(x.message); } finally { setBusy(false); }
  };
  const input = "patient-input";
  return (
    <form onSubmit={submit} className="enrol-form chip-in">
      <div className="enrol-heading">
        <h3 className="font-semibold">Enrol a patient</h3>
        <span className="text-xs text-stone-500">Clinic staff fill this once. The family only ever talks.</span>
      </div>
      <div className="enrol-fields">
        <label className="enrol-span">Caregiver's phone
          <input className={input} value={f.phone} onChange={set("phone")} placeholder="+91 …" /></label>
        <label className="text-xs font-medium text-stone-600">Patient name
          <input required className={input} value={f.name} onChange={set("name")} placeholder="e.g. Arjun" /></label>
        <fieldset className="language-field enrol-span">
          <legend>Family's language</legend>
          <div className="language-segments" role="radiogroup" aria-label="Family's language">
            {languages.map((l) => (
              <label key={l.code} className={`language-option native ${f.language === l.code ? "is-selected" : ""}`}>
                <input type="radio" name="language" value={l.code} checked={f.language === l.code}
                  onChange={() => setF({ ...f, language: l.code })} />
                <span>{l.native} <small>{l.name}</small></span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="text-xs font-medium text-stone-600">Age
          <input className={input} value={f.age} onChange={set("age")} placeholder="e.g. 6 years" /></label>
        <label className="text-xs font-medium text-stone-600">Sex
          <select className={input} value={f.sex} onChange={set("sex")}>
            <option value="female">Female</option><option value="male">Male</option><option value="other">Other</option>
          </select></label>
        <label className="text-xs font-medium text-stone-600">Caregiver
          <input className={input} value={f.caregiver} onChange={set("caregiver")} placeholder="e.g. Mother" /></label>
        <label className="text-xs font-medium text-stone-600 sm:col-span-3">Clinic
          <input className={input} value={f.clinic} onChange={set("clinic")} placeholder="e.g. District Hospital, Ernakulam" /></label>
      </div>
      {err && <p className="form-error">{err}</p>}
      <div className="enrol-actions">
        <button type="button" onClick={onCancel} className="quiet-button">Cancel</button>
        <button disabled={busy} className="quiet-button is-primary">
          {busy ? "Saving…" : "Enrol & open"}
        </button>
      </div>
    </form>
  );
}

export default function Patients({ config }) {
  const [list, setList] = useState(null);
  const [listError, setListError] = useState(null);
  const [adding, setAdding] = useState(false);
  useEffect(() => { api.patients().then(setList).catch((e) => setListError(e.message)); }, []);
  const langs = Object.fromEntries((config?.languages || []).map((l) => [l.code, l]));

  return (
    <div className="patients-page">
      <section className="patients-intro">
        <div>
          <h1 className="patients-title">
            Every week, a call in their own language.<br />
            <span>Every visit, the history the doctor never had.</span>
          </h1>
          <p className="patients-description">
            Jeevani phones the families of undiagnosed patients, listens in any of India's 22 languages, turns everyday
            words into precise phenotypes, and narrows the possibilities across
            <b> {config ? config.kb.diseases.toLocaleString("en-IN") : "4,000+"} rare diseases</b> — asking the one
            question that matters most each time.
          </p>
        </div>
        <div className="knowledge-facts">
          {[
            [config ? config.languages.length : 23, "languages heard"],
            [config ? config.kb.diseases.toLocaleString("en-IN") : "—", "Orphanet diseases"],
            [config ? config.kb.phenotypes.toLocaleString("en-IN") : "—", "HPO phenotypes"],
          ].map(([n, l]) => (
            <div key={l} className="knowledge-fact">
              <div>{n}</div>
              <span>{l}</span>
            </div>
          ))}
        </div>
      </section>

      <div className="patients-heading">
        <h2>Patients under weekly check-in</h2>
        {!adding && (
          <button onClick={() => setAdding(true)} className="quiet-button is-primary">
            Enrol patient
          </button>
        )}
      </div>
      {adding && config && (
        <div className="enrol-wrap">
          <EnrolForm languages={config.languages} onCancel={() => setAdding(false)}
            onDone={(p) => { window.location.hash = `#/patient/${p.id}`; }} />
        </div>
      )}
      {listError ? (
        <div className="list-state">Could not load patients. {listError}</div>
      ) : !list ? (
        <div className="list-state">Loading patients…</div>
      ) : list.length === 0 ? (
        <div className="list-state">No patients yet. Enrol a patient to begin.</div>
      ) : (
        <div className="patient-list">
          {list.map((p) => (
            <a key={p.id} href={`#/patient/${p.id}`}
              className="patient-row">
              <div className="patient-row-main">
                <div>
                  <div className="patient-row-name">{p.name}</div>
                  <div className="patient-meta">{[p.age, p.sex].filter(Boolean).join(" · ")}</div>
                </div>
                <span className="language-chip native">
                  {langs[p.language]?.native || p.language}
                </span>
              </div>
              {p.red_flag && (
                <div className="emergency-flag compact">
                  Emergency flagged {timeAgo(p.red_flag.ts)}
                </div>
              )}
              <div className="patient-candidate-label">Leading candidate</div>
              <div className="patient-candidate">
                {p.top_candidate ? p.top_candidate.name : "Not enough information yet"}
              </div>
              <div className="patient-row-meta">
                <span>{p.n_observations} findings · {p.clinic || "—"}</span>
                <span>Last call {timeAgo(p.last_call?.started)}</span>
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
