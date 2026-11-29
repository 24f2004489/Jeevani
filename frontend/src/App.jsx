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
    <a href="#/" className={`wordmark ${small ? "wordmark-small" : ""}`}>
      <div>
        <div className="wordmark-name">Jeevani</div>
        {!small && <div className="wordmark-native native">ജീവനി · जीवनी</div>}
      </div>
    </a>
  );
}

function StatusPill({ ok, label, offLabel }) {
  return (
    <span className={`status-label ${ok ? "is-on" : ""}`}>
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
    <div className="app-shell">
      <header className="app-header no-print">
        <div className="app-header-inner">
          <Logo />
          <nav className="app-nav">
            <a href="#/" className="hover:text-leaf-700">Patients</a>
            <a href="#/about" className="hover:text-leaf-700">How it works</a>
          </nav>
          <div className="app-status">
            {p?.wispr && <StatusPill ok label="Voice integration active" />}
            {p && <StatusPill ok={p.sarvam} label="Sarvam voice" offLabel="Browser voice (key not set)" />}
            {p && <StatusPill ok={p.llm} label={`AI: ${p.llm_provider}`} offLabel="Offline lexicon (key not set)" />}
          </div>
        </div>
      </header>
      {err && <div className="app-error">Cannot reach the Jeevani server: {err}</div>}
      <main>{page}</main>
      <footer className="app-footer no-print">
        Clinical decision support only — not a medical diagnosis. Phenotype data: Human Phenotype Ontology
        {config ? ` (${config.kb.hpo_version})` : ""} and Orphanet annotations, CC BY 4.0.
      </footer>
    </div>
  );
}
