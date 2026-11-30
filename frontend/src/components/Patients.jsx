import React, { useEffect, useRef, useState } from "react";
import { api, fmtDate, timeAgo } from "../api.js";

function EnrolForm({ languages, onDone, onCancel }) {
  const [f, setF] = useState({ name: "", age: "", sex: "female", language: "ml-IN", phone: "", caregiver: "", clinic: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null);
    try { onDone(await api.createPatient(f)); } catch (x) { setErr(x.message); } finally { setBusy(false); }
  };
  return <form onSubmit={submit} className="mform">
    <div className="modal-title"><div><p className="eyebrow">Patient records</p><h2>Enrol a patient</h2></div><button type="button" className="modal-x" aria-label="Close" onClick={onCancel}>×</button></div>
    <label>Patient name<input required value={f.name} onChange={set("name")} placeholder="e.g. Arjun" /></label>
    <div className="form-two"><label>Age<input value={f.age} onChange={set("age")} placeholder="e.g. 6 years" /></label><label>Sex<select value={f.sex} onChange={set("sex")}><option value="female">Female</option><option value="male">Male</option><option value="other">Other</option></select></label></div>
    <label>Family's language<select value={f.language} onChange={set("language")}>{(languages || []).map((l) => <option key={l.code} value={l.code}>{l.name} · {l.native}</option>)}</select></label>
    <label>Caregiver's phone<input type="tel" value={f.phone} onChange={set("phone")} placeholder="+91 …" /></label>
    <label>Caregiver<input value={f.caregiver} onChange={set("caregiver")} placeholder="e.g. Mother" /></label>
    <label>Clinic<input value={f.clinic} onChange={set("clinic")} placeholder="e.g. District Hospital" /></label>
    {err && <p className="form-error">{err}</p>}
    <div className="modal-actions"><button type="button" className="btn o" onClick={onCancel}>Cancel</button><button disabled={busy} className="btn">{busy ? "Saving…" : "Enrol patient"}</button></div>
  </form>;
}

function PatientSummary({ id, config }) {
  const [record, setRecord] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { setRecord(null); setError(null); if (id) api.patient(id).then(setRecord).catch((e) => setError(e.message)); }, [id]);
  if (!id) return <div className="directory-empty"><div className="empty-mark">↗</div><h2>Select a patient</h2><p>Choose a record to review its findings, call history, and leading candidates.</p><a href="#/checkin" className="text-link">Go to check-in <span>→</span></a></div>;
  if (error) return <div className="directory-empty"><h2>Could not load patient</h2><p>{error}</p></div>;
  if (!record) return <div className="directory-empty"><p>Loading patient…</p></div>;
  const patient = record.patient;
  const observations = record.observations || [];
  const candidates = record.differential?.candidates || [];
  const language = config?.languages?.find((l) => l.code === patient.language);
  const days = {};
  observations.forEach((o) => { (days[fmtDate(o.ts)] ||= []).push(o); });
  return <div className="directory-detail">
    <div className="directory-profile"><div className="directory-person"><span className="directory-avatar">{patient.name?.charAt(0)?.toUpperCase()}</span><div><p className="eyebrow">Patient overview</p><h2>{patient.name}</h2><p>{[patient.age, patient.sex, patient.clinic].filter(Boolean).join(" · ")}</p></div></div><div className="directory-actions"><a className="btn o" href={`#/patient/${patient.id}/brief`}>Doctor brief</a><a className="btn" href={`#/checkin/${patient.id}`}>Check-in <span>→</span></a></div></div>
    {patient.notes && <p className="directory-notes">{patient.notes}</p>}
    <div className="directory-meta"><span>Language</span><b className="native">{language?.native || patient.language} {language?.name ? `· ${language.name}` : ""}</b><span>Check-ins</span><b>{record.calls?.length ?? Object.keys(days).length}</b><span>Last call</span><b>{timeAgo(record.calls?.[0]?.started)}</b></div>
    {record.flags?.some((f) => f.kind === "emergency" && !f.resolved) && <div className="alert"><b>Emergency flag needs review.</b> Open the patient workspace for details.</div>}
    <div className="directory-panels">
      <section className="box"><h3>What we know <small>· {observations.length} findings</small></h3>{observations.length ? <div className="directory-chips">{observations.slice(-12).reverse().map((o) => <span key={o.id} className={`chip ${o.status === "absent" ? "no" : ""}`} title={o.quote || o.label}>{o.status === "present" ? "+" : "−"} {o.label}</span>)}</div> : <p className="mu">Findings appear after the first check-in.</p>}</section>
      <section className="box"><h3>Call history</h3>{Object.keys(days).length ? <div className="directory-history">{Object.entries(days).reverse().slice(0, 5).map(([day, items]) => <div className="row plain" key={day}><small>{day}</small><span>{items.map((o) => o.label).slice(0, 3).join(", ")}</span></div>)}</div> : <p className="mu">No check-ins yet. Start the first call from the workspace.</p>}</section>
    </div>
    <section className="box directory-candidates"><h3>Leading candidates <small>· for the doctor only</small></h3>{candidates.length ? candidates.slice(0, 4).map((c, i) => <div key={c.id} className="directory-candidate"><div className="row"><span>{i + 1}. {c.name}</span><span>{Math.round(c.share * 100)}%</span></div><div className="bar"><i style={{ width: `${Math.max(2, Math.min(100, c.share * 100))}%` }} /></div></div>) : <p className="mu">Leading candidates appear as findings are collected.</p>}</section>
  </div>;
}

export default function Patients({ id, config }) {
  const [list, setList] = useState(null);
  const [listError, setListError] = useState(null);
  const [query, setQuery] = useState("");
  const dialog = useRef(null);
  useEffect(() => { api.patients().then(setList).catch((e) => setListError(e.message)); }, []);
  const languages = Object.fromEntries((config?.languages || []).map((l) => [l.code, l]));
  const filtered = (list || []).filter((p) => `${p.name} ${p.top_candidate?.name || ""} ${p.language}`.toLowerCase().includes(query.toLowerCase()));
  const openDialog = () => dialog.current?.showModal();
  const closeDialog = () => dialog.current?.close();
  return <section className="patients-directory">
    <div className="directory-heading"><h1>Patient records</h1><button className="btn" onClick={openDialog}><span className="plus-sign">+</span> Enrol patient</button></div>
    <div className="directory-shell">
      <aside className="directory-sidebar">
        <label className="search-field"><span className="search-icon" aria-hidden="true">⌕</span><input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search patients" aria-label="Search patients" /></label>
        {listError ? <p className="sidebar-message">Could not load patients. {listError}</p> : !list ? <p className="sidebar-message">Loading patients…</p> : filtered.length ? <div className="directory-list">{filtered.map((p) => <a className={`directory-row ${String(id) === String(p.id) ? "is-current" : ""}`} href={`#/patients/${p.id}`} key={p.id}><span className="directory-avatar">{p.name?.charAt(0)?.toUpperCase()}</span><span className="directory-row-info"><b>{p.name}</b><small>{[p.age, p.sex].filter(Boolean).join(" · ")}</small><small className="directory-row-language native">{languages[p.language]?.native || p.language}</small></span><span className="directory-chevron">›</span></a>)}</div> : <div className="sidebar-message">{query ? "No patients match your search." : "No patients yet. Enrol a patient to begin."}</div>}
      </aside>
      <div className="directory-main"><PatientSummary id={id} config={config} /></div>
    </div>
    <dialog className="enrol-dialog" ref={dialog} onClick={(e) => { if (e.target === dialog.current) closeDialog(); }} onClose={() => {}}><EnrolForm languages={config?.languages || []} onCancel={closeDialog} onDone={(p) => { closeDialog(); window.location.hash = `#/patient/${p.id}`; }} /></dialog>
  </section>;
}
