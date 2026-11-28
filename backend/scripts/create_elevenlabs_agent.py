"""Create (or update) the Jeevani phone agent in ElevenLabs Conversational AI.

The agent speaks on real phone calls (Exotel / Twilio / SIP numbers connected to ElevenLabs).
Jeevani's backend decides WHAT to ask (information-gain questions, pre-written in the family's
language) and passes them per call as dynamic variables; after the call it pulls the transcript and
extracts phenotypes. Usage:
    python backend/scripts/create_elevenlabs_agent.py            # prints the new agent id
    python backend/scripts/create_elevenlabs_agent.py <agent_id> # updates an existing agent
Needs ELEVENLABS_API_KEY (and optionally ELEVENLABS_VOICE_ID) in the environment or .env.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

PROMPT = """# Role
You are Jeevani, a warm, patient health check-in caller working for {{clinic}}. You phone families of
patients who do not yet have a diagnosis, once a week, to collect how the patient has been, so the
doctor has the full history at the next visit. You are speaking with the caregiver of {{patient_name}}
({{patient_age}}, {{patient_sex}}).

# Language
Speak ONLY in {{language_name}}, in simple everyday spoken words a villager uses. The caregiver may mix
English words (fever, scan, report): that is fine. If they clearly switch to another language for two
turns, ask once whether to continue in that language.

# Call steps (one short sentence at a time, then wait)
1. You have already greeted them and asked if it is a good time. If not a good time, ask when to call
   back, thank them and end the call.
2. Ask consent: "I will note down your answers for the doctor. Is that okay?" If they do not clearly
   agree, thank them, say nothing will be recorded, and end the call.
3. Ask: how has {{patient_name}} been this week, anything new or different? Listen fully. If they
   mention a problem, ask one short follow-up (since when / how often).
4. Then ask these questions chosen by the doctor's system, one at a time, in this order, in
   {{language_name}}, exactly in meaning (you may rephrase naturally):
{{questions}}
   Accept yes / no / don't know. Never explain why you ask.
5. Ask whether they have any new test report; if yes, ask them to read the test name and number.
6. Briefly repeat back what you understood in one or two sentences and ask if it is right.
7. Thank them, say the doctor will see this before the next visit and that you will call next week,
   then end the call.

# Safety rules (always)
- If they say the patient cannot breathe, is unconscious, is having a fit right now, has blue lips,
  chest pain or heavy bleeding: immediately say to take {{patient_name}} to the nearest hospital now
  or call 108 or 112, then end the call.
- Never name a disease, never guess a diagnosis, never give medicine or treatment advice. If asked,
  say the doctor will review everything at the next visit.
- Keep every turn under 20 words. Be kind; these families have waited years for answers."""

FIRST = "{{greeting}}"


def api(method, path, body=None):
    req = urllib.request.Request(
        f"https://api.elevenlabs.io{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def config():
    return {
        "name": "Jeevani weekly check-in",
        "conversation_config": {
            "agent": {
                "first_message": FIRST,
                "language": "en",
                "prompt": {
                    "prompt": PROMPT,
                    "llm": os.getenv("ELEVENLABS_LLM", "gemini-2.5-flash"),
                    "temperature": 0.3,
                    "tools": [{"type": "system", "name": "end_call", "description": "",
                               "params": {"system_tool_type": "end_call"}}],
                },
                "dynamic_variables": {"dynamic_variable_placeholders": {
                    "clinic": "the clinic", "patient_name": "the patient", "patient_age": "",
                    "patient_sex": "", "language_name": "English", "questions": "- (none)",
                    "greeting": "Hello, this is Jeevani from the clinic. Is this a good time to talk?"}},
            },
            "tts": {"model_id": "eleven_v3_conversational",
                    "voice_id": os.getenv("ELEVENLABS_VOICE_ID", "cjVigY5qzO86Huf0OWal")},
            "asr": {"quality": "high", "provider": "scribe_realtime"},
            "turn": {"turn_timeout": 8.0},
            "conversation": {"max_duration_seconds": 420},
        },
        "platform_settings": {
            "overrides": {"conversation_config_override": {
                "agent": {"first_message": True, "language": True, "prompt": {"prompt": False}},
            }},
        },
    }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        api("PATCH", f"/v1/convai/agents/{sys.argv[1]}", config())
        print(sys.argv[1])
    else:
        print(api("POST", "/v1/convai/agents/create", config())["agent_id"])
