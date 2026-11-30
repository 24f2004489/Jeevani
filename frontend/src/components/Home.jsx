export default function Home({ config }) {
  const stats = [
    [config?.languages?.length ?? 23, "languages heard"],
    [config?.kb?.diseases?.toLocaleString("en-IN") ?? "4,355", "Orphanet diseases"],
    [config?.kb?.phenotypes?.toLocaleString("en-IN") ?? "19,178", "HPO phenotypes"],
  ];
  return (
    <section className="home-page">
      <div className="home-hero">
        <div className="home-copy">
          <p className="eyebrow">A clearer history, one call at a time</p>
          <h1>Every week, a call in their own language.<br /><span>Every visit, the history the doctor never had.</span></h1>
          <p className="home-lede">Jeevani phones the families of undiagnosed patients, listens in their own language, and gives the doctor a one-page history before the visit.</p>
          <div className="home-actions"><a className="btn" href="#/patients">Open patient records <span aria-hidden="true">→</span></a><a className="btn o" href="#/about">How it works</a></div>
        </div>
        <div className="home-art" aria-hidden="true">
          <div className="home-art-orbit orbit-one" /><div className="home-art-orbit orbit-two" />
          <svg viewBox="0 0 360 300" role="presentation"><path d="M45 246c32-64 63-89 118-83 44 5 63 47 100 35 22-7 36-34 53-77"/><path d="M65 244c40-8 60-39 87-72 33-41 58-49 91-31 26 14 43 9 69-30"/><circle cx="45" cy="246" r="10"/><circle cx="163" cy="163" r="12"/><circle cx="263" cy="198" r="10"/><circle cx="316" cy="121" r="12"/><path d="M162 163v-44a19 19 0 0 1 19-19h32m-50 63h-29m131 35v-34a20 20 0 0 1 20-20h31"/></svg>
          <div className="art-note note-top"><span className="art-note-dot" /> Family's words</div>
          <div className="art-note note-bottom"><span className="art-note-dot" /> Findings over time</div>
        </div>
      </div>
      <div className="home-stats">{stats.map(([value, label]) => <div key={label}><b>{value}</b><span>{label}</span></div>)}</div>
    </section>
  );
}
