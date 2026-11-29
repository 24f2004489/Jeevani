import React, { useEffect, useState } from "react";
import { api, fmtDate } from "../api.js";
import { Logo } from "../App.jsx";

export default function Brief({ id, config }) {
  const [b, setB] = useState(null);
  const [err, setErr] = useState(null);
  useEffect(() => { api.brief(id).then(setB).catch((e) => setErr(e.message)); }, [id]);
  if (err) return <div className="brief-page">{err}</div>;
  if (!b) return <div className="brief-page empty-note">Preparing the brief… (looking up confirmatory tests)</div>;
  const p = b.patient;
  const lang = config?.languages.find((l) => l.code === p.language);
  const c = b.differential.candidates;

  return (
    <div className="brief-page">
      <div className="brief-actions no-print">
        <a href={`#/patient/${p.id}`} className="quiet-link">← Back to {p.name}</a>
        <button onClick={() => window.print()} className="quiet-button is-primary">
          Download PDF
        </button>
      </div>

      <article className="print-page brief-document">
        <header className="brief-header">
          <div>
            <Logo small />
            <h1>Pre-visit brief: {p.name}</h1>
            <div className="brief-meta">
              {[p.age, p.sex].filter(Boolean).join(", ")} · {p.clinic || "—"} · caregiver: {p.caregiver || "—"} · language: {lang?.name}
            </div>
          </div>
          <div className="brief-generated">
            <div>Generated {fmtDate(b.generated)}</div>
            <div>{b.calls.total} check-in calls since {b.calls.first ? fmtDate(b.calls.first) : "—"}</div>
            <div>Ranked against {b.kb.diseases.toLocaleString("en-IN")} Orphanet diseases</div>
          </div>
        </header>

        {b.red_flags.length > 0 && (
          <section className="emergency-flag">
            <b>Red flags:</b> {b.red_flags.map((f) => `${fmtDate(f.ts)} — ${f.detail}`).join(" · ")}
          </section>
        )}

        <section className="brief-present">
          <div>
            <h2>Present</h2>
            <p>{b.present.join(", ") || "—"}</p>
          </div>
          <div>
            <h2>Reported absent</h2>
            <p>{b.absent.join(", ") || "—"}</p>
          </div>
        </section>

        <section className="brief-section">
          <h2>Leading candidates (decision support)</h2>
          {c.length === 0 ? <p className="empty-note">Not enough findings yet.</p> : (
            <div className="brief-table-wrap">
              <table className="brief-candidate-table">
                <thead><tr><th>Disease</th><th>Matched findings</th><th>Missing evidence</th><th>Suggested tests</th></tr></thead>
                <tbody>{c.map((x, i) => (
                  <tr key={x.id}>
                    <td className="brief-disease-cell">
                      <span className="brief-rank">{i + 1}</span>
                      <a href={x.url || "#"} target="_blank" rel="noreferrer">{x.name}</a>
                      <span className="brief-disease-id">{x.id}</span>
                      <span className="brief-share">{Math.round(x.share * 100)}% of top-10</span>
                      {x.reasoning && <p>{x.reasoning}</p>}
                    </td>
                    <td>{x.matched.map((m) => m.via).join(", ") || "—"}{x.contradicted?.length > 0 && <div className="brief-contradicted">Against: {x.contradicted.join(", ")} reported absent</div>}</td>
                    <td>{x.missing.map((m) => m.label).join(", ") || "—"}</td>
                    <td>{(x.tests || []).join("; ") || "—"}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </section>

        {b.ask_next_visit.length > 0 && (
          <section className="brief-section">
            <h2>Worth examining at this visit</h2>
            <p>{b.ask_next_visit.map((m) => m.label).join(" · ")}</p>
          </section>
        )}

        <section className="brief-section">
          <h2>Timeline, in the family's words</h2>
          {b.timeline.length ? <ol className="brief-timeline">
              {b.timeline.map((d) => d.items.map((o, j) => (
                <li key={d.date + j} className="timeline-item">
                  <div className="timeline-date">
                    {j === 0 && <time>{d.date}</time>}
                    {o.onset && <span>Onset: {o.onset}</span>}
                  </div>
                  <div className={`timeline-finding ${o.status === "absent" ? "is-absent" : ""}`}>{o.label}</div>
                  <div className="timeline-quote">
                    {o.quote && <span className="native">“{o.quote}”</span>}
                    {o.quote_en && o.quote_en !== o.quote && <span> — {o.quote_en}</span>}
                  </div>
                </li>
              )))}
          </ol> : <p className="empty-note">No timeline entries yet.</p>}
        </section>

        {b.labs.length > 0 && (
          <section className="brief-section">
            <h2>Lab values read aloud (verify with report)</h2>
            <p>{b.labs.map((l) => `${l.test}: ${l.value} ${l.unit || ""} (${fmtDate(l.ts)})`).join(" · ")}</p>
          </section>
        )}

        <footer className="brief-disclaimer">{b.disclaimer}</footer>
      </article>
    </div>
  );
}
