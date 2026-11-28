"""Real phone calls on Indian numbers: ElevenLabs Conversational AI + Exotel.

Before the call, Jeevani's engine picks the most informative questions for this patient (expected
information gain over the live differential) and writes them in the family's language. ElevenLabs
speaks them on the phone (Exotel +91 number), with consent, emergency and no-diagnosis rules.
After the call we pull the transcript, extract phenotypes with the same grounding as browser calls,
and the differential and doctor brief update.

Env: ELEVENLABS_API_KEY, ELEVENLABS_PHONE_NUMBER_ID, JEEVANI_ELEVENLABS_AGENT_ID
"""
from __future__ import annotations

import json
import logging
import os
import time

from . import db, dialogue, providers
from .extract import detect_emergency, ground, interpret_lab
from .kb import get_kb
from .languages import get as lang

log = logging.getLogger("jeevani.phone")
EL = "https://api.elevenlabs.io"
N_QUESTIONS = 4

# ElevenLabs agent language codes (ISO 639-1)
EL_LANG = {"en-IN": "en", "hi-IN": "hi", "bn-IN": "bn", "ta-IN": "ta", "te-IN": "te", "mr-IN": "mr",
           "gu-IN": "gu", "kn-IN": "kn", "ml-IN": "ml", "od-IN": "or", "pa-IN": "pa", "as-IN": "as",
           "ur-IN": "ur", "ne-IN": "ne"}


def configured() -> bool:
    return all(os.getenv(k, "").strip() for k in
               ("ELEVENLABS_API_KEY", "ELEVENLABS_PHONE_NUMBER_ID", "JEEVANI_ELEVENLABS_AGENT_ID"))


def _h() -> dict:
    return {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}


async def plan_questions(pid: int, patient: dict) -> list[dict]:
    kb = get_kb()
    present, absent, _ = dialogue.patient_obs(pid)
    out: list[dict] = []
    if not present:
        return out
    root = kb.lookup("HP:0000118")
    systems_used: set[int] = set()
    skip = set(dialogue._NOT_ASKABLE)
    for _ in range(40):
        if len(out) >= N_QUESTIONS:
            break
        q = kb.next_question(present, absent, exclude=skip)
        if not q:
            break
        term, gain, separates = q
        skip.add(term)
        system = next((a for a in kb.ancestors(term) if root in kb.parents[a]), term)
        if system in systems_used:
            continue  # one question per body system keeps a short call informative
        qq = await dialogue.question_for(kb, term, patient, patient["language"])
        if not qq:
            continue
        systems_used.add(system)
        out.append({"hpo": kb.term_ids[term], "label": kb.labels[term], "en": qq[0], "native": qq[1],
                    "gain_bits": round(gain, 2), "separates": separates})
    return out
    for _ in range(N_QUESTIONS):
        picked = await dialogue._pick_question(kb, present, absent, asked, patient, patient["language"])
        if not picked:
            break
        term, gain, separates, en, native = picked
        asked.add(term)
        # spread questions across body systems: skip relatives of what we already plan to ask
        for par in kb.parents[term]:
            asked.add(par)
            for gp in kb.parents[par]:
                asked.update(kb.children[gp])
            asked.update(kb.children[par])
        out.append({"hpo": kb.term_ids[term], "label": kb.labels[term], "en": en, "native": native,
                    "gain_bits": round(gain, 2), "separates": separates})
    return out


async def place_call(pid: int) -> dict:
    p = db.one("SELECT * FROM patients WHERE id=?", pid)
    phone = (p.get("phone") or "").replace(" ", "")
    if not phone or "X" in phone or not phone.startswith("+"):
        raise ValueError("Patient needs a real phone number in +91… format")
    l = lang(p["language"])
    questions = await plan_questions(pid, p)
    greeting_en = dialogue.LINES["greeting"].format(clinic=p.get("clinic") or "your clinic", name=p["name"])
    greeting = await dialogue.localize(greeting_en, p["language"])
    qtext = "\n".join(f"   {i + 1}. {q['native']}" + (f"  ({q['en']})" if q["native"] != q["en"] else "")
                      for i, q in enumerate(questions)) or "   (no extra questions this week)"
    call_id = db.insert("calls", patient_id=pid, channel="phone", language=p["language"],
                        started=time.time(), status="ringing")
    db.insert("turns", call_id=call_id, role="agent", text=greeting, text_en=greeting_en)
    body = {
        "agent_id": os.environ["JEEVANI_ELEVENLABS_AGENT_ID"],
        "agent_phone_number_id": os.environ["ELEVENLABS_PHONE_NUMBER_ID"],
        "to_number": phone,
        "conversation_initiation_client_data": {
            "dynamic_variables": {
                "clinic": p.get("clinic") or "the clinic", "patient_name": p["name"],
                "patient_age": p.get("age") or "", "patient_sex": p.get("sex") or "",
                "language_name": f"{l['name']} ({l['native']})", "questions": qtext, "greeting": greeting},
            "conversation_config_override": {"agent": {"language": EL_LANG.get(p["language"], "en"),
                                                       "first_message": greeting}},
        },
    }
    r = await providers.client().post(f"{EL}/v1/convai/exotel/outbound-call", json=body, headers=_h())
    if r.status_code == 422 or (r.status_code == 400 and "language" in r.text):
        body["conversation_initiation_client_data"]["conversation_config_override"]["agent"].pop("language")
        r = await providers.client().post(f"{EL}/v1/convai/exotel/outbound-call", json=body, headers=_h())
    if r.status_code >= 300 or not r.json().get("success", True):
        db.update("calls", call_id, status="failed", ended=time.time())
        raise RuntimeError(f"ElevenLabs/Exotel: {r.text[:300]}")
    j = r.json()
    db.update("calls", call_id, state=json.dumps({"provider": "elevenlabs", "conversation_id": j.get("conversation_id"),
                                                  "call_sid": j.get("callSid"), "questions": questions}))
    return {"call_id": call_id, "conversation_id": j.get("conversation_id"), "questions": questions,
            "status": "ringing"}


EXTRACT_PROMPT = """This is the transcript of a weekly health check-in phone call with the caregiver of
{name} ({age}, {sex}), in {language}. The agent asked these planned questions:
{questions}

Transcript:
{transcript}

Return JSON:
"consent": true if the caregiver agreed to have answers noted for the doctor, false if they refused, null if never asked,
"emergency": true if the patient was in danger during the call,
"answers": [{{"hpo": id from the planned questions, "answer": "yes"|"no"|"unknown", "quote": caregiver's own words}}],
"symptoms": [{{"hpo_label": exact Human Phenotype Ontology label in English, "status": "present"|"absent", "quote": caregiver's own words}}]  (other findings they mentioned),
"labs": [{{"test": str, "value": str, "unit": str}}],
"summary_en": two-sentence English summary for the doctor."""


async def sync(call_id: int) -> dict:
    """Poll ElevenLabs; once the call is done, extract findings exactly once."""
    c = db.one("SELECT * FROM calls WHERE id=?", call_id)
    if not c or c["channel"] != "phone":
        raise KeyError(call_id)
    st = json.loads(c["state"] or "{}")
    if c["status"] in ("closed", "failed", "declined", "emergency") or not st.get("conversation_id"):
        return {"status": c["status"], "summary": st.get("summary_en")}
    r = await providers.client().get(f"{EL}/v1/convai/conversations/{st['conversation_id']}", headers=_h())
    r.raise_for_status()
    conv = r.json()
    status = conv.get("status")
    if status in ("initiated", "in-progress", "processing"):
        db.update("calls", call_id, status="in-progress" if status != "initiated" else "ringing")
        return {"status": "in-progress" if status != "initiated" else "ringing"}
    turns = [t for t in conv.get("transcript") or [] if t.get("message")]
    if status == "failed" or not any(t["role"] == "user" for t in turns):
        db.update("calls", call_id, status="failed" if status == "failed" else "no-answer", ended=time.time())
        return {"status": "failed" if status == "failed" else "no-answer"}
    return await _process(c, st, turns)


async def _process(c: dict, st: dict, turns: list[dict]) -> dict:
    kb = get_kb()
    p = db.one("SELECT * FROM patients WHERE id=?", c["patient_id"])
    for t in turns:
        db.insert("turns", call_id=c["id"], role="agent" if t["role"] == "agent" else "caller", text=t["message"])
    transcript = "\n".join(f"{'Agent' if t['role'] == 'agent' else 'Caregiver'}: {t['message']}" for t in turns)
    qs = st.get("questions") or []
    data = await providers.chat_json([
        {"role": "system", "content": "You convert caregiver phone calls into clinical phenotypes. Never diagnose. Output only JSON."},
        {"role": "user", "content": EXTRACT_PROMPT.format(
            name=p["name"], age=p.get("age"), sex=p.get("sex"), language=lang(p["language"])["name"],
            questions="\n".join(f"- {q['hpo']}: {q['en']}" for q in qs) or "- none", transcript=transcript)}],
        max_tokens=1500) or {}
    caller_text = " ".join(t["message"] for t in turns if t["role"] != "agent")
    emergency = bool(data.get("emergency")) or detect_emergency(caller_text)
    if emergency:
        db.insert("flags", patient_id=p["id"], call_id=c["id"], kind="emergency",
                  detail=data.get("summary_en") or "Emergency words during phone check-in")
    if data.get("consent") is False:
        st["summary_en"] = "Caregiver declined; nothing recorded."
        db.update("calls", c["id"], status="declined", ended=time.time(), state=json.dumps(st))
        return {"status": "declined", "summary": st["summary_en"], "new_observations": []}
    new = []
    planned = {q["hpo"] for q in qs}
    for a in data.get("answers") or []:
        if a.get("hpo") in planned and a.get("answer") in ("yes", "no") and kb.lookup(a["hpo"]) is not None:
            new.append({"hpo": a["hpo"], "label": kb.labels[kb.lookup(a["hpo"])],
                        "status": "present" if a["answer"] == "yes" else "absent", "quote": a.get("quote"),
                        "confidence": 0.9, "source": "phone"})
    for s in data.get("symptoms") or []:
        g = ground(kb, str(s.get("hpo_label") or ""))
        if g and kb.term_ids[g[0]] not in {n["hpo"] for n in new}:
            new.append({"hpo": kb.term_ids[g[0]], "label": kb.labels[g[0]],
                        "status": "absent" if s.get("status") == "absent" else "present",
                        "quote": s.get("quote"), "confidence": round(g[1], 2), "source": "phone"})
    for lab in data.get("labs") or []:
        db.insert("labs", patient_id=p["id"], call_id=c["id"], test=lab.get("test"), value=str(lab.get("value")),
                  unit=lab.get("unit"), quote=caller_text[:200])
        rule = interpret_lab(str(lab.get("test") or ""), str(lab.get("value") or ""))
        if rule and kb.lookup(rule) is not None and rule not in {n["hpo"] for n in new}:
            new.append({"hpo": rule, "label": kb.labels[kb.lookup(rule)], "status": "present",
                        "quote": f"{lab.get('test')} {lab.get('value')}", "confidence": 0.8, "source": "lab"})
    for n in new:
        n["id"] = db.insert("observations", patient_id=p["id"], call_id=c["id"], hpo=n["hpo"], label=n["label"],
                            status=n["status"], quote=n.get("quote"), quote_en=None,
                            confidence=n.get("confidence"), source=n["source"])
    st["summary_en"] = data.get("summary_en")
    db.update("calls", c["id"], status="emergency" if emergency else "closed", ended=time.time(), state=json.dumps(st))
    return {"status": "closed", "summary": st["summary_en"], "new_observations": new,
            "differential": dialogue.differential(p["id"])}
