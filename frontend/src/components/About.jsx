import React from "react";

const STEPS = [
  ["Call", "Every week Jeevani calls the caregiver, greets them in their language and asks for consent. Basic phone or browser — no app, no literacy needed."],
  ["Listen", "Sarvam Saaras transcribes speech in all 22 scheduled languages, including code-mixed Manglish and Hinglish."],
  ["Understand", "An LLM turns everyday words (‘kaichal’, ‘not walking yet’) into precise Human Phenotype Ontology terms. Every term is grounded in the real ontology and kept with the family's own words."],
  ["Reason", "A Bayesian model over the HPO graph scores every Orphanet disease, using how often each feature occurs in each disease, and penalising features the family says are absent."],
  ["Ask smart", "The next question is the plain-language symptom with the highest expected information gain — the one that best separates the leading candidates."],
  ["Brief", "Before the visit, the doctor gets one page: a dated timeline, top candidates with matching and missing features, and confirmatory tests."],
];

export default function About({ config }) {
  return (
    <div className="about-page">
      <h1>How Jeevani works</h1>
      <p>
        India has an estimated 70 million people living with a rare disease, and families often wait 5–7 years for a
        diagnosis. The history that would reveal the pattern exists only in what a caregiver can say. Jeevani collects it,
        by voice, every week.
      </p>
      <div className="about-steps">
        {STEPS.map(([t, d], i) => (
          <div key={t} className="about-step">
            <div className="about-step-index">0{i + 1}</div>
            <h2>{t}</h2>
            <p>{d}</p>
          </div>
        ))}
      </div>
      <div className="about-safety">
        <h2>Safety by design</h2>
        <ul>
          <li>Never names a disease or a probability to the family; diagnosis and treatment questions are deferred to the doctor.</li>
          <li>Emergency words in any supported language stop the call with 108 / 112 advice and raise a red flag.</li>
          <li>Unclear answers are asked again; the call reads back what it understood before closing.</li>
          <li>Every phenotype on the brief carries the caregiver's verbatim words so the doctor can verify it.</li>
        </ul>
      </div>
      {config && (
        <p className="knowledge-note">
          Knowledge base: HPO {config.kb.hpo_version}, {config.kb.phenotypes.toLocaleString("en-IN")} phenotypes,{" "}
          {config.kb.diseases.toLocaleString("en-IN")} Orphanet diseases. Works without API keys using browser speech and an
          offline multilingual lexicon; adds Sarvam voice and LLM understanding when keys are set.
        </p>
      )}
    </div>
  );
}
