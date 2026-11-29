import React from "react";

export function PhenoChip({ o, fresh }) {
  const present = o.status === "present";
  return (
    <span title={o.quote ? `“${o.quote}”${o.quote_en ? ` — ${o.quote_en}` : ""}` : o.label}
      className={`phenotype-chip ${fresh ? "chip-in is-fresh" : ""} ${present ? "is-present" : "is-absent"}`}>
      {present ? "+" : "−"} {o.label}
    </span>
  );
}

export default function Differential({ diff, why, observations, freshIds = new Set(), nDiseases }) {
  const cands = diff?.candidates || [];
  const latest = {};
  (observations || []).forEach((o) => { latest[o.hpo] = o; });
  const obs = Object.values(latest);
  return (
    <div className="differential-panel">
      <section className="data-section">
        <div className="section-heading">
          <h3>What we know</h3>
          <span>{obs.length} findings · hover for the family's words</span>
        </div>
        <div className="phenotype-list">
          {obs.length === 0 && <span className="empty-note">Nothing yet.</span>}
          {obs.map((o) => <PhenoChip key={o.hpo} o={o} fresh={freshIds.has(o.id)} />)}
        </div>
      </section>

      {why && (
        <section className="why-section chip-in">
          <div className="eyebrow">Why this question</div>
          <div>
            Asking about <b>{why.label}</b> because it best separates <b>{why.separates[0]}</b> from{" "}
            <b>{why.separates[1]}</b>. Expected information gain: <b>{why.gain_bits} bits</b>.
          </div>
        </section>
      )}

      <section className="data-section">
        <div className="section-heading">
          <h3>Live differential</h3>
          <span>Ranked across {(nDiseases || 0).toLocaleString("en-IN")} Orphanet diseases</span>
        </div>
        <p className="data-note">Relative likelihood among the leading candidates. For the doctor only — never told to the family.</p>
        {cands.length === 0 && <div className="empty-note">Needs at least one finding.</div>}
        <div className="candidate-list">
          {cands.map((c, i) => (
            <div key={c.id} className="candidate-row">
              <div className="candidate-heading">
                <a href={c.url || "#"} target="_blank" rel="noreferrer" className="candidate-name">
                  {i + 1}. {c.name}
                </a>
                <span className="candidate-share">{Math.round(c.share * 100)}%</span>
              </div>
              <div className="candidate-track" aria-label={`${Math.round(c.share * 100)}% of top ten`}>
                <div className="candidate-fill" style={{ transform: `scaleX(${Math.max(0.03, c.share)})` }} />
              </div>
              {i === 0 && c.matched?.length > 0 && (
                <div className="candidate-reason">
                  Explains: {c.matched.slice(0, 5).map((m) => m.via).join(", ")}
                  {c.missing?.length > 0 && <> · Not yet asked: {c.missing.slice(0, 3).map((m) => m.label).join(", ")}</>}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
