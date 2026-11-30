<div align="center">

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/jeevani-logo-dark.png">
    <img src="docs/jeevani-logo-light.png" alt="Jeevani" width="360">
  </picture>
</p>

**Weekly voice check-ins for undiagnosed rare-disease patients in India**

*A call in the family's own language. A one-page history for the doctor.*

[![Live demo](https://img.shields.io/badge/live%20demo-jeevani--k340.onrender.com-15803d)](https://jeevani-k340.onrender.com)
[![CI](https://github.com/24f2004489/Jeevani/actions/workflows/ci.yml/badge.svg)](https://github.com/24f2004489/Jeevani/actions/workflows/ci.yml)
![Languages](https://img.shields.io/badge/languages-22%20Indian%20%2B%20English-c2410c)
![Diseases](https://img.shields.io/badge/rare%20diseases-4%2C355-1d4ed8)
[![License: MIT](https://img.shields.io/badge/license-MIT-57534e)](LICENSE)

*India Runs on Voice* hackathon (Scaler × Wispr Flow) · Theme: **Healthcare access** · Team **Sector 21**

</div>

## The problem

![For many families in India, a simple question takes years: recurring fevers and multiple hospital visits with no clear answer; 5–7 years to a diagnosis; 70 million Indians live with rare diseases; the cost: years lost to waiting, and some children run out of time](docs/images/problem.png)

A child in a small Kerala town has recurring fevers and missed milestones. Over four years the family visits six hospitals.
Every doctor gets ten minutes and a folder of scattered paper reports, and nobody sees the pattern.

- **About 70 million** people in India live with a rare disease. Most live outside big cities, speak a regional language and use a basic phone.
- **Diagnosis takes 5–7 years**, because the history only exists in what a caregiver can remember and retell at each new hospital.
- **Forms and apps don't reach these families.** They need a smartphone, internet and literacy.

## How Jeevani helps

![Jeevani, from voice to care: 1. a family's voice, just talk in your language; 2. smarter understanding, AI turns symptoms into insights, possible diseases and a doctor brief; 3. better care, from years to months](docs/images/solution.png)

1. **Jeevani calls the family every week** in any of India's **22 scheduled languages**, and code-mixed speech is fine. They just talk: no forms, no app, no reading.
2. **It turns everyday words into precise medical terms.** For example, *"കാലിലെ എല്ലുവേദന കൊണ്ട് രാത്രി കരയുന്നു"* ("cries at night from leg pain") becomes `HP:0002653 Bone pain`, and the family's own words are kept next to it.
3. **It ranks 4,355 Orphanet rare diseases live** and asks the **one question that best narrows the list**.
4. **The doctor gets a one-page brief** before the visit, with:
   - a dated timeline
   - the top candidates, with the features they explain and the features not yet checked
   - confirmatory tests available in India

Jeevani never tells the family a disease name; the doctor always decides.

---

## Try it

**Live demo:** <https://jeevani-k340.onrender.com>. It's on a free server, so the first load after a quiet period takes about 50 seconds.

1. **Open a demo patient:** **Arjun** (Malayalam) or **Rohan** (Hindi). Each has a few weeks of earlier check-ins.
2. **Press Start check-in call and talk.** Use Chrome, and allow the microphone. Jeevani greets you, asks for consent, then asks one short question at a time.
   - **What we know** fills with symptom chips. Hover over a chip to see the family's own words.
   - **Why this question** explains each question, e.g. *"Asking about Night sweats because it best separates Leishmaniasis from Congenital fibrinogen deficiency, 0.70 bits"*.
   - **Live differential** re-ranks the diseases after every answer.
3. **Try these:**
   - **Interrupt it:** talk over Jeevani and it stops speaking.
   - **Say an emergency phrase** such as *"he is unconscious"* or *"ശ്വാസം കിട്ടുന്നില്ല"*. The call ends with 108 / 112 advice and raises a red flag.
   - **Ask "what disease is it?"** Jeevani defers to the doctor.
4. **Open the doctor brief:** timeline, top 3 candidates, tests, and a **Print / PDF** button.

**Staff test mode** (the checkbox under the call panel) lets you type instead of speaking.

## Run it yourself

```bash
git clone https://github.com/24f2004489/Jeevani.git
cd Jeevani
docker compose up --build        # then open http://localhost:8000
```

**No API keys are needed.** Without keys, Jeevani still runs the whole flow:
- **Speech:** the browser's own speech recognition and voice.
- **Understanding:** an offline word list covering many Indian languages.
- **Reasoning:** the full disease ranking, which runs locally.

Copy `.env.example` to `.env` to switch on the full experience; see [Configuration](#configuration).

<details>
<summary>Local development without Docker</summary>

```bash
# backend (Python 3.12+)
pip install -r backend/requirements.txt
python -m uvicorn app.main:app --app-dir backend --reload --port 8000

# frontend (Node 22+), in another terminal: hot reload on :5173, proxies /api to :8000
cd frontend && npm install && npm run dev
```
</details>

## How it works

![Jeevani technical pipeline: voice in, speech to text, understand, reason, speak and record](docs/images/pipeline.png)

| Stage | What happens | Code |
|---|---|---|
| **Voice in** | Browser microphone with voice-activity detection and barge-in, sending 16 kHz WAV; or a real phone call | `frontend/src/voice.js`, `backend/app/phone_el.py` |
| **Speech → text** | Sarvam Saaras v3 (22 languages, auto-detect, code-mixing); optional Wispr Flow API with call context; browser speech fallback | `backend/app/providers.py` |
| **Understand** | `sarvam-105b` returns JSON: yes/no/unsure, symptoms, lab values, consent, emergency. A multilingual word list and lab rules (e.g. Hb < 11 → anaemia) act as a safety net. Every label is matched to the real HPO ontology (19,178 terms) | `backend/app/extract.py` |
| **Reason** | Bayesian differential over the HPO graph across 4,355 Orphanet diseases; the next question is the one with the highest expected information gain | `backend/app/kb.py` |
| **Speak & record** | The LLM writes a short yes/no question in the family's language and Sarvam Bulbul v3 speaks it. SQLite stores every turn, and the doctor brief is built from the database | `backend/app/dialogue.py`, `backend/app/brief.py` |

### The ranking model
- **Feature frequencies:** each disease's annotated features carry a frequency from Orphanet/HPO (obligate → very rare).
- **Inheritance up the tree:** each frequency also applies to all the broader ancestors of that feature in the HPO graph.
- **Partial matches:** a reported symptom is explained by the most specific feature it shares with the disease, discounted by the specificity lost (an information-content gap).
- **Absent features:** symptoms the family says are absent lower the score of diseases where that feature is common.

### Choosing the next question
- Jeevani simulates a *yes* and a *no* for every candidate symptom and asks the one expected to reduce uncertainty over the leading diseases the most.
- It only asks about things a family can notice at home. The LLM filters out anything that needs a scan or a lab test.
- **Speculative turn planning:** while the caregiver is still answering, Jeevani prepares the next question and its audio for both a *yes* and a *no*, so a yes/no reply comes back in about 2 seconds.

### The call, step by step
greeting → consent → "how has he been this week?" → up to 5 adaptive questions → lab values read aloud → read-back → close

## Real phone calls

For families without a smartphone, Jeevani calls any Indian phone through an **ElevenLabs voice agent on an Exotel +91 number**:
1. **Before dialling:** the engine picks the 4 most informative questions for this patient, one per body system, and writes them in the family's language.
2. **During the call:** the agent asks them, with the same consent, emergency and no-diagnosis rules.
3. **After the call:** the transcript is pulled back, the findings are extracted, and the ranking and doctor brief update.

To set it up, run `python backend/scripts/create_elevenlabs_agent.py` and set the three `ELEVENLABS_*` variables.

## Benchmark on real patients

We tested the ranker on **1,000 published case reports** from the GA4GH phenopacket-store (release 0.1.27). Each case has real HPO phenotypes and a confirmed diagnosis. The ranker considered **all 8,463 OMIM diseases** in the HPO release, using the same model as the app.

| Setting | Top-1 | Top-3 | Top-10 | Median rank |
|---|---|---|---|---|
| Full case record | **58.8%** | 68.3% | 75.8% | **1** |
| First call: only 3 symptoms known | 38.5% | 52.1% | 64.2% | 3 |
| … after 5 Jeevani questions (simulated caregiver) | 40.6% | 54.6% | 65.6% | 3 |

- **Simulated caregiver:** in the last row the answers come from the case report itself, and features the report does not list count as "no".
- **Tuning:** the three model parameters were tuned on a separate random sample of 250 cases.
- **Why weekly calls matter:** each call adds evidence, which moves a patient from the "3 symptoms" row toward the "full record" row.

```bash
curl -LO https://github.com/monarch-initiative/phenopacket-store/releases/download/0.1.27/all_phenopackets.zip
python backend/scripts/benchmark.py all_phenopackets.zip 1000 5
CLOSED_WORLD=1 python backend/scripts/benchmark.py all_phenopackets.zip 1000 5
```

## Languages

| | |
|---|---|
| **Understood (speech-to-text)** | All 22 scheduled languages + English: Assamese, Bengali, Bodo, Dogri, Gujarati, Hindi, Kannada, Kashmiri, Konkani, Maithili, Malayalam, Manipuri, Marathi, Nepali, Odia, Punjabi, Sanskrit, Santali, Sindhi, Tamil, Telugu, Urdu |
| **Spoken with a native voice** | Bengali, English, Gujarati, Hindi, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu |
| **Spoken with the closest-script voice** | The other 11 languages. They are labelled "approximate voice", and the text is always shown on screen. |

## Safety by design
- **No diagnosis to families.** Diagnosis and treatment questions are passed to the doctor.
- **Emergency words** in many languages end the call with *"go to the nearest hospital, or call 108 / 112"* and raise a red flag on the dashboard.
- **Consent first.** If the family says no, nothing is saved.
- **Checking understanding:** Jeevani reads back what it understood before closing, and asks unclear answers again.
- **Verifiable for the doctor:** every symptom on the brief carries the caregiver's own words, and lab values are flagged for checking against the report.
- **Call drops:** every completed turn is saved straight away.

## Configuration

Every variable is optional; see [`.env.example`](.env.example).

| Variable | Enables |
|---|---|
| `SARVAM_API_KEY` | Saaras v3 speech-to-text, Bulbul v3 voice, translation, `sarvam-105b` understanding |
| `WISPR_API_KEY` | Wispr Flow Voice API as the speech-to-text engine, with Sarvam as fallback |
| `HF_TOKEN`, `HF_MODEL` | Backup LLM (Llama-3.3-70B via Hugging Face) |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_PHONE_NUMBER_ID`, `JEEVANI_ELEVENLABS_AGENT_ID` | Real phone calls on an Indian number |
| `TWILIO_*`, `PUBLIC_BASE_URL` | Alternative phone calls through Twilio |
| `JEEVANI_DB` | SQLite path (default `/data/jeevani.db` in Docker) |

**Deploying:** `render.yaml` deploys to Render's free plan in one click. Any host that runs a Dockerfile works.

## Project structure

```
backend/
  app/
    main.py          FastAPI routes; serves the built frontend
    kb.py            Knowledge base, Bayesian ranker, information-gain question picker
    dialogue.py      Call state machine, localisation, voice, speculative prefetch
    extract.py       LLM + lexicon understanding, HPO grounding, lab rules, emergency detection
    providers.py     Sarvam, Wispr, Hugging Face (each degrades gracefully without a key)
    phone_el.py      Real phone calls via ElevenLabs + Exotel
    telephony.py     Phone-call routes (ElevenLabs or Twilio)
    brief.py         Doctor brief
    seed.py          Demo patients
    kb/kb.json.gz    Compact knowledge base built from the official HPO release
  scripts/           build_kb.py · benchmark.py · create_elevenlabs_agent.py
  tests/             55 offline tests (ranker, extraction, API, safety rules)
frontend/            React 18 + Tailwind (Vite): call screen, live differential, doctor brief
benchmark/           Saved benchmark results
docs/                README images (+ make_diagrams.py for the pipeline figure)
```

## Tests

```bash
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
cd backend && ruff check . && pytest -q
```

The tests run fully offline. They cover:
- ranking (Gaucher is in the top 3 from its hallmark features)
- absent-answer penalties and information-gain questions
- lab rules and emergency words in several languages
- a complete no-key check-in call, consent refusal, and emergency handling

CI on every push also builds the frontend and checks that the Docker image starts without any keys.

## Roadmap
- **Family link:** a call page the caregiver opens from a WhatsApp / SMS link.
- **Missed-call flow:** the family calls the +91 number and Jeevani calls back.
- **Pilot:** one Centre of Excellence for rare diseases (NPRD 2021), measuring call completion, brief usefulness and time to the right test.
- **Integrations:** ABDM health-record export of the doctor brief, and clinician review of extracted symptoms.

## Data and licences
- **Human Phenotype Ontology and annotations:** release 2026-09-02, including Orphanet annotations (CC BY 4.0). <https://hpo.jax.org>
- **GA4GH phenopacket-store:** used for evaluation only. <https://github.com/monarch-initiative/phenopacket-store>
- **Licence:** the code is MIT-licensed; see [LICENSE](LICENSE).

> Jeevani is clinical decision support for doctors, not a diagnostic device. People in the README images are illustrative.

<div align="center">
<sub>Built by voice with <b>Wispr Flow</b> · for a billion voices</sub>
</div>
