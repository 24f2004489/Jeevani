"""Real outbound phone calls via Twilio (PSTN): works on any basic feature phone.

Flow: POST /api/patients/{id}/phone-call -> Twilio dials the caregiver -> /api/twilio/voice
plays Jeevani's greeting (Sarvam voice) and records the reply -> /api/twilio/recorded transcribes it with
Sarvam, runs the same dialogue engine as the browser call, and plays the next question.
Needs TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN (or API key SID/secret), TWILIO_FROM_NUMBER and a
PUBLIC_BASE_URL that Twilio can reach.
"""
from __future__ import annotations

import base64
import os
import uuid
from xml.sax.saxutils import escape

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from . import db, dialogue, phone_el, providers

router = APIRouter()
_audio: dict[str, bytes] = {}


def _cfg() -> dict:
    return {k: os.getenv(k, "").strip() for k in (
        "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_API_KEY_SID", "TWILIO_API_KEY_SECRET",
        "TWILIO_FROM_NUMBER", "PUBLIC_BASE_URL")}


def _auth(c: dict) -> tuple[str, str]:
    if c["TWILIO_API_KEY_SID"] and c["TWILIO_API_KEY_SECRET"]:
        return c["TWILIO_API_KEY_SID"], c["TWILIO_API_KEY_SECRET"]
    return c["TWILIO_ACCOUNT_SID"], c["TWILIO_AUTH_TOKEN"]


def _base() -> str:
    return _cfg()["PUBLIC_BASE_URL"].rstrip("/")


def _store(agent: dict) -> str | None:
    if not agent.get("audio"):
        return None
    key = uuid.uuid4().hex
    _audio[key] = base64.b64decode(agent["audio"])
    if len(_audio) > 300:
        _audio.pop(next(iter(_audio)))
    return f"{_base()}/api/twilio/audio/{key}.wav"


def _twiml(agent: dict, call_id: int, done: bool) -> Response:
    url = _store(agent)
    say = f"<Play>{escape(url)}</Play>" if url else f"<Say>{escape(agent['english'])}</Say>"
    if done:
        body = f"{say}<Hangup/>"
    else:
        action = escape(f"{_base()}/api/twilio/recorded?call_id={call_id}")
        body = (f'{say}<Record action="{action}" method="POST" maxLength="25" timeout="2" '
                f'playBeep="false" trim="trim-silence"/>'
                f'<Redirect method="POST">{escape(_base())}/api/twilio/recorded?call_id={call_id}&amp;silence=1</Redirect>')
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>', media_type="application/xml")


@router.post("/api/patients/{pid}/phone-call")
async def phone_call(pid: int) -> dict:
    if phone_el.configured():
        try:
            return await phone_el.place_call(pid)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        except RuntimeError as e:
            raise HTTPException(502, str(e)) from e
    c = _cfg()
    if not providers.status()["twilio"]:
        raise HTTPException(400, "Twilio not configured: set TWILIO_* keys, TWILIO_FROM_NUMBER and PUBLIC_BASE_URL")
    p = db.one("SELECT * FROM patients WHERE id=?", pid)
    if not p or not p.get("phone") or "X" in p["phone"]:
        raise HTTPException(400, "Patient has no real phone number")
    st, agent = await dialogue.start_call(pid, channel="phone")
    dialogue._pending_greeting[st.call_id] = agent
    async with httpx.AsyncClient(timeout=20) as cl:
        r = await cl.post(f"https://api.twilio.com/2010-04-01/Accounts/{c['TWILIO_ACCOUNT_SID']}/Calls.json",
                          auth=_auth(c),
                          data={"To": p["phone"].replace(" ", ""), "From": c["TWILIO_FROM_NUMBER"],
                                "Url": f"{_base()}/api/twilio/voice?call_id={st.call_id}", "Method": "POST"})
    if r.status_code >= 300:
        raise HTTPException(502, f"Twilio error: {r.text[:300]}")
    return {"call_id": st.call_id, "twilio_sid": r.json().get("sid")}


@router.post("/api/twilio/voice")
async def twilio_voice(call_id: int) -> Response:
    agent = dialogue._pending_greeting.pop(call_id, None)
    if agent is None:
        raise HTTPException(404)
    return _twiml(agent, call_id, False)


@router.post("/api/twilio/recorded")
async def twilio_recorded(request: Request, call_id: int, silence: int = 0) -> Response:
    form = await request.form()
    st = dialogue.load_state(call_id)
    if st.done:
        return Response('<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>', media_type="application/xml")
    text = "__silence__"
    rec = form.get("RecordingUrl")
    if rec and not silence:
        async with httpx.AsyncClient(timeout=30) as cl:
            audio = (await cl.get(f"{rec}.wav", auth=_auth(_cfg()))).content
        res = await providers.stt(audio, "call.wav", st.language)
        text = ((res or {}).get("transcript") or "").strip() or "__silence__"
    async with dialogue.lock(call_id):
        out = await dialogue.handle_turn(st, text)
    return _twiml(out["agent"], call_id, out["done"])


@router.get("/api/twilio/audio/{key}.wav")
def twilio_audio(key: str) -> Response:
    if key not in _audio:
        raise HTTPException(404)
    return Response(_audio[key], media_type="audio/wav")


@router.post("/api/calls/{cid}/sync")
async def sync_phone_call(cid: int) -> dict:
    try:
        return await phone_el.sync(cid)
    except KeyError:
        raise HTTPException(404, "not a phone call") from None
