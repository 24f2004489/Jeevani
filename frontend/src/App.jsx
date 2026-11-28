import React, { useEffect, useState } from "react";
import { api } from "./api.js";
import Patients from "./components/Patients.jsx";
import PatientView from "./components/PatientView.jsx";
import Brief from "./components/Brief.jsx";
import About from "./components/About.jsx";

function useHashRoute() {
  const [hash, setHash] = useState(window.location.hash || "#/");
  useEffect(() => {
    const on = () => setHash(window.location.hash || "#/");
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash.replace(/^#/, "").split("/").filter(Boolean);
}

export function Logo({ small }) {
  return (
    <a href="#/" className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className={small ? "h-7 w-7" : "h-9 w-9"}>
        <rect width="32" height="32" rx="9" fill="#15803d" />
        <path d="M8 17c3 0 3.2-6.5 7.4-6.5S19.6 21 24 21" stroke="#fff" strokeWidth="2.6" fill="none" strokeLinecap="round" />
      </svg>
      <div className="leading-tight">
        <div className="font-display text-xl text-leaf-900">Jeevani</div>
        {!small && <div className="text-[11px] uppercase tracking-wider text-stone-500">ജീവനി · जीवनी</div>}
      </div>
    </a>
  );
}

function StatusPill({ ok, label, offLabel }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${ok ? "bg-leaf-50 text-leaf-700" : "bg-stone-100 text-stone-500"}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-leaf-500" : "bg-stone-400"}`} />
      {ok ? label : offLabel}
    </span>
  );
}

export default function App() {
  const route = useHashRoute();
  const [config, setConfig] = useState(null);
  const [err, setErr] = useState(null);
  useEffect(() => { api.config().then(setConfig).catch((e) => setErr(e.message)); }, []);

  let page;
  if (route[0] === "patient" && route[2] === "brief") page = <Brief id={route[1]} config={config} />;
  else if (route[0] === "patient") page = <PatientView id={route[1]} config={config} />;
  else if (route[0] === "about") page = <About config={config} />;
  else page = <Patients config={config} />;

  const p = config?.providers;
  return (
    <div className="min-h-screen">
      <header className="no-print sticky top-0 z-20 border-b border-stone-200 bg-white/85 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3">
          <Logo />
          <nav className="hidden items-center gap-6 text-sm font-medium text-stone-600 sm:flex">
            <a href="#/" className="hover:text-leaf-700">Patients</a>
            <a href="#/about" className="hover:text-leaf-700">How it works</a>
          </nav>
          <div className="flex flex-wrap justify-end gap-1.5">
            {p?.wispr && <StatusPill ok label="Wispr Flow ears" />}
            {p && <StatusPill ok={p.sarvam} label="Sarvam voice" offLabel="Browser voice (key not set)" />}
            {p && <StatusPill ok={p.llm} label={`AI: ${p.llm_provider}`} offLabel="Offline lexicon (key not set)" />}
          </div>
        </div>
      </header>
      {err && <div className="mx-auto max-w-7xl px-4 py-6 text-red-700">Cannot reach the Jeevani server: {err}</div>}
      <main>{page}</main>
      <footer className="no-print mx-auto max-w-7xl px-4 py-10 text-xs text-stone-400">
        Clinical decision support only — not a medical diagnosis. Phenotype data: Human Phenotype Ontology
        {config ? ` (${config.kb.hpo_version})` : ""} and Orphanet annotations, CC BY 4.0.
      </footer>
    </div>
  );
}
