import React, { useEffect, useState } from "react";
import { api, fmtDate } from "../api.js";
import { Logo } from "../App.jsx";

export default function Brief({ id, config }) {
  const [b, setB] = useState(null);
  const [err, setErr] = useState(null);
  useEffect(() => { api.brief(id).then(setB).catch((e) => setErr(e.message)); }, [id]);
  if (err) return <div className="mx-auto max-w-4xl px-4 py-8 text-red-700">{err}</div>;
  if (!b) return <div className="mx-auto max-w-4xl px-4 py-8 text-stone-500">Preparing the brief… (looking up confirmatory tests)</div>;
  const p = b.patient;
  const lang = config?.languages.find((l) => l.code === p.language);
  const c = b.differential.candidates;

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <div className="no-print mb-4 flex items-center justify-between">
        <a href={`#/patient/${p.id}`} className="text-sm text-stone-500 hover:text-leaf-700">← Back to {p.name}</a>
        <button onClick={() => window.print()} className="rounded-xl bg-leaf-600 px-4 py-2 text-sm font-semibold text-white hover:bg-leaf-700">
          Download PDF / Print
        </button>
      </div>

      <article className="print-page rounded-3xl border border-stone-200 bg-white p-8 shadow-sm">
        <header className="flex items-start justify-between border-b border-stone-200 pb-4">
          <div>
            <Logo small />
            <h1 className="mt-3 text-2xl font-bold">Pre-visit brief: {p.name}</h1>
            <div className="text-sm text-stone-600">
              {[p.age, p.sex].filter(Boolean).join(", ")} · {p.clinic || "—"} · caregiver: {p.caregiver || "—"} · language: {lang?.name}
            </div>
          </div>
          <div className="text-right text-xs text-stone-500">
            <div>Generated {fmtDate(b.generated)}</div>
            <div>{b.calls.total} check-in calls since {b.calls.first ? fmtDate(b.calls.first) : "—"}</div>
            <div>Ranked against {b.kb.diseases.toLocaleString("en-IN")} Orphanet diseases</div>
          </div>
        </header>

        {b.red_flags.length > 0 && (
          <section className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">
            <b>Red flags:</b> {b.red_flags.map((f) => `${fmtDate(f.ts)} — ${f.detail}`).join(" · ")}
          </section>
        )}

        <section className="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Present</h2>
            <p className="mt-1 text-sm">{b.present.join(", ") || "—"}</p>
          </div>
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Reported absent</h2>
            <p className="mt-1 text-sm text-stone-600">{b.absent.join(", ") || "—"}</p>
          </div>
        </section>

        <section className="mt-6">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Leading candidates (decision support)</h2>
          <div className="mt-2 space-y-3">
            {c.map((x, i) => (
              <div key={x.id} className="rounded-xl border border-stone-200 p-4">
                <div className="flex items-baseline justify-between gap-3">
                  <div className="font-semibold">{i + 1}. {x.name} <span className="text-xs font-normal text-stone-400">{x.id}</span></div>
                  <div className="text-sm tabular-nums text-stone-500">{Math.round(x.share * 100)}% of top-10</div>
                </div>
                {x.reasoning && <p className="mt-1 text-sm text-stone-600">{x.reasoning}</p>}
                <div className="mt-2 grid gap-2 text-sm sm:grid-cols-3">
                  <div><div className="text-xs text-stone-400">Matches</div>{x.matched.map((m) => m.via).join(", ") || "—"}</div>
                  <div><div className="text-xs text-stone-400">Frequent but not yet checked</div>{x.missing.map((m) => m.label).join(", ") || "—"}</div>
                  <div><div className="text-xs text-stone-400">Confirmatory tests</div>{(x.tests || []).join("; ")}</div>
                </div>
                {x.contradicted?.length > 0 && <div className="mt-1 text-xs text-clay-600">Against: {x.contradicted.join(", ")} reported absent</div>}
              </div>
            ))}
            {c.length === 0 && <p className="text-sm text-stone-500">Not enough findings yet.</p>}
          </div>
        </section>

        {b.ask_next_visit.length > 0 && (
          <section className="mt-6">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Worth examining at this visit</h2>
            <p className="mt-1 text-sm">{b.ask_next_visit.map((m) => m.label).join(" · ")}</p>
          </section>
        )}

        <section className="mt-6">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Timeline, in the family's words</h2>
          <table className="mt-2 w-full text-sm">
            <tbody>
              {b.timeline.map((d) => d.items.map((o, j) => (
                <tr key={d.date + j} className="border-b border-stone-100 align-top">
                  <td className="w-28 py-1.5 pr-2 text-stone-500">{j === 0 ? d.date : ""}</td>
                  <td className={`w-56 py-1.5 pr-2 font-medium ${o.status === "absent" ? "text-stone-400 line-through" : ""}`}>{o.label}</td>
                  <td className="py-1.5 text-stone-600">
                    {o.quote && <span className="native">“{o.quote}”</span>}
                    {o.quote_en && o.quote_en !== o.quote && <span className="text-stone-400"> — {o.quote_en}</span>}
                  </td>
                </tr>
              )))}
            </tbody>
          </table>
        </section>

        {b.labs.length > 0 && (
          <section className="mt-6">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Lab values read aloud (verify with report)</h2>
            <p className="mt-1 text-sm">{b.labs.map((l) => `${l.test}: ${l.value} ${l.unit || ""} (${fmtDate(l.ts)})`).join(" · ")}</p>
          </section>
        )}

        <footer className="mt-8 border-t border-stone-200 pt-3 text-xs text-stone-500">{b.disclaimer}</footer>
      </article>
    </div>
  );
}
