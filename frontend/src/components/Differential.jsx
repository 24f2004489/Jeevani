import React from "react";

export function PhenoChip({ o, fresh }) {
  const present = o.status === "present";
  return (
    <span title={o.quote ? `“${o.quote}”${o.quote_en ? ` — ${o.quote_en}` : ""}` : o.label}
      className={`${fresh ? "chip-in ring-2 ring-clay-400" : ""} inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium ${present ? "bg-leaf-50 text-leaf-700" : "bg-stone-100 text-stone-500 line-through decoration-stone-400"}`}>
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
    <div className="space-y-4">
      <div className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-baseline justify-between">
          <h3 className="font-semibold">What we know</h3>
          <span className="text-xs text-stone-400">{obs.length} findings · hover for the family's words</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {obs.length === 0 && <span className="text-sm text-stone-400">Nothing yet.</span>}
          {obs.map((o) => <PhenoChip key={o.hpo} o={o} fresh={freshIds.has(o.id)} />)}
        </div>
      </div>

      {why && (
        <div className="chip-in rounded-3xl border border-clay-100 bg-clay-50 p-5">
          <div className="text-xs font-semibold uppercase tracking-wider text-clay-600">Why this question</div>
          <div className="mt-1 text-sm text-stone-700">
            Asking about <b>{why.label}</b> because it best separates <b>{why.separates[0]}</b> from{" "}
            <b>{why.separates[1]}</b>. Expected information gain: <b>{why.gain_bits} bits</b>.
          </div>
        </div>
      )}

      <div className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
        <div className="mb-1 flex items-baseline justify-between">
          <h3 className="font-semibold">Live differential</h3>
          <span className="text-xs text-stone-400">ranked across {(nDiseases || 0).toLocaleString("en-IN")} Orphanet diseases</span>
        </div>
        <p className="mb-4 text-xs text-stone-400">Relative likelihood among the leading candidates. For the doctor only — never told to the family.</p>
        {cands.length === 0 && <div className="text-sm text-stone-400">Needs at least one finding.</div>}
        <div className="space-y-3">
          {cands.map((c, i) => (
            <div key={c.id}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <a href={c.url || "#"} target="_blank" rel="noreferrer" className={`truncate font-medium hover:underline ${i === 0 ? "text-leaf-900" : "text-stone-700"}`}>
                  {i + 1}. {c.name}
                </a>
                <span className="shrink-0 tabular-nums text-stone-500">{Math.round(c.share * 100)}%</span>
              </div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-stone-100">
                <div className={`bar h-full rounded-full ${i === 0 ? "bg-leaf-600" : "bg-leaf-500/50"}`} style={{ width: `${Math.max(3, c.share * 100)}%` }} />
              </div>
              {i === 0 && c.matched?.length > 0 && (
                <div className="mt-1.5 text-xs text-stone-500">
                  Explains: {c.matched.slice(0, 5).map((m) => m.via).join(", ")}
                  {c.missing?.length > 0 && <> · Not yet asked: {c.missing.slice(0, 3).map((m) => m.label).join(", ")}</>}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
