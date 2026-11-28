# Jeevani: weekly voice check-ins for undiagnosed rare-disease patients

> *India Runs on Voice* hackathon (Scaler × Wispr Flow) · Theme: **Healthcare access**

A child in a small Kerala town has recurring fevers and missed milestones. Over four years the family visits six hospitals. Every doctor gets ten minutes and a folder of scattered paper reports, and nobody sees the pattern.

Jeevani is built to change that. It works in four steps:
1. **It calls the family every week** in their own language: any of India's **22 scheduled languages**, plus English, code-mixed speech welcome.
2. **It turns everyday words into precise clinical phenotypes.** For example, *"കാലിലെ എല്ലുവേദന കൊണ്ട് രാത്രി കരയുന്നു"* ("cries at night from leg pain") becomes `HP:0002653 Bone pain`.
3. **It ranks 4,355 Orphanet rare diseases live** and asks the one question that best narrows the list.
4. **It gives the doctor a one-page brief** before the next visit.

The family only ever talks. There are no forms and no app, and they don't need to be able to read.

---

## Run it (one command)

```bash
docker compose up --build
# open http://localhost:8000
```

**No API keys are needed to start.** Without keys, Jeevani uses three fallbacks:
- **Speech:** the browser's own speech recognition and speech synthesis.
- **Understanding:** an offline multilingual lexicon (English / Hindi / Malayalam / Tamil / Telugu / Kannada / Bengali and more) instead of the LLM.
- **Reasoning:** the full disease ranking engine, which runs locally.

Use Chrome for the browser-speech mode.

Add keys for the full experience. Copy `.env.example` to `.env` and fill in the keys:

| Key | Enables |
|---|---|
| `SARVAM_API_KEY` | Saaras v3 speech-to-text (22 languages + auto-detect), Bulbul v3 voice, translation, `sarvam-105b` understanding |
| `WISPR_API_KEY` | Wispr Flow Voice API as the speech-to-text engine (cleans fillers and self-corrections, uses the question just asked as context); Sarvam stays as fallback |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_PHONE_NUMBER_ID`, `JEEVANI_ELEVENLABS_AGENT_ID` | **Real phone calls to any Indian phone** (ElevenLabs agent on an Exotel +91 number). Jeevani plans the highest-information questions in the family's language before dialling, then extracts findings from the transcript after the call |
| `HF_TOKEN` | Backup LLM (Llama-3.3-70B via Hugging Face) |

If a feature needs a key that is missing, the header shows "key not set" and the app degrades gracefully.

## What to try
1. Open **Arjun** (Malayalam) or **Rohan** (Hindi). Each has a few weeks of earlier check-ins.
2. Press **Start check-in call** and just talk.

During the call:
- Jeevani greets the family, asks for consent, then asks one short question at a time.
- On the right, *What we know* fills with phenotype chips. Hover over a chip to see the family's own words.
- *Why this question* explains each question, e.g. "Night sweats separates Leishmaniasis from Congenital fibrinogen deficiency (0.70 bits)".
- *Live differential* re-ranks the diseases after every answer.

Things worth trying yourself:
- **Barge-in:** talk over Jeevani and it stops speaking.
- **Emergencies:** say an emergency phrase ("he is unconscious", "ശ്വാസം കിട്ടുന്നില്ല"). The call stops with 108 / 112 advice and a red flag is raised.
- **Diagnosis questions:** ask "what disease is it?" Jeevani never names a disease to the family.

3. Click **Open doctor brief**. It has:
   - a dated timeline in the family's words
   - the top 3 candidates, with the features they explain and the features not yet checked
   - confirmatory tests available in India
   - a **Print / PDF** button

**Staff test mode** (a checkbox under the call panel) lets you type instead of speaking, for noisy rooms.

## How it works, in one picture

```mermaid
flowchart LR
    A["👩‍👦 Family at home<br/>(any Indian language)"] -->|"Every week Jeevani calls<br/>and asks simple questions"| B["🗣️ Family just talks<br/>'He had fever twice,<br/>his legs hurt at night'"]
    B --> C["🧠 Jeevani understands<br/>and notes each symptom<br/>in medical terms"]
    C --> D["🔍 Compares with<br/>4,355 rare diseases"]
    D -->|"Picks the one question<br/>that helps most"| A
    D --> E["📄 One-page brief<br/>for the doctor"]
    E --> F["👩‍⚕️ Doctor sees the whole<br/>history before the visit"]
    B -.->|"Danger words<br/>e.g. 'not breathing'"| G["🚨 'Go to hospital now /<br/>call 108 or 112'<br/>+ red flag for doctor"]

    style A fill:#fff7ed,stroke:#ea580c
    style F fill:#f0fdf6,stroke:#15803d
    style G fill:#fee2e2,stroke:#dc2626
```

The family never fills a form, never types, and is never told a disease name. Only the doctor sees the
candidates, with the family's own words next to every symptom.

## Technical pipeline

```mermaid
flowchart TB
    subgraph IN["1 · Voice in"]
        direction LR
        MIC["Browser mic<br/>VAD + barge-in<br/>16 kHz WAV"]
        PHONE["Real phone call<br/>ElevenLabs agent<br/>on Exotel +91 number"]
    end

    subgraph STT["2 · Speech to text"]
        direction LR
        WISPR["Wispr Flow API<br/>(optional, with call context)"]
        SARV["Sarvam Saaras v3<br/>22 languages + auto-detect"]
        WEB["Browser SpeechRecognition<br/>(no-key fallback)"]
    end

    subgraph NLU["3 · Understanding"]
        direction LR
        LLM["sarvam-105b → JSON<br/>intent · symptoms · labs<br/>emergency · diagnosis question<br/>(HF Llama-3.3 backup)"]
        LEX["Multilingual lexicon<br/>yes/no · colloquial symptoms<br/>emergency words"]
        LAB["Lab rules<br/>Hb < 11 → Anaemia<br/>Plt < 150k → Thrombocytopenia"]
        GROUND["HPO grounding<br/>exact / fuzzy match on<br/>19,178 terms + synonyms"]
        LLM --> GROUND
        LEX --> GROUND
        LAB --> GROUND
    end

    subgraph REASON["4 · Reasoning (backend/app/kb.py)"]
        direction LR
        KB[("Knowledge base<br/>HPO 2026-09-02<br/>4,355 Orphanet diseases<br/>~116k frequency-weighted links")]
        RANK["Bayesian differential<br/>IC-discounted ancestor matching<br/>+ absent-feature penalty"]
        IG["Next question =<br/>max expected information gain<br/>over top-20, askable at home"]
        KB --> RANK --> IG
    end

    subgraph OUT["5 · Voice out & records"]
        direction LR
        Q["Question writer<br/>LLM: plain yes/no question<br/>in caller's language"]
        TTS["Sarvam Bulbul v3 voice<br/>11 native + 11 nearest-script<br/>(browser speech fallback)"]
        DB[("SQLite<br/>patients · calls · turns<br/>observations · labs · flags")]
        BRIEF["Doctor brief<br/>timeline · top-3 · tests<br/>verbatim quotes · PDF"]
    end

    MIC --> WISPR & SARV & WEB
    PHONE -->|"transcript after call"| LLM
    WISPR --> LLM
    SARV --> LLM
    WEB --> LEX
    GROUND -->|"present / absent HPO terms"| DB
    DB --> RANK
    IG --> Q --> TTS -->|"next turn"| MIC
    IG -.->|"pre-call question plan"| PHONE
    RANK --> BRIEF
    DB --> BRIEF
    LLM -.->|"emergency"| FLAG["🚨 108/112 + red flag"]
```

**Main files:**
- **Dialogue** (`backend/app/dialogue.py`): a state machine running greeting → consent → open question → adaptive questions → labs → read-back → close.
- **Speculative prefetch:** while the caregiver answers, the next question's text and audio are prepared for both a yes and a no answer.
- **Real phone calls** (`backend/app/phone_el.py`).
- **Speech providers** (`backend/app/providers.py`).

**The ranking model** (`backend/app/kb.py`):
- **Disease feature frequencies.** Each disease's annotated features have a frequency taken from Orphanet/HPO (obligate, very frequent, frequent, occasional, very rare).
- **Inheritance up the ontology.** Each frequency also applies to all the broader ancestors of that feature in the HPO graph.
- **Partial matches.** A reported phenotype is explained by the most specific feature it shares with the disease. The match is discounted by how much specificity is lost (an information-content gap).
- **Features the family says are absent** lower the score of diseases where that feature is common.

**Choosing the next question:**
- Jeevani simulates both a "yes" and a "no" answer for every candidate symptom.
- It asks the symptom whose answer is expected to reduce the uncertainty over the leading diseases the most (expected entropy reduction).
- It only asks things a family member can actually notice at home. Questions that need a scan or a lab test are filtered out by the LLM.

**Speculative turn planning:** while the caregiver is still answering, Jeevani prepares the next question and its audio for both a *yes* and a *no*. A yes/no reply therefore comes back in about 2 seconds.

## Benchmark on real patients

Script: `backend/scripts/benchmark.py`.

We tested the ranker on **1,000 published case reports** from the GA4GH phenopacket-store (release 0.1.27). Each case has real HPO phenotypes and a confirmed diagnosis. The ranker considered **all 8,463 OMIM diseases** in the HPO release, using the same model the app uses.

| Setting | Top-1 | Top-3 | Top-10 | Median rank |
|---|---|---|---|---|
| Full case record | **58.8%** | 68.3% | 75.8% | **1** |
| First call: only 3 symptoms known | 38.5% | 52.1% | 64.2% | 3 |
| … after 5 Jeevani questions (simulated caregiver) | 40.6% | 54.6% | 65.6% | 3 |

How to read this:
- **Simulated caregiver:** for the last row, the answers come from the case report itself. Features the report does not list count as "no" (`CLOSED_WORLD=1`).
- **Tuning:** the three model parameters were tuned on a separate random sample of 250 cases.
- **Why weekly calls matter:** each call adds evidence, which moves the ranking from the "3 symptoms" row toward the "full record" row.

To reproduce:
```bash
pip install -r backend/requirements.txt
curl -LO https://github.com/monarch-initiative/phenopacket-store/releases/download/0.1.27/all_phenopackets.zip
python backend/scripts/benchmark.py all_phenopackets.zip 1000 5
CLOSED_WORLD=1 python backend/scripts/benchmark.py all_phenopackets.zip 1000 5
```

## Languages

| | Languages |
|---|---|
| **Heard natively (speech-to-text)** | All 22 scheduled languages + English: Assamese, Bengali, Bodo, Dogri, Gujarati, Hindi, Kannada, Kashmiri, Konkani, Maithili, Malayalam, Manipuri, Marathi, Nepali, Odia, Punjabi, Sanskrit, Santali, Sindhi, Tamil, Telugu, Urdu |
| **Spoken with a native voice** | Bengali, English, Gujarati, Hindi, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu |
| **Spoken with the closest-script voice** (marked "approximate voice"; the text is always shown on screen) | The other 11. Devanagari-script languages use the Hindi or Marathi voice. Assamese and Manipuri use the Bengali voice. Urdu, Kashmiri, Sindhi and Santali are first written out in Devanagari script, keeping the original words, and then read with the Hindi voice. |

## Safety
- **No diagnosis to families.** The agent never names a disease or a probability to the family. Questions about diagnosis or treatment are passed to the doctor.
- **Emergencies.** Emergency phrases in many languages end the call with *"go to the nearest hospital, or call 108 / 112"* and raise a red flag on the dashboard.
- **Consent first.** The agent asks for consent before recording anything. If the family says no, nothing is saved.
- **Checking understanding.** The agent reads back what it understood before ending the call. Unclear answers are asked again.
- **Verifiable for the doctor.** Every phenotype on the brief carries the caregiver's verbatim words. Lab values read aloud are flagged for checking against the report.
- **Call drops.** Every completed turn is saved straight away, so nothing is lost if the call drops.

## Project layout
```
backend/app/
  main.py        FastAPI routes; serves the built frontend
  kb.py          HPO/Orphanet knowledge base, Bayesian ranker, information-gain question picker
  dialogue.py    Call state machine, localisation, voice, speculative prefetch
  extract.py     LLM + lexicon understanding, HPO grounding, lab rules, emergency detection
  providers.py   Sarvam (STT / TTS / translate / LLM), Hugging Face fallback
  brief.py       Doctor brief
  kb/kb.json.gz  Compact knowledge base built from the official HPO release
backend/scripts/
  build_kb.py    Rebuilds kb.json.gz from hp.json + phenotype.hpoa
  benchmark.py   Phenopacket evaluation
frontend/        React + Tailwind (Vite)
```

## Data and licences
- **Human Phenotype Ontology and annotations:** release 2026-09-02, including Orphanet annotations (CC BY 4.0). <https://hpo.jax.org>
- **GA4GH phenopacket-store:** used for evaluation only. <https://github.com/monarch-initiative/phenopacket-store>

Jeevani is clinical decision support for doctors, not a diagnostic device.

Built by voice with Wispr Flow.
