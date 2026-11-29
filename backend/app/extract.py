"""Turn a caregiver's spoken answer (any Indian language) into structured HPO observations.

Path A (LLM available): one JSON call understands the answer natively (code-mixed speech,
idioms, negation), proposes HPO labels, then we ground every label in the real ontology.
Path B (no keys): multilingual colloquial lexicon + yes/no words + fuzzy match on English.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process

from . import providers
from .kb import KB
from .languages import get as lang

# ---- emergency red flags (checked before anything else, in every language we know) ----
EMERGENCY = [
    # en
    "can't breathe", "cannot breathe", "not breathing", "unconscious", "fainted", "blue lips",
    "fitting now", "having a fit", "seizure now", "chest pain", "not waking", "too much bleeding",
    # hi / ur (romanised + script)
    "saans nahi", "sans nahi", "behosh", "बेहोश", "सांस नहीं", "साँस नहीं", "दौरा पड़", "होंठ नीले",
    "بے ہوش", "سانس نہیں",
    # ml
    "ശ്വാസം കിട്ടുന്നില്ല", "ബോധമില്ല", "ബോധം പോയി", "ഫിറ്റ്സ് വരുന്നു", "അപസ്മാരം വരുന്നു",
    # ta / te / kn / bn / mr
    "மூச்சு விட முடியவில்லை", "மயக்கம்", "ఊపిరి ఆడటం లేదు", "స్పృహ లేదు",
    "ಉಸಿರಾಡಲು ಆಗುತ್ತಿಲ್ಲ", "ಪ್ರಜ್ಞೆ ಇಲ್ಲ", "শ্বাস নিতে পারছে না", "অজ্ঞান", "बेशुद्ध", "श्वास घेता येत नाही",
]

YES = ["yes", "yeah", "yep", "haan", "han", "ha ", "ji", "हाँ", "हां", "जी", "അതെ", "ഉണ്ട്", "ശരി",
       "ஆம்", "ஆமா", "இருக்கு", "అవును", "ఉంది", "ಹೌದು", "ಇದೆ", "হ্যাঁ", "হাঁ", "আছে", "होय", "हो",
       "હા", "ਹਾਂ", "ହଁ", "ہاں", "جی"]
NO = ["no", "nope", "not", "never", "nahi", "nahin", "नहीं", "ना", "ഇല്ല", "അല്ല", "இல்லை", "లేదు",
      "కాదు", "ಇಲ್ಲ", "ಅಲ್ಲ", "না", "নেই", "नाही", "નથી", "ના", "ਨਹੀਂ", "ନାହିଁ", "نہیں"]

# colloquial -> HPO (used without keys, and as a safety net with keys)
LEXICON = {
    "HP:0001945": ["fever", "bukhar", "बुखार", "ताप", "പനി", "காய்ச்சல்", "జ్వరం", "ಜ್ವರ", "জ্বর", "તાવ", "ਬੁਖਾਰ", "ଜ୍ୱର", "بخار"],
    "HP:0001250": ["fits", "fit", "seizure", "convulsion", "mirgi", "दौरा", "मिर्गी", "ഫിറ്റ്സ്", "അപസ്മാരം", "ജന്നി", "வலிப்பு", "ఫిట్స్", "మూర్ఛ", "ಮೂರ್ಛೆ", "ফিট", "খিঁচুনি", "झटके", "آکڑن", "مرگی"],
    "HP:0002013": ["vomit", "vomiting", "ulti", "उल्टी", "छर्दी", "ഛർദ്ദി", "വാള്", "வாந்தி", "వాంతి", "ವಾಂತಿ", "বমি", "उलटी", "ઉલટી", "ਉਲਟੀ", "قے"],
    "HP:0012735": ["cough", "khansi", "खांसी", "खाँसी", "ചുമ", "இருமல்", "దగ్గు", "ಕೆಮ್ಮು", "কাশি", "खोकला", "ઉધરસ", "ਖੰਘ", "کھانسی"],
    "HP:0002094": ["breathless", "short of breath", "saans phool", "सांस फूल", "ശ്വാസം മുട്ടൽ", "മൂച്ച്", "மூச்சு திணறல்", "ఆయాసం", "ದಮ್ಮು", "শ্বাসকষ্ট", "دم پھول"],
    "HP:0000952": ["jaundice", "yellow eyes", "yellow skin", "piliya", "पीलिया", "മഞ്ഞപ്പിത്തം", "மஞ்சள் காமாலை", "కామెర్లు", "ಕಾಮಾಲೆ", "জন্ডিস", "কাবিল", "कावीळ", "یرقان"],
    "HP:0001744": ["big spleen", "enlarged spleen", "spleen swelling", "പ്ലീഹ വീക്കം", "तिल्ली बढ़", "تلی بڑھ"],
    "HP:0002240": ["big liver", "enlarged liver", "liver swelling", "കരൾ വീക്കം", "जिगर बढ़", "लिवर बढ़", "கல்லீரல் வீக்கம்"],
    "HP:0001263": ["not walking", "late walking", "delayed milestones", "development delay", "ठीक से चल नहीं", "चलना देर", "നടക്കാൻ വൈകി", "നടക്കുന്നില്ല", "நடக்கவில்லை", "నడవడం లేదు"],
    "HP:0000750": ["not talking", "speech delay", "late speech", "बोलता नहीं", "बोल नहीं", "സംസാരിക്കുന്നില്ല", "பேசவில்லை", "మాట్లాడటం లేదు"],
    "HP:0001324": ["weakness", "weak muscles", "kamzori", "कमजोरी", "ക്ഷീണം", "ബലക്കുറവ്", "பலவீனம்", "బలహీనత", "ದೌರ್ಬಲ್ಯ", "দুর্বলতা", "کمزوری"],
    "HP:0002653": ["bone pain", "हड्डी में दर्द", "हड्डियों में दर्द", "എല്ലുവേദന", "എല്ല് വേദന", "எலும்பு வலி", "ఎముకల నొప్పి", "হাড়ে ব্যথা"],
    "HP:0001903": ["anaemia", "anemia", "low hemoglobin", "low blood", "khoon ki kami", "खून की कमी", "വിളർച്ച", "ரத்த சோகை", "రక్తహీనత", "ರಕ್ತಹೀನತೆ", "রক্তাল্পতা", "خون کی کمی"],
    "HP:0001508": ["not gaining weight", "weight not increasing", "failure to thrive", "वजन नहीं बढ़", "ഭാരം കൂടുന്നില്ല", "எடை கூடவில்லை", "బరువు పెరగడం లేదు"],
    "HP:0002019": ["constipation", "kabz", "कब्ज", "മലബന്ധം", "மலச்சிக்கல்", "మలబద్ధకం"],
    "HP:0002014": ["diarrhea", "diarrhoea", "loose motion", "dast", "दस्त", "വയറിളക്കം", "வயிற்றுப்போக்கு", "విరేచనాలు"],
    "HP:0002027": ["stomach pain", "abdominal pain", "pet dard", "पेट दर्द", "വയറുവേദന", "வயிற்று வலி", "కడుపు నొప్పి"],
    "HP:0002315": ["headache", "sir dard", "सिर दर्द", "തലവേദന", "தலைவலி", "తలనొప్పి"],
    "HP:0000505": ["can't see", "poor vision", "vision problem", "दिखाई नहीं", "കാഴ്ച കുറവ്", "பார்வை குறைவு"],
    "HP:0000365": ["can't hear", "hearing loss", "deaf", "सुनाई नहीं", "കേൾവി കുറവ്", "காது கேட்கவில்லை"],
    "HP:0001263_": [],
    "HP:0002650": ["curved back", "scoliosis", "रीढ़ टेढ़ी", "നട്ടെല്ല് വളഞ്ഞ"],
    "HP:0001371": ["stiff joints", "joint contracture", "जोड़ अकड़", "സന്ധികൾ മടക്കാനാവുന്നില്ല"],
    "HP:0001369": ["joint pain", "joint swelling", "जोड़ों में दर्द", "സന്ധിവേദന", "மூட்டு வலி"],
    "HP:0000988": ["rash", "skin rash", "दाने", "चकत्ते", "തിണർപ്പ്", "തടിപ്പ്", "தடிப்பு"],
    "HP:0001892": ["bleeding", "bruising", "bleeds easily", "खून बहना", "नील पड़", "രക്തസ്രാവം", "ചതവ്", "ரத்தப்போக்கு"],
    "HP:0002360": ["sleep problem", "can't sleep", "नींद नहीं", "ഉറക്കമില്ല", "தூக்கம் இல்லை"],
    "HP:0000718": ["aggressive", "angry", "गुस्सा", "ദേഷ്യം"],
    "HP:0001256": ["slow learner", "learning problem", "intellectual disability", "पढ़ाई में कमजोर", "പഠിക്കാൻ ബുദ്ധിമുട്ട്"],
    "HP:0002151": ["frequent falls", "falls often", "बार बार गिर", "ഇടക്കിടെ വീഴുന്നു", "அடிக்கடி விழு"],
    "HP:0002020": ["reflux", "acidity", "एसिडिटी", "പുളിച്ചുതികട്ടൽ"],
    "HP:0000083": ["kidney problem", "kidney failure", "किडनी", "വൃക്ക"],
    "HP:0001637": ["heart problem", "heart disease", "दिल की बीमारी", "ഹൃദ്രോഗം"],
}
LEXICON.pop("HP:0001263_", None)


# Deterministic lab rules (paediatric-safe thresholds kept conservative); value must be read back
LAB_RULES = [
    (r"h(a)?emoglobin|(?<![a-z])hb(?![a-z])|hgb", lambda v: v < 11, "HP:0001903"),  # anaemia
    (r"platelet|plt", lambda v: (v * 1000 if v < 1000 else v) < 150000, "HP:0001873"),  # thrombocytopenia
    (r"wbc|white|tlc|leu[ck]ocyte", lambda v: (v * 1000 if v < 100 else v) < 4000, "HP:0001882"),  # leukopenia
    (r"bilirubin", lambda v: v > 1.5, "HP:0002904"),                         # hyperbilirubinaemia
    (r"sgpt|alt|sgot|ast|transaminase", lambda v: v > 60, "HP:0002910"),  # elevated transaminases
    (r"ferritin", lambda v: v > 400, "HP:0003281"),                          # high ferritin
    (r"ck|cpk|creatine kinase", lambda v: v > 300, "HP:0003236"),        # high CK
    (r"creatinine", lambda v: v > 1.3, "HP:0003259"),
    (r"glucose|sugar", lambda v: v < 60, "HP:0001943"),                      # hypoglycaemia
]

DIAGNOSIS_QUESTIONS = re.compile(
    r"\bwhat (?:disease|illness|condition)\b|\bwhat does .{1,40} have\b|\bwhat is .{1,30} diagnosis\b|"
    r"\bwhich disease\b|\bdiagnos(?:is|e)\b|എന്ത് രോഗം|ഏത് രോഗം|എന്താണ് രോഗം",
    re.I,
)
TREATMENT_QUESTIONS = re.compile(
    r"\bwhat (?:medicine|medication|drug|tablet|treatment)\b|\bwhich (?:medicine|drug|treatment)\b|"
    r"\bhow (?:should|can) (?:i|we) treat\b|\bshould .{1,30} take\b|മരുന്ന് കൊടുക്കണം|ഏത് മരുന്ന്|എന്ത് മരുന്ന്|ചികിത്സ",
    re.I,
)


def classify_question(text: str) -> str | None:
    if TREATMENT_QUESTIONS.search(text):
        return "treatment"
    if DIAGNOSIS_QUESTIONS.search(text):
        return "diagnosis"
    return None


def interpret_lab(test: str, value: str) -> str | None:
    m = re.search(r"[\d.]+", value.replace(",", ""))
    if not m:
        return None
    try:
        v = float(m.group(0))
    except ValueError:
        return None
    for pat, rule, hpo in LAB_RULES:
        if re.search(pat, test.lower()):
            return hpo if rule(v) else None
    return None


def _reported_onset(text: str) -> str | None:
    for pattern, value in ((r"day before yesterday|two days ago|മിനിഞ്ഞാന്ന്", "two days ago"),
                           (r"yesterday|last night|ഇന്നലെ", "yesterday"),
                           (r"today|ഇന്ന്", "today"),
                           (r"last week|കഴിഞ്ഞ ആഴ്ച", "last week")):
        if re.search(pattern, text, re.I):
            return value
    return None


def extract_report_values(kb: KB, text: str) -> tuple[list[dict], list[dict]]:
    """Extract common numeric results and organ measurements from code-mixed speech."""
    labs = []
    symptoms = []
    numeric = r"([0-9]+(?:\.[0-9]+)?)"
    lab_patterns = (
        ("Hemoglobin", rf"(?<![a-z])(?:haemoglobin|hemoglobin|hgb|hb)(?![a-z]).{{0,16}}?{numeric}\s*([a-zμ/µ0-9^%]+)?"),
        ("Platelet count", rf"(?<![a-z])(?:platelets?|plt)(?:\s+count)?\s*(?:(?:is|:|=|of)\s*)?{numeric}\s*([a-zμ/µ0-9^%]+)?"),
    )
    for test, pattern in lab_patterns:
        match = re.search(pattern, text, re.I)
        if not match:
            continue
        value, unit = match.group(1), match.group(2)
        if test == "Hemoglobin":
            unit = unit or "g/dL"
        elif not unit:
            unit = "thousand/µL" if float(value) < 1000 else "/µL"
        lab = {"test": test, "value": value, "unit": unit}
        labs.append(lab)
        hpo = interpret_lab(test, value)
        term = kb.lookup(hpo) if hpo else None
        if term is not None:
            quote = match.group(0).strip()
            symptoms.append({"hpo": hpo, "label": kb.labels[term], "status": "present", "quote": quote,
                             "quote_en": quote, "confidence": 0.8, "source": "lab"})

    for _organ, hpo, aliases in (
        ("spleen", "HP:0001744", r"spleen(?:ic)?\s*(?:size)?"),
        ("liver", "HP:0002240", r"liver\s*(?:size)?"),
    ):
        match = re.search(rf"{aliases}\s*(?:(?:is|of|:|=)\s*)?{numeric}\s*cm\b", text, re.I)
        term = kb.lookup(hpo) if match else None
        if term is not None:
            quote = match.group(0).strip()
            symptoms.append({"hpo": hpo, "label": kb.labels[term], "status": "present", "quote": quote,
                             "quote_en": quote, "confidence": 0.8, "source": "report"})
    return labs, symptoms


@dataclass
class Extraction:
    intent: str = "other"                  # yes | no | unsure | other
    consent: bool | None = None
    emergency: bool = False
    callback: bool = False
    english: str = ""
    symptoms: list[dict] = field(default_factory=list)  # {hpo, label, status, quote, confidence, source}
    labs: list[dict] = field(default_factory=list)
    source: str = "lexicon"
    question_type: str | None = None


def _contains(text: str, words: list[str]) -> bool:
    t = f" {text.lower()} "
    for w in words:
        w = w.lower()
        if re.fullmatch(r"[a-z' ]+", w.strip()):
            if re.search(rf"(?<![a-z]){re.escape(w.strip())}(?![a-z])", t):
                return True
        elif w in t:
            return True
    return False


def detect_emergency(text: str) -> bool:
    return _contains(text, EMERGENCY)


def ground(kb: KB, label: str) -> tuple[int, float] | None:
    """Map a proposed English HPO label/phrase onto a real HPO term."""
    if not label:
        return None
    m = re.search(r"HP:\d{7}", label)
    if m and kb.lookup(m.group(0)) is not None:
        return kb.lookup(m.group(0)), 1.0
    low = label.lower().strip()
    for i, s in enumerate(kb._search_strings):
        if s == low:
            return kb._search_terms[i], 1.0
    best = process.extractOne(low, kb._search_strings, scorer=fuzz.token_sort_ratio, score_cutoff=82)
    if best:
        return kb._search_terms[best[2]], best[1] / 100
    best = process.extractOne(low, kb._search_strings, scorer=fuzz.WRatio, score_cutoff=88)
    if best:
        return kb._search_terms[best[2]], best[1] / 100 * 0.9
    return None


def lexicon_extract(kb: KB, text: str, pending: int | None) -> Extraction:
    ex = Extraction(english=text)
    ex.question_type = classify_question(text)
    has_yes, has_no = _contains(text, YES), _contains(text, NO)
    if has_no and not has_yes:
        ex.intent = "no"
    elif has_yes:
        ex.intent = "yes"
    if ex.intent in ("yes", "no"):
        ex.consent = ex.intent == "yes"
    for hpo, words in LEXICON.items():
        for w in words:
            if _contains(text, [w]):
                i = kb.lookup(hpo)
                if i is None or i == pending:
                    break
                neg = bool(re.search(r"(no|not|nahi|नहीं|ഇല്ല|இல்லை|లేదు|ಇಲ್ಲ|না)\s*\S*\s*" + re.escape(w.lower())
                                     + r"|" + re.escape(w.lower()) + r"\s*\S*\s*(nahi|नहीं|ഇല്ല|ഉണ്ടായില്ല|இல்லை|లేదు|ಇಲ್ಲ|না|নেই)",
                                     text.lower()))
                ex.symptoms.append({"hpo": hpo, "label": kb.labels[i], "status": "absent" if neg else "present",
                                    "quote": w, "confidence": 0.7, "source": "lexicon",
                                    "onset": _reported_onset(text)})
                break
    ex.labs, report_symptoms = extract_report_values(kb, text)
    known = {s["hpo"] for s in ex.symptoms}
    ex.symptoms.extend(s for s in report_symptoms if s["hpo"] not in known)
    ex.emergency = detect_emergency(text)
    return ex


SYSTEM = """You are the listening brain of Jeevani, a voice check-in service that calls families of
undiagnosed patients in India. Caregivers speak any Indian language, often code-mixed with English
(Manglish, Hinglish, Tanglish), using everyday words. You convert what they said into clinical
phenotypes for the doctor. Never diagnose. Output ONLY compact JSON."""


async def llm_extract(kb: KB, text: str, language: str, phase: str,
                      pending_label: str | None, pending_question: str | None, patient: dict) -> Extraction | None:
    lg = lang(language)
    prompt = f"""Patient: {patient.get('name')} ({patient.get('age')}, {patient.get('sex')}).
Call phase: {phase}.
Question just asked: {pending_question or '-'}
Phenotype being asked about: {pending_label or '-'}
Caregiver answer (spoken {lg['name']}): "{text}"

Return JSON with keys:
"english": faithful English translation of the answer,
"intent": "yes" | "no" | "unsure" | "other"  (answer to the question just asked),
"consent": true | false | null  (only if the question asked for permission),
"emergency": true if the patient is in danger right now (not breathing, unconscious, fitting now, blue lips, chest pain, heavy bleeding),
"callback": true if they say now is not a good time,
"symptoms": list of OTHER clinical findings mentioned (not the one being asked), each
   {{"hpo_label": exact Human Phenotype Ontology term label in English (e.g. "Seizure", "Hepatomegaly", "Global developmental delay", "Recurrent fever"),
     "status": "present" | "absent", "quote": the caregiver's own words for it (original language), "onset": text or null}},
"question_type": "diagnosis" if they ask what disease it is, "treatment" if they ask about medicines/treatment, else null,
"labs": list of lab values read aloud: {{"test": str, "value": str, "unit": str, "hpo_label": HPO label if abnormal else null}}
Map lay words to precise HPO terms. "Not walking yet at 2 years" -> "Delayed ability to walk". Include negated symptoms as absent."""
    data = await providers.chat_json([{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}])
    if not data:
        return None
    ex = Extraction(source="llm")
    ex.english = str(data.get("english") or "")
    ex.intent = str(data.get("intent") or "other").lower()
    ex.consent = data.get("consent")
    ex.emergency = bool(data.get("emergency"))
    ex.callback = bool(data.get("callback"))
    ex.question_type = data.get("question_type")
    for s in data.get("symptoms") or []:
        g = ground(kb, str(s.get("hpo_label") or ""))
        if g:
            ex.symptoms.append({"hpo": kb.term_ids[g[0]], "label": kb.labels[g[0]],
                                "status": "absent" if str(s.get("status")).lower() == "absent" else "present",
                                "quote": s.get("quote") or "", "confidence": round(g[1], 2), "source": "llm",
                                "onset": s.get("onset")})
    for lab in data.get("labs") or []:
        entry = {"test": lab.get("test"), "value": lab.get("value"), "unit": lab.get("unit")}
        ex.labs.append(entry)
        rule = interpret_lab(str(lab.get("test") or ""), str(lab.get("value") or ""))
        g = (kb.lookup(rule), 1.0) if rule and kb.lookup(rule) is not None else ground(kb, str(lab.get("hpo_label") or ""))
        if g:
            ex.symptoms.append({"hpo": kb.term_ids[g[0]], "label": kb.labels[g[0]], "status": "present",
                                "quote": f"{lab.get('test')} {lab.get('value')} {lab.get('unit') or ''}".strip(),
                                "confidence": round(0.8 * g[1], 2), "source": "lab"})
    return ex


async def extract(kb: KB, text: str, language: str, phase: str, pending: int | None,
                  pending_question: str | None, patient: dict) -> Extraction:
    emergency = detect_emergency(text)
    ex = None
    if providers.status()["llm"]:
        try:
            ex = await llm_extract(kb, text, language, phase,
                                   kb.labels[pending] if pending is not None else None,
                                   pending_question, patient)
        except Exception:  # noqa: BLE001
            ex = None
    if ex is None:
        ex = lexicon_extract(kb, text, pending)
    else:
        # safety net: lexicon catches colloquial words the model may skip
        lx = lexicon_extract(kb, text, pending)
        have = {s["hpo"] for s in ex.symptoms}
        ex.symptoms += [s for s in lx.symptoms if s["hpo"] not in have and s["hpo"] != (kb.term_ids[pending] if pending is not None else None)]
        if ex.intent == "other" and lx.intent in ("yes", "no"):
            ex.intent = lx.intent
        if ex.question_type is None:
            ex.question_type = lx.question_type
        seen_labs = {(str(lab.get("test")).lower(), str(lab.get("value"))) for lab in ex.labs}
        ex.labs.extend(lab for lab in lx.labs
                       if (str(lab.get("test")).lower(), str(lab.get("value"))) not in seen_labs)
    ex.emergency = ex.emergency or emergency
    return ex
