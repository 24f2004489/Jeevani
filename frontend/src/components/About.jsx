import React from "react";

const STORIES = [
  {
    eyebrow: "A familiar conversation",
    title: "Talk in your own language",
    description: "A weekly call helps caregivers describe what they have noticed, in their own words and language.",
    image: "/images/family-call.png",
    alt: "Line illustration of a mother speaking on the phone while her child looks up at her",
  },
  {
    eyebrow: "Patterns over time",
    title: "Findings become easier to understand",
    description: "AI maps everyday descriptions to recognised clinical terms and tracks changes over time.",
    image: "/images/clinical-patterns.png",
    alt: "Line illustration of a laptop with a voice waveform and checklist",
  },
  {
    eyebrow: "A useful visit",
    title: "A clearer history for doctors",
    description: "The clinician receives a concise, dated history and a helpful next question.",
    image: "/images/doctor-child.png",
    alt: "Line illustration of a doctor speaking with a child",
  },
];

export default function About({ config }) {
  return (
    <div className="about-page">
      <h1>How Jeevani works</h1>
      <p className="about-lede">Families with rare diseases can wait years for answers. Jeevani gathers their story through weekly calls and prepares a clear history for doctors.</p>
      <div className="reference-features">
        {STORIES.map((story, i) => (
          <section className={`reference-feature ${i % 2 ? "is-reversed" : ""}`} key={story.eyebrow}>
            <div className="reference-feature-art"><img src={story.image} alt={story.alt} /></div>
            <div className="reference-feature-copy">
              <p className="eyebrow">{story.eyebrow}</p><h2>{story.title}</h2><p>{story.description}</p>
            </div>
          </section>
        ))}
      </div>
      <aside className="about-safety" role="note" aria-label="Safety notice">
        <h2>Safety notice</h2>
        <ul>
          <li><strong>No diagnosis is given to families.</strong> Diagnosis and treatment stay with the doctor.</li>
          <li><strong>Emergencies are flagged.</strong> Emergency phrases trigger 108 / 112 guidance.</li>
          <li><strong>Answers are confirmed.</strong> Unclear responses are checked before the call ends.</li>
          <li><strong>Family words are retained.</strong> Doctors can review the original description for each finding.</li>
        </ul>
      </aside>
      {config && (
        <aside className="knowledge-note" aria-label="Knowledge base information">
          <strong>Knowledge base</strong>
          <p>HPO {config.kb.hpo_version} · {config.kb.phenotypes.toLocaleString("en-IN")} phenotypes · {config.kb.diseases.toLocaleString("en-IN")} Orphanet diseases.</p>
          <p>Browser speech and an offline multilingual lexicon work without API keys.</p>
        </aside>
      )}
    </div>
  );
}
