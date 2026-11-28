"""The check-in call: a small state machine that talks, listens and reasons.

greeting -> consent -> open -> adaptive questions (information-gain) -> labs -> read-back -> close
Emergency words at any point end the call with 108/112 advice and a red flag.
"""
from __future__ import annotations

import asyncio
import json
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
    "no_diagnosis": "I cannot say what illness it is. The doctor will review everything at your next visit.",
    "no_treatment": "I cannot advise on medicines or treatment. I will tell the doctor that you asked.",
}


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
    asked_terms: list[int] = field(default_factory=list)
    new_obs: list[dict] = field(default_factory=list)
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
    out = None
    try:
        out = await providers.translate(text_en, "en-IN", language)
    except Exception:  # noqa: BLE001
        out = None
    if not out:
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
                        confidence=s.get("confidence"), source=s.get("source"))
        s = {**s, "id": oid, "ts": time.time()}
        st.new_obs.append(s)
        saved.append(s)
    return saved


async def start_call(patient_id: int, channel: str = "browser") -> tuple[CallState, dict]:
    p = db.one("SELECT * FROM patients WHERE id=?", patient_id)
    call_id = db.insert("calls", patient_id=patient_id, channel=channel, language=p["language"], started=time.time())
    st = CallState(call_id=call_id, patient_id=patient_id, language=p["language"])
    line = LINES["greeting"].format(clinic=p.get("clinic") or "your clinic", name=p["name"])
    agent = await voice(line, st.language)
    db.insert("turns", call_id=call_id, role="agent", text=agent["text"], text_en=line)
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

    if text == "__silence__":
        st.silences += 1
        if st.silences >= 2:
            st.done, st.phase = True, "callback"
            reply_en, native = LINES["silence2"], None
        else:
            reply_en, native = LINES["silence"], None
        agent = await voice(reply_en, st.language, native)
        return _finish(st, None, agent, [], None)

    db.insert("turns", call_id=st.call_id, role="caller", text=text)
    st.silences = 0
    ex = await extract(kb, text, st.language, st.phase, st.pending, st.pending_q_en, patient)
    db.con().execute("UPDATE turns SET text_en=? WHERE id=(SELECT max(id) FROM turns WHERE call_id=?)",
                     (ex.english, st.call_id))
    db.con().commit()

    if ex.emergency:
        db.insert("flags", patient_id=st.patient_id, call_id=st.call_id, kind="emergency", detail=ex.english or text)
        st.done, st.phase = True, "emergency"
        agent = await voice(LINES["emergency"].format(name=name), st.language)
        return _finish(st, ex, agent, [], None, emergency=True)

    for s in ex.symptoms:
        s.setdefault("quote_en", ex.english)
    prefix = ""
    if ex.question_type == "diagnosis":
        prefix = LINES["no_diagnosis"] + " "
    elif ex.question_type == "treatment":
        prefix = LINES["no_treatment"] + " "

    phase = st.phase
    reply_en, native = "", None
    if phase == "greeting":
        if ex.callback or ex.intent == "no":
            st.phase, reply_en = "callback", LINES["callback"]
        else:
            st.phase, reply_en = "consent", LINES["consent"]
    elif phase == "callback":
        db.insert("flags", patient_id=st.patient_id, call_id=st.call_id, kind="callback", detail=ex.english or text)
        st.done, reply_en = True, LINES["callback_ok"]
    elif phase == "consent":
        if ex.consent is False or (ex.consent is None and ex.intent == "no"):
            st.done, st.phase, reply_en = True, "declined", LINES["no_consent"]
        else:
            st.phase, reply_en = "open", LINES["open"].format(name=name)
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
        if phase != "correction":
            new += save_obs(st, ex.symptoms, st.language)
        else:
            # corrections overwrite earlier statuses for the mentioned phenotypes
            new += save_obs(st, ex.symptoms, st.language)
        for lab in ex.labs:
            db.insert("labs", patient_id=st.patient_id, call_id=st.call_id, test=lab.get("test"),
                      value=str(lab.get("value")), unit=lab.get("unit"), quote=text)

        if phase == "adaptive" and st.pending is not None and ex.intent == "unsure":
            prefix = "That is okay. " + prefix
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
                st.done, st.phase, reply_en = True, "closed", LINES["close"]
        elif phase == "correction":
            st.done, st.phase, reply_en = True, "closed", LINES["close"]

    if prefix:
        native = (await localize(prefix.strip(), st.language)) + " " + (native or await localize(reply_en, st.language))
        reply_en = prefix + reply_en
    agent = await voice(reply_en, st.language, native)
    return _finish(st, ex, agent, new, why)


async def summary_en(st: CallState) -> str:
    present = [o["label"] for o in st.new_obs if o["status"] == "present"]
    absent = [o["label"] for o in st.new_obs if o["status"] == "absent"]
    if not present and not absent:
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
    return " ".join(parts)


def _finish(st: CallState, ex: Extraction | None, agent: dict, new: list[dict], why: dict | None,
            emergency: bool = False) -> dict:
    db.insert("turns", call_id=st.call_id, role="agent", text=agent["text"], text_en=agent["english"],
              meta={"why": why} if why else None)
    if st.done:
        db.update("calls", st.call_id, ended=time.time(), status=st.phase, state=st.dump())
    else:
        db.update("calls", st.call_id, state=st.dump())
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
