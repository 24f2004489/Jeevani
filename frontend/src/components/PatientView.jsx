import React, { useCallback, useEffect, useState } from "react";
import { api, fmtDate } from "../api.js";
import CallPanel from "./CallPanel.jsx";
import Differential, { PhenoChip } from "./Differential.jsx";

export default function PatientView({ id, config }) {
  const [data, setData] = useState(null);
  const [diff, setDiff] = useState(null);
  const [why, setWhy] = useState(null);
  const [fresh, setFresh] = useState(new Set());
  const [liveObs, setLiveObs] = useState([]);

  const load = useCallback(() => api.patient(id).then((d) => { setData(d); setDiff(d.differential); setLiveObs([]); }), [id]);
  useEffect(() => { load(); }, [load]);

  if (!data) return <div className="mx-auto max-w-7xl px-4 py-8 text-stone-500">Loading…</div>;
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
    <div className="mx-auto max-w-7xl px-4 py-6">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <a href="#/" className="text-sm text-stone-500 hover:text-leaf-700">← All patients</a>
          <h1 className="mt-1 text-3xl font-bold">{p.name}</h1>
          <div className="text-sm text-stone-500">
            {[p.age, p.sex, p.clinic].filter(Boolean).join(" · ")} · speaks <span className="native">{language?.name} ({language?.native})</span>
          </div>
          {p.notes && <div className="mt-1 text-sm text-stone-600">{p.notes}</div>}
        </div>
        <a href={`#/patient/${p.id}/brief`} className="rounded-xl border border-leaf-600 bg-white px-4 py-2.5 text-sm font-semibold text-leaf-700 hover:bg-leaf-50">
          Open doctor brief →
        </a>
      </div>

      {data.flags.filter((f) => f.kind === "emergency" && !f.resolved).map((f) => (
        <div key={f.id} className="mb-4 flex items-center justify-between rounded-2xl bg-red-50 px-4 py-3 text-sm text-red-800">
          <span><b>Emergency reported</b> on {fmtDate(f.ts)}: {f.detail}</span>
          <button onClick={() => api.resolveFlag(f.id).then(load)} className="rounded-lg bg-white px-3 py-1 text-xs font-semibold text-red-700">Mark reviewed</button>
        </div>
      ))}

      <div className="grid gap-5 lg:grid-cols-[1.05fr_1fr]">
        <CallPanel patient={p} language={language} providers={config?.providers} onUpdate={onUpdate} onEnded={() => {}} />
        <Differential diff={diff} why={why} observations={allObs} freshIds={fresh} nDiseases={diff?.n_diseases || config?.kb.diseases} />
      </div>

      <section className="mt-8">
        <h2 className="mb-3 text-lg font-semibold">Check-in history</h2>
        <div className="space-y-3">
          {Object.entries(byDay).reverse().map(([day, items]) => (
            <div key={day} className="flex gap-4 rounded-2xl border border-stone-200 bg-white p-4">
              <div className="w-28 shrink-0 text-sm font-medium text-stone-500">{day}</div>
              <div className="flex flex-wrap gap-1.5">
                {items.map((o) => <PhenoChip key={o.id} o={o} />)}
              </div>
            </div>
          ))}
          {data.observations.length === 0 && <div className="text-sm text-stone-400">No check-ins yet. Start the first call above.</div>}
        </div>
      </section>
    </div>
  );
}
