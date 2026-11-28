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
  const input = "w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-leaf-500 focus:outline-none focus:ring-2 focus:ring-leaf-100";
  return (
    <form onSubmit={submit} className="chip-in rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="font-semibold">Enrol a patient</h3>
        <span className="text-xs text-stone-500">Clinic staff fill this once. The family only ever talks.</span>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-xs font-medium text-stone-600">Patient name
          <input required className={input} value={f.name} onChange={set("name")} placeholder="e.g. Arjun" /></label>
        <label className="text-xs font-medium text-stone-600">Age
          <input className={input} value={f.age} onChange={set("age")} placeholder="e.g. 6 years" /></label>
        <label className="text-xs font-medium text-stone-600">Sex
          <select className={input} value={f.sex} onChange={set("sex")}>
            <option value="female">Female</option><option value="male">Male</option><option value="other">Other</option>
          </select></label>
        <label className="text-xs font-medium text-stone-600">Family's language
          <select className={input} value={f.language} onChange={set("language")}>
            {languages.map((l) => (
              <option key={l.code} value={l.code}>{l.name} · {l.native}{l.native_tts ? "" : " (approx. voice)"}</option>
            ))}
          </select></label>
        <label className="text-xs font-medium text-stone-600">Caregiver's phone
          <input className={input} value={f.phone} onChange={set("phone")} placeholder="+91 …" /></label>
        <label className="text-xs font-medium text-stone-600">Caregiver
          <input className={input} value={f.caregiver} onChange={set("caregiver")} placeholder="e.g. Mother" /></label>
        <label className="text-xs font-medium text-stone-600 sm:col-span-3">Clinic
          <input className={input} value={f.clinic} onChange={set("clinic")} placeholder="e.g. District Hospital, Ernakulam" /></label>
      </div>
      {err && <p className="mt-3 text-sm text-red-600">{err}</p>}
      <div className="mt-4 flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="rounded-lg px-4 py-2 text-sm text-stone-600 hover:bg-stone-100">Cancel</button>
        <button disabled={busy} className="rounded-lg bg-leaf-600 px-4 py-2 text-sm font-semibold text-white hover:bg-leaf-700 disabled:opacity-50">
          {busy ? "Saving…" : "Enrol & open"}
        </button>
      </div>
    </form>
  );
}

export default function Patients({ config }) {
  const [list, setList] = useState(null);
  const [adding, setAdding] = useState(false);
  useEffect(() => { api.patients().then(setList); }, []);
  const langs = Object.fromEntries((config?.languages || []).map((l) => [l.code, l]));

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <section className="mb-8 grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div>
          <h1 className="font-display text-4xl leading-tight text-leaf-900 sm:text-5xl">
            Every week, a call in their own language.<br />
            <span className="text-clay-600">Every visit, the history the doctor never had.</span>
          </h1>
          <p className="mt-4 max-w-2xl text-stone-600">
            Jeevani phones the families of undiagnosed patients, listens in any of India's 22 languages, turns everyday
            words into precise phenotypes, and narrows the possibilities across
            <b> {config ? config.kb.diseases.toLocaleString("en-IN") : "4,000+"} rare diseases</b> — asking the one
            question that matters most each time.
          </p>
        </div>
        <div className="grid grid-cols-3 gap-3 self-end">
          {[
            [config ? config.languages.length : 23, "languages heard"],
            [config ? config.kb.diseases.toLocaleString("en-IN") : "—", "Orphanet diseases"],
            [config ? config.kb.phenotypes.toLocaleString("en-IN") : "—", "HPO phenotypes"],
          ].map(([n, l]) => (
            <div key={l} className="rounded-2xl border border-stone-200 bg-white p-4">
              <div className="text-2xl font-bold text-leaf-700">{n}</div>
              <div className="text-xs text-stone-500">{l}</div>
            </div>
          ))}
        </div>
      </section>

      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Patients under weekly check-in</h2>
        {!adding && (
          <button onClick={() => setAdding(true)} className="rounded-lg bg-leaf-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-leaf-700">
            + Enrol patient
          </button>
        )}
      </div>
      {adding && config && (
        <div className="mb-6">
          <EnrolForm languages={config.languages} onCancel={() => setAdding(false)}
            onDone={(p) => { window.location.hash = `#/patient/${p.id}`; }} />
        </div>
      )}
      {!list ? (
        <div className="text-stone-500">Loading…</div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {list.map((p) => (
            <a key={p.id} href={`#/patient/${p.id}`}
              className="group rounded-2xl border border-stone-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-leaf-500 hover:shadow-md">
              <div className="flex items-start justify-between">
                <div>
                  <div className="text-lg font-semibold">{p.name}</div>
                  <div className="text-sm text-stone-500">{[p.age, p.sex].filter(Boolean).join(" · ")}</div>
                </div>
                <span className="native rounded-full bg-clay-50 px-2.5 py-1 text-xs font-medium text-clay-600">
                  {langs[p.language]?.native || p.language}
                </span>
              </div>
              {p.red_flag && (
                <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">
                  ⚠ Emergency flagged {timeAgo(p.red_flag.ts)}
                </div>
              )}
              <div className="mt-4 text-xs uppercase tracking-wide text-stone-400">Leading candidate</div>
              <div className="mt-1 text-sm font-medium text-leaf-900">
                {p.top_candidate ? p.top_candidate.name : "Not enough information yet"}
              </div>
              <div className="mt-4 flex items-center justify-between text-xs text-stone-500">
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
