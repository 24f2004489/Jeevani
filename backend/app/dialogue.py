"""The check-in call: a small state machine that talks, listens and reasons.

greeting -> consent -> open -> adaptive questions (information-gain) -> labs -> read-back -> close
Emergency words at any point end the call with 108/112 advice and a red flag.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import asdict, dataclass, field

from . import db, providers
from .extract import Extraction, extract
from .kb import KB, get_kb
from .languages import VIA_SCRIPT
from .languages import get as lang

MAX_ADAPTIVE = 5
CONFIDENT = 0.65  # stop asking when the leader holds this share of the top-10
log = logging.getLogger("jeevani.dialogue")

LINES = {
    "greeting": "Hello, this is Jeevani, calling from {clinic} about {name}. Is this a good time to talk for two minutes?",
    "callback": "No problem. When should I call you back?",
    "callback_ok": "Thank you. I will call you then. Take care.",
    "consent": "I will note down your answers so that the doctor can read them. Is that okay?",
    "no_consent": "That is completely fine. I will not record anything. Thank you, and take care.",
    "open": "How has {name} been this week? Please tell me anything new or different.",
    "labs": "Do you have any new test report with you? If yes, please read me the test name and the number.",
    "readback": "Let me check that I understood. {summary} Is that right?",
    "fix": "Sorry. What should I change?",
    "close": "Thank you. The doctor will see all of this before the next visit. I will call again next week. Take care.",
    "emergency": "This sounds urgent. Please take {name} to the nearest hospital right now, or call 108 or 112.",
    "silence": "Take your time, I am listening.",
    "silence2": "It seems this is not a good time. I will call back later. Take care.",
    "unclear": "Sorry, I could not hear that clearly. Could you please say it again?",
    "unsure_ack": "That is okay.",
    "no_diagnosis": "I cannot say what illness it is. The doctor will review everything at your next visit.",
    "no_treatment": "I cannot advise on medicines or treatment. I will tell the doctor that you asked.",
}

TEMPLATES = {
    "ml-IN": {
        "greeting": "നമസ്കാരം, ജീവനി സംസാരിക്കുന്നു. {name}യെക്കുറിച്ച് നിങ്ങളുടെ ക്ലിനിക്കിൽ നിന്ന് വിളിക്കുകയാണ്. രണ്ട് മിനിറ്റ് സംസാരിക്കാൻ ഇപ്പോൾ സൗകര്യമുണ്ടോ?",
        "callback": "ശരി. ഞാൻ പിന്നീട് വിളിക്കാം. ശ്രദ്ധിക്കൂ.",
        "callback_ok": "നന്ദി. അപ്പോൾ വിളിക്കാം. ശ്രദ്ധിക്കൂ.",
        "consent": "നിങ്ങളുടെ മറുപടികൾ ഡോക്ടർക്ക് വായിക്കാനായി കുറിച്ചുവെക്കട്ടേ? അതിന് സമ്മതമാണോ?",
        "no_consent": "സാരമില്ല. നിങ്ങളുടെ മറുപടികൾ ഞങ്ങൾ സൂക്ഷിക്കില്ല. നന്ദി. ശ്രദ്ധിക്കൂ.",
        "open": "ഈ ആഴ്ച {name} എങ്ങനെയുണ്ട്? എന്തെങ്കിലും പുതുതായി ഉണ്ടായതോ മാറിയതോ പറയാമോ?",
        "labs": "പുതിയ പരിശോധനാ റിപ്പോർട്ട് ഉണ്ടോ? ഉണ്ടെങ്കിൽ പരിശോധനയുടെ പേരും അളവും പറയാമോ?",
        "readback": "ഞാൻ ശരിയായി മനസ്സിലാക്കിയോ എന്ന് നോക്കട്ടെ. {summary} ശരിയാണോ?",
        "fix": "ക്ഷമിക്കണം. എന്താണ് തിരുത്തേണ്ടത്?",
        "close": "നന്ദി. അടുത്ത സന്ദർശനത്തിന് മുമ്പ് ഡോക്ടർ ഇതെല്ലാം കാണും. അടുത്ത ആഴ്ച വീണ്ടും വിളിക്കാം. ശ്രദ്ധിക്കൂ.",
        "emergency": "ഇത് അടിയന്തരമായി തോന്നുന്നു. ദയവായി {name}യെ ഇപ്പോൾ അടുത്തുള്ള ആശുപത്രിയിലേക്ക് കൊണ്ടുപോകുക, അല്ലെങ്കിൽ 108 അല്ലെങ്കിൽ 112 വിളിക്കുക.",
        "silence": "സമയമെടുത്തോളൂ, ഞാൻ കേൾക്കുന്നു.",
        "silence2": "ഇപ്പോൾ സൗകര്യമില്ലെന്ന് തോന്നുന്നു. ഞാൻ പിന്നീട് വിളിക്കാം. ശ്രദ്ധിക്കൂ.",
        "unclear": "ക്ഷമിക്കണം, വ്യക്തമായി കേൾക്കാനായില്ല. ദയവായി വീണ്ടും പറയാമോ?",
        "unsure_ack": "സാരമില്ല.",
        "no_diagnosis": "ഏത് രോഗമാണെന്ന് ഡോക്ടർ പരിശോധിച്ച് നിങ്ങളോട് പറയും.",
        "no_treatment": "മരുന്നോ ചികിത്സയോ സംബന്ധിച്ച് ഡോക്ടർക്ക് പറയാനാകും.",
        "follow_up": "{name}ന് {symptom} ഉണ്ടോ?",
    },
}

_ML_SYMPTOMS = {
    "fever": "പനി", "fatigue": "ക്ഷീണം", "weakness": "ബലക്കുറവ്", "seizure": "ഫിറ്റ്സ്",
    "bone pain": "എല്ലുവേദന", "splenomegaly": "പ്ലീഹ വലുതാകൽ", "hepatomegaly": "കരൾ വലുതാകൽ",
    "jaundice": "മഞ്ഞപ്പിത്തം", "cough": "ചുമ", "rash": "തിണർപ്പ്", "vomiting": "ഛർദ്ദി",
    "anemia": "വിളർച്ച", "anaemia": "വിളർച്ച", "bruising susceptibility": "എളുപ്പത്തിൽ നീലപാടുണ്ടാകൽ",
    "myalgia": "പേശിവേദന", "short stature": "ഉയരം കുറവ്", "constipation": "മലബന്ധം",
}


def _ml_summary(summary: str) -> str | None:
    if summary.strip() == "Nothing new this week.":
        return "ഈ ആഴ്ച പുതിയതായി ഒന്നുമില്ല."
    parts = []
    report_values = None
    if " Report values: " in summary:
        summary, report_values = summary.split(" Report values: ", 1)
    for sentence in summary.split(". "):
        match = re.fullmatch(r"This week there was (.+)\.?", sentence)
        negated = False
        if not match:
            match = re.fullmatch(r"There was no (.+)\.?", sentence)
            negated = bool(match)
        if not match:
            return None
        terms = [term.strip().lower() for term in match.group(1).rstrip(".").split(",")]
        localized = [_ML_SYMPTOMS.get(term) for term in terms]
        if any(term is None for term in localized):
            return None
        parts.append("ഈ ആഴ്ച " + ", ".join(localized) + (" ഉണ്ടായിരുന്നില്ല." if negated else " ഉണ്ടായിരുന്നു."))
    if report_values:
        translated = report_values.replace("Hemoglobin", "ഹീമോഗ്ലോബിൻ").replace("Platelet count", "പ്ലേറ്റ്ലെറ്റ് എണ്ണം")
        translated = translated.replace("spleen size", "പ്ലീഹയുടെ വലുപ്പം").replace("liver size", "കരളിന്റെ വലുപ്പം")
        parts.append("റിപ്പോർട്ടിലെ അളവുകൾ: " + translated + ".")
    return " ".join(parts)


def _ml_template(text: str) -> str | None:
    templates = TEMPLATES["ml-IN"]
    for key, line in LINES.items():
        if key in templates and text == line:
            return templates[key]
    greeting_prefix = "Hello, this is Jeevani, calling from "
    greeting_suffix = ". Is this a good time to talk for two minutes?"
    if text.startswith(greeting_prefix) and text.endswith(greeting_suffix):
        name = text[len(greeting_prefix): -len(greeting_suffix)].rsplit(" about ", 1)[-1]
        return templates["greeting"].format(name=name)
    open_prefix, open_suffix = "How has ", " been this week? Please tell me anything new or different."
    if text.startswith(open_prefix) and text.endswith(open_suffix):
        name = text[len(open_prefix): -len(open_suffix)]
        return templates["open"].format(name=name)
    emergency_prefix, emergency_suffix = "This sounds urgent. Please take ", " to the nearest hospital right now, or call 108 or 112."
    if text.startswith(emergency_prefix) and text.endswith(emergency_suffix):
        name = text[len(emergency_prefix): -len(emergency_suffix)]
        return templates["emergency"].format(name=name)
    read_prefix, read_suffix = "Let me check that I understood. ", " Is that right?"
    if text.startswith(read_prefix) and text.endswith(read_suffix):
        summary = _ml_summary(text[len(read_prefix): -len(read_suffix)])
        return templates["readback"].format(summary=summary) if summary else None
    if text.startswith("Has ") and text.endswith("?") and " had " in text:
        name, symptom = text[4:-1].split(" had ", 1)
        localized = _ML_SYMPTOMS.get(symptom.lower())
        return templates["follow_up"].format(name=name, symptom=localized) if localized else None
    return None


@dataclass
class CallState:
    call_id: int
    patient_id: int
    language: str
    phase: str = "greeting"
    asked: int = 0
    pending: int | None = None          # HPO term index being asked
    pending_q_en: str | None = None
    pending_q_native: str | None = None
    unclear: int = 0
    silences: int = 0
    consent_retries: int = 0
    consented: bool = False
    asked_terms: list[int] = field(default_factory=list)
    new_obs: list[dict] = field(default_factory=list)
    pending_report_obs: list[dict] = field(default_factory=list)
    pending_labs: list[dict] = field(default_factory=list)
    done: bool = False

    def dump(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def load(cls, s: str) -> CallState:
        return cls(**json.loads(s))


_cache: dict[tuple[str, str], str] = {}


async def localize(text_en: str, language: str) -> str:
    if language == "en-IN":
        return text_en
    key = (text_en, language)
    if key in _cache:
        return _cache[key]
    if language == "ml-IN":
        native = _ml_template(text_en)
        if native:
            _cache[key] = native
            return native
        log.warning("No ml-IN template for prompt; using English fallback: %s", text_en)
    out = None
    try:
        out = await providers.translate(text_en, "en-IN", language)
    except Exception:  # noqa: BLE001
        out = None
    if not out:
        log.warning("No %s prompt template or translation; using English fallback: %s", language, text_en)
        return text_en
    _cache[key] = out
    return out


async def speakable(text: str, language: str) -> tuple[str, str, bool] | None:
    """Return (text_for_tts, tts_language, approximate)."""
    lg = lang(language)
    if lg["native_tts"]:
        return text, language, False
    via = lg["tts_via"]
    if lg["script"] in ("Devanagari",) and VIA_SCRIPT.get(via) == "Devanagari":
        return text, via, True
    if lg["script"] == "Bengali-Assamese" and via == "bn-IN":
        return text, via, True
    # Perso-Arabic / Ol Chiki / Meitei: write the same words in the voice's script (not a translation)
    out = await providers.chat([
        {"role": "system", "content": "You transliterate. Output only the transliterated sentence."},
        {"role": "user", "content": f"Write this {lg['name']} sentence in {VIA_SCRIPT.get(via, 'Devanagari')} script. "
                                    f"Keep the same {lg['name']} words and pronunciation, do NOT translate:\n{text}"}],
        max_tokens=300)
    if out:
        return out.strip(), via, True
    return None


_voice_cache: dict[tuple[str, str], dict] = {}


async def voice(text_en: str, language: str, native: str | None = None) -> dict:
    native = native or await localize(text_en, language)
    if (native, language) in _voice_cache:
        return {**_voice_cache[(native, language)], "english": text_en}
    out = await _voice(text_en, language, native)
    if out["audio"]:
        if len(_voice_cache) > 500:
            _voice_cache.clear()
        _voice_cache[(native, language)] = out
    return out


async def _voice(text_en: str, language: str, native: str) -> dict:
    audio, tts_lang, approx = None, language, False
    try:
        sp = await speakable(native, language) if providers.sarvam_key() else None
        if sp:
            audio = await providers.tts(sp[0], sp[1])
            tts_lang, approx = sp[1], sp[2]
    except Exception:  # noqa: BLE001
        audio = None
    return {"text": native, "english": text_en, "audio": audio, "audio_lang": tts_lang,
            "approximate_voice": approx, "browser_lang": lang(language)["browser"]}


_NOT_ASKABLE: set[int] = set()
_q_cache: dict[tuple[int, str, str], tuple[str, str]] = {}


async def question_for(kb: KB, term: int, patient: dict, language: str) -> tuple[str, str] | None:
    """Plain-language yes/no question about one phenotype, in English and the caller's language.

    Returns None when a caregiver could not answer it at home (needs a scan, a lab or an exam).
    """
    if term in _NOT_ASKABLE:
        return None
    key = (term, patient["name"], language)
    if key in _q_cache:
        return _q_cache[key]
    lay = kb.lay[term][0] if kb.lay[term] else kb.labels[term]
    name = patient["name"]
    if providers.status()["llm"]:
        lg = lang(language)
        data = await providers.chat_json([
            {"role": "system", "content": "You write one short, warm yes/no question for a caregiver on a phone call. "
                                          "Plain words a villager understands, under 15 words, no medical jargon. "
                                          "Phrase it so that YES means the problem IS present. Spell the patient's name correctly and "
                                          "identically in the target script. Output JSON."},
            {"role": "user", "content": f"Ask whether {name} ({patient.get('age')}, {patient.get('sex')}) has: "
                                        f"{kb.labels[term]} (plain words: {lay}). "
                                        f"Return {{\"askable\": false if a family member could not notice or know this at "
                                        f"home without a scan, lab test or doctor's exam (true if it is visible, felt, or "
                                        f"something a doctor already told them in plain words), \"en\": English question, "
                                        f"\"native\": the same question in natural spoken {lg['name']} ({lg['script']} script)}}."}],
            max_tokens=300)
        if data and data.get("askable") is False:
            _NOT_ASKABLE.add(term)
            return None
        if data and data.get("en"):
            native = data.get("native") if language != "en-IN" else data["en"]
            # broken script mixing (e.g. a name half in Latin letters inside Malayalam) -> use translation
            if native and language != "en-IN" and re.search(r"[^\x00-\x7F][A-Za-z]|[A-Za-z][^\x00-\x7F\s]", native):
                native = None
            out = (data["en"], native or await localize(data["en"], language))
            _q_cache[key] = out
            return out
    en = f"Has {name} had {lay[0].lower() + lay[1:]}?"
    out = (en, await localize(en, language))
    _q_cache[key] = out
    return out


def patient_obs(patient_id: int) -> tuple[list[int], list[int], list[dict]]:
    kb = get_kb()
    obs = db.rows("SELECT * FROM observations WHERE patient_id=? ORDER BY ts", patient_id)
    latest: dict[str, dict] = {}
    for o in obs:
        latest[o["hpo"]] = o
    present = [kb.lookup(h) for h, o in latest.items() if o["status"] == "present" and kb.lookup(h) is not None]
    absent = [kb.lookup(h) for h, o in latest.items() if o["status"] == "absent" and kb.lookup(h) is not None]
    return present, absent, obs


def differential(patient_id: int, top: int = 5) -> dict:
    kb = get_kb()
    present, absent, _ = patient_obs(patient_id)
    if not present:
        return {"candidates": [], "n_diseases": kb.n_diseases}
    ranked = kb.rank(present, absent, top=10)
    total = sum(r.posterior for r in ranked) or 1.0
    return {
        "n_diseases": kb.n_diseases,
        "candidates": [{
            "id": r.disease_id, "name": r.name, "share": round(r.posterior / total, 3),
            "matched": [{"hpo": m[0], "via": m[1], "strength": m[2]} for m in r.matched],
            "contradicted": r.contradicted, "missing": [{"label": m[0], "freq": m[1]} for m in r.missing],
            "url": f"https://www.orpha.net/en/disease/detail/{r.disease_id.split(':')[1]}" if r.disease_id.startswith("ORPHA") else None,
        } for r in ranked[:top]],
    }


def save_obs(st: CallState, items: list[dict], language: str) -> list[dict]:
    saved = []
    for s in items:
        oid = db.insert("observations", patient_id=st.patient_id, call_id=st.call_id, hpo=s["hpo"],
                        label=s["label"], status=s["status"], quote=s.get("quote"), quote_en=s.get("quote_en"),
                        confidence=s.get("confidence"), source=s.get("source"), onset=s.get("onset"))
        s = {**s, "id": oid, "ts": time.time()}
        st.new_obs.append(s)
        saved.append(s)
    return saved


def save_pending_reports(st: CallState) -> list[dict]:
    saved = save_obs(st, st.pending_report_obs, st.language)
    for lab in st.pending_labs:
        db.insert("labs", patient_id=st.patient_id, call_id=st.call_id, test=lab.get("test"),
                  value=str(lab.get("value")), unit=lab.get("unit"), quote=lab.get("quote"))
    st.pending_report_obs.clear()
    st.pending_labs.clear()
    return saved


async def start_call(patient_id: int, channel: str = "browser") -> tuple[CallState, dict]:
    p = db.one("SELECT * FROM patients WHERE id=?", patient_id)
    call_id = db.insert("calls", patient_id=patient_id, channel=channel, language=p["language"], started=time.time())
    st = CallState(call_id=call_id, patient_id=patient_id, language=p["language"])
    line = LINES["greeting"].format(clinic=p.get("clinic") or "your clinic", name=p["name"])
    agent = await voice(line, st.language)
    db.update("calls", call_id, state=st.dump())
    return st, agent


async def next_adaptive(kb: KB, st: CallState, patient: dict) -> tuple[str, str, dict | None]:
    present, absent, _ = patient_obs(st.patient_id)
    if not present:
        return "", "", None
    ranked = kb.rank(present, absent, top=10)
    total = sum(r.posterior for r in ranked) or 1
    if st.asked >= MAX_ADAPTIVE or (ranked and ranked[0].posterior / total >= CONFIDENT):
        return "", "", None
    picked = await _pick_question(kb, present, absent, set(st.asked_terms), patient, st.language)
    if not picked:
        return "", "", None
    term, gain, separates, en, native = picked
    st.pending, st.pending_q_en, st.pending_q_native = term, en, native
    st.asked_terms.append(term)
    st.asked += 1
    why = {"hpo": kb.term_ids[term], "label": kb.labels[term], "gain_bits": round(gain, 2), "separates": separates}
    asyncio.create_task(_prefetch(kb, st, patient, present, absent))
    return en, native, why


async def _pick_question(kb: KB, present: list[int], absent: list[int], asked: set[int], patient: dict,
                         language: str):
    skip = set(asked)
    for _ in range(4):
        q = kb.next_question(present, absent, exclude=skip | _NOT_ASKABLE)
        if not q:
            return None
        term, gain, separates = q
        qq = await question_for(kb, term, patient, language)
        if qq:
            return term, gain, separates, qq[0], qq[1]
        skip.add(term)
    return None


async def _prefetch(kb: KB, st: CallState, patient: dict, present: list[int], absent: list[int]) -> None:
    """Speculative turn planning: while the caregiver is still answering, prepare the next
    question (text + voice) for both a YES and a NO answer, so the reply is instant."""
    if st.pending is None or st.asked >= MAX_ADAPTIVE:
        return
    try:
        branches = [(present + [st.pending], absent), (present, absent + [st.pending])]
        for pr, ab in branches:
            picked = await _pick_question(kb, pr, ab, set(st.asked_terms), patient, st.language)
            if picked:
                await voice(picked[3], st.language, picked[4])
    except Exception:  # noqa: BLE001
        pass


async def handle_turn(st: CallState, text: str) -> dict:
    """Process one caregiver utterance and produce the agent's reply."""
    kb = get_kb()
    patient = db.one("SELECT * FROM patients WHERE id=?", st.patient_id)
    name = patient["name"]
    why = None
    new: list[dict] = []
    ex: Extraction | None = None

    phase = st.phase
    if text == "__silence__":
        if phase == "consent":
            st.consent_retries += 1
            if st.consent_retries >= 2:
                st.done, st.phase = True, "declined"
                agent = await voice(LINES["no_consent"], st.language)
            else:
                agent = await voice(LINES["consent"], st.language)
            return _finish(st, None, agent, [], None)
        st.silences += 1
        if st.silences >= 2:
            st.done, st.phase = True, "callback"
            reply_en, native = LINES["silence2"], None
        else:
            reply_en, native = LINES["silence"], None
        agent = await voice(reply_en, st.language, native)
        return _finish(st, None, agent, [], None)

    st.silences = 0
    ex = await extract(kb, text, st.language, st.phase, st.pending, st.pending_q_en, patient)

    # Do not persist anything said before permission has been explicitly granted.
    if st.consented:
        db.insert("turns", call_id=st.call_id, role="caller", text=text, text_en=ex.english)

    if ex.emergency:
        db.insert("flags", patient_id=st.patient_id, call_id=st.call_id, kind="emergency", detail=ex.english or text)
        st.done, st.phase = True, "emergency"
        agent = await voice(LINES["emergency"].format(name=name), st.language)
        return _finish(st, ex, agent, [], None, emergency=True)

    for s in ex.symptoms:
        s.setdefault("quote_en", ex.english)
    reply_en, native = "", None
    acknowledge_unsure = False
    phase = st.phase
    if ex.question_type:
        deflection = LINES["no_diagnosis"] if ex.question_type == "diagnosis" else LINES["no_treatment"]
        if phase == "adaptive" and st.pending_q_en:
            repeat_en, repeat_native = st.pending_q_en, st.pending_q_native
        elif phase == "open":
            repeat_en = LINES["open"].format(name=name)
            repeat_native = None
        elif phase == "labs":
            repeat_en, repeat_native = LINES["labs"], None
        elif phase == "readback":
            repeat_en = LINES["readback"].format(summary=await summary_en(st))
            repeat_native = None
        elif phase == "correction":
            repeat_en, repeat_native = LINES["fix"], None
        elif phase == "consent":
            repeat_en, repeat_native = LINES["consent"], None
        else:
            repeat_en = LINES["greeting"].format(clinic=patient.get("clinic") or "your clinic", name=name)
            repeat_native = None
        reply_en = f"{deflection} {repeat_en}"
        native = f"{await localize(deflection, st.language)} {repeat_native or await localize(repeat_en, st.language)}"
        agent = await voice(reply_en, st.language, native)
        return _finish(st, ex, agent, [], None)

    if phase == "greeting":
        if ex.callback or ex.intent == "no":
            st.phase, reply_en = "callback", LINES["callback"]
        else:
            st.phase, reply_en = "consent", LINES["consent"]
    elif phase == "callback":
        db.insert("flags", patient_id=st.patient_id, call_id=st.call_id, kind="callback", detail=ex.english or text)
        st.done, reply_en = True, LINES["callback_ok"]
    elif phase == "consent":
        if ex.intent == "no" or ex.consent is False:
            st.done, st.phase, reply_en = True, "declined", LINES["no_consent"]
        elif ex.intent == "yes" and ex.consent is not False:
            st.consented = True
            db.insert("turns", call_id=st.call_id, role="caller", text=text, text_en=ex.english)
            st.phase, reply_en = "open", LINES["open"].format(name=name)
        else:
            st.consent_retries += 1
            if st.consent_retries >= 2:
                st.done, st.phase, reply_en = True, "declined", LINES["no_consent"]
            else:
                reply_en = LINES["consent"]
    else:
        if phase == "adaptive" and st.pending is not None:
            if ex.intent in ("yes", "no"):
                new += save_obs(st, [{"hpo": kb.term_ids[st.pending], "label": kb.labels[st.pending],
                                      "status": "present" if ex.intent == "yes" else "absent",
                                      "quote": text, "quote_en": ex.english, "confidence": 0.9,
                                      "source": "answer"}], st.language)
                st.unclear = 0
            elif ex.intent == "unsure" or not ex.symptoms:
                st.unclear += 1
        report_obs = [s for s in ex.symptoms if s.get("source") in ("report", "lab")]
        ordinary_obs = [s for s in ex.symptoms if s.get("source") not in ("report", "lab")]
        st.pending_report_obs.extend(report_obs)
        st.pending_labs.extend({**lab, "quote": text} for lab in ex.labs)
        new += save_obs(st, ordinary_obs, st.language)

        if phase == "adaptive" and st.pending is not None and ex.intent == "unsure":
            acknowledge_unsure = True
        if phase == "adaptive" and st.pending is not None and ex.intent == "other" \
                and not ex.symptoms and st.unclear == 1:
            reply_en, native = LINES["unclear"] + " " + (st.pending_q_en or ""), \
                (await localize(LINES["unclear"], st.language)) + " " + (st.pending_q_native or "")
        elif phase in ("open", "adaptive"):
            st.pending = None
            en, nat, why = await next_adaptive(kb, st, patient)
            if en:
                st.phase, reply_en, native = "adaptive", en, nat
            else:
                st.phase, reply_en = "labs", LINES["labs"]
        elif phase == "labs":
            st.phase = "readback"
            reply_en = LINES["readback"].format(summary=await summary_en(st))
        elif phase == "readback":
            if ex.intent == "no":
                st.phase, reply_en = "correction", LINES["fix"]
            else:
                new += save_pending_reports(st)
                st.done, st.phase, reply_en = True, "closed", LINES["close"]
        elif phase == "correction":
            if st.pending_report_obs or st.pending_labs:
                st.phase = "readback"
                reply_en = LINES["readback"].format(summary=await summary_en(st))
            else:
                st.done, st.phase, reply_en = True, "closed", LINES["close"]

    if acknowledge_unsure:
        native = f"{await localize(LINES['unsure_ack'], st.language)} {native or await localize(reply_en, st.language)}"
        reply_en = f"{LINES['unsure_ack']} {reply_en}"
    agent = await voice(reply_en, st.language, native)
    return _finish(st, ex, agent, new, why)


async def summary_en(st: CallState) -> str:
    all_obs = st.new_obs + st.pending_report_obs
    present = [o["label"] for o in all_obs if o["status"] == "present"]
    absent = [o["label"] for o in all_obs if o["status"] == "absent"]
    report_values = [f"{lab['test']} {lab['value']} {lab.get('unit') or ''}".strip() for lab in st.pending_labs]
    report_values.extend(o.get("quote_en") or o.get("quote") for o in st.pending_report_obs
                         if o.get("source") == "report")
    if not present and not absent and not report_values:
        return "Nothing new this week."
    if providers.status()["llm"]:
        out = await providers.chat([
            {"role": "system", "content": "Restate back to a caregiver, in one or two short plain sentences, only what they reported. No jargon, no diagnosis, no advice, no instructions."},
            {"role": "user", "content": f"Has: {', '.join(present) or 'nothing new'}. Does not have: {', '.join(absent) or '-'}."}],
            max_tokens=120)
        if out:
            return out.strip()
    parts = []
    if present:
        parts.append("This week there was " + ", ".join(p.lower() for p in present) + ".")
    if absent:
        parts.append("There was no " + ", ".join(a.lower() for a in absent) + ".")
    if report_values:
        parts.append("Report values: " + "; ".join(report_values))
    return " ".join(parts)


def _finish(st: CallState, ex: Extraction | None, agent: dict, new: list[dict], why: dict | None,
            emergency: bool = False) -> dict:
    if st.consented:
        db.insert("turns", call_id=st.call_id, role="agent", text=agent["text"], text_en=agent["english"],
                  meta={"why": why} if why else None)
    else:
        db.con().execute("DELETE FROM turns WHERE call_id=?", (st.call_id,))
        db.con().commit()
    if st.done:
        db.update("calls", st.call_id, ended=time.time(), status=st.phase,
                  state=st.dump() if st.consented else None)
    else:
        db.update("calls", st.call_id, state=st.dump() if st.consented else st.dump())
    return {
        "call_id": st.call_id, "phase": st.phase, "done": st.done, "emergency": emergency,
        "heard": {"english": ex.english if ex else None, "source": ex.source if ex else None,
                  "intent": ex.intent if ex else None},
        "agent": agent, "new_observations": new, "why": why,
        "differential": differential(st.patient_id),
    }


def load_state(call_id: int) -> CallState:
    c = db.one("SELECT state FROM calls WHERE id=?", call_id)
    if not c or not c["state"]:
        raise KeyError(call_id)
    return CallState.load(c["state"])


_locks: dict[int, asyncio.Lock] = {}
_pending_greeting: dict[int, dict] = {}


def lock(call_id: int) -> asyncio.Lock:
    return _locks.setdefault(call_id, asyncio.Lock())
