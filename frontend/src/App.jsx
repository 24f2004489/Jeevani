import React, { useEffect, useState } from "react";
import { api } from "./api.js";
import Patients from "./components/Patients.jsx";
import PatientView from "./components/PatientView.jsx";
import Brief from "./components/Brief.jsx";
import About from "./components/About.jsx";
import Home from "./components/Home.jsx";
import CheckIn from "./components/CheckIn.jsx";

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
    <a href="#/" className={`wordmark ${small ? "wordmark-small" : ""}`} aria-label="Jeevani home">
      <img className="brand-mark" src="/jeevani-logo-lockup.svg" alt="Jeevani · ജീവനി · जीवनी" />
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
  const [callActive, setCallActive] = useState(false);
  useEffect(() => { api.config().then(setConfig).catch((e) => setErr(e.message)); }, []);

  let page;
  if (route[0] === "patient" && route[2] === "brief") page = <Brief id={route[1]} config={config} />;
  else if (route[0] === "checkin" && route[1]) page = <PatientView id={route[1]} config={config} onCallActiveChange={setCallActive} />;
  else if (route[0] === "patient") page = <PatientView id={route[1]} config={config} onCallActiveChange={setCallActive} />;
  else if (route[0] === "about") page = <About config={config} />;
  else if (route[0] === "patients") page = <Patients id={route[1]} config={config} />;
  else if (route[0] === "checkin") page = <CheckIn />;
  else page = <Home config={config} />;

  const p = config?.providers;
  return (
    <div className="app-shell">
      <header className="app-header no-print">
        <div className="app-header-inner">
          <Logo />
          <nav className="app-nav" aria-label="Main navigation">
            <a href="#/" className={route[0] !== "patients" && route[0] !== "patient" && route[0] !== "about" && route[0] !== "checkin" ? "on" : ""}>Home</a>
            <a href="#/patients" className={route[0] === "patients" || route[0] === "patient" ? "on" : ""}>Patients</a>
            <a href="#/checkin" className={route[0] === "checkin" ? "on" : ""}>Check-in</a>
            <a href="#/about" className={route[0] === "about" ? "on" : ""}>About</a>
          </nav>
          <div className="app-status">
            {callActive && p?.sarvam && <span className="demo-badge">DEMO</span>}
            {callActive && p?.wispr && <StatusPill ok label="Voice integration active" />}
            {callActive && p && <StatusPill ok={p.sarvam} label="Sarvam voice" offLabel="Browser voice (key not set)" />}
            {callActive && p && <StatusPill ok={p.llm} label={`AI: ${p.llm_provider}`} offLabel="Offline lexicon (key not set)" />}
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
