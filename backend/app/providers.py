"""External AI providers. Every call degrades gracefully when a key is missing."""
from __future__ import annotations

import json
import logging
import os
import re

import httpx

log = logging.getLogger("jeevani.providers")

SARVAM = "https://api.sarvam.ai"
HF_ROUTER = "https://router.huggingface.co/v1/chat/completions"


def _env(name: str) -> str:
    v = os.getenv(name, "").strip()
    return "" if v.lower().startswith(("your_", "changeme", "xxx")) else v


def sarvam_key() -> str:
    return _env("SARVAM_API_KEY")


def hf_key() -> str:
    return _env("HF_TOKEN")


def status() -> dict:
    return {
        "sarvam": bool(sarvam_key()),
        "llm": bool(sarvam_key() or hf_key()),
        "llm_provider": "sarvam-105b" if sarvam_key() else ("huggingface" if hf_key() else None),
        "twilio": bool(_env("TWILIO_ACCOUNT_SID") and (_env("TWILIO_AUTH_TOKEN") or _env("TWILIO_API_KEY_SECRET"))
                       and _env("TWILIO_FROM_NUMBER") and _env("PUBLIC_BASE_URL")),
    }


_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0))
    return _client


# ---------------- speech ----------------
async def stt(audio: bytes, filename: str, language: str | None) -> dict | None:
    """Sarvam Saaras v3. Returns {transcript, language_code} or None if no key."""
    if not sarvam_key():
        return None
    files = {"file": (filename, audio, "audio/wav" if filename.endswith(".wav") else "audio/webm")}
    data = {"model": "saaras:v3", "language_code": language or "unknown", "mode": "transcribe"}
    r = await client().post(f"{SARVAM}/speech-to-text", files=files, data=data,
                            headers={"api-subscription-key": sarvam_key()})
    if r.status_code == 400 and "mode" in r.text:
        data.pop("mode")
        r = await client().post(f"{SARVAM}/speech-to-text", files=files, data=data,
                                headers={"api-subscription-key": sarvam_key()})
    r.raise_for_status()
    j = r.json()
    return {"transcript": j.get("transcript", ""), "language_code": j.get("language_code") or language}


async def tts(text: str, language: str, speaker: str | None = None) -> str | None:
    """Sarvam Bulbul v3 -> base64 WAV, or None if no key."""
    if not sarvam_key() or not text.strip():
        return None
    body = {"text": text[:1500], "target_language_code": language, "model": "bulbul:v3", "pace": 0.95}
    if speaker:
        body["speaker"] = speaker
    r = await client().post(f"{SARVAM}/text-to-speech", json=body,
                            headers={"api-subscription-key": sarvam_key()})
    r.raise_for_status()
    return r.json()["audios"][0]


async def translate(text: str, source: str, target: str) -> str | None:
    if not sarvam_key() or source == target:
        return text if source == target else None
    r = await client().post(f"{SARVAM}/translate", headers={"api-subscription-key": sarvam_key()},
                            json={"input": text, "source_language_code": source,
                                  "target_language_code": target, "model": "sarvam-translate:v1"})
    r.raise_for_status()
    return r.json().get("translated_text")


# ---------------- LLM ----------------
async def chat(messages: list[dict], max_tokens: int = 600, temperature: float = 0.2) -> str | None:
    """Sarvam-105B (conversations) first, Hugging Face Llama-3.3-70B as backup."""
    if sarvam_key():
        try:
            r = await client().post(f"{SARVAM}/v1/chat/completions",
                                    headers={"api-subscription-key": sarvam_key()},
                                    json={"model": "sarvam-105b-conversations", "messages": messages,
                                          "max_tokens": max_tokens, "temperature": temperature})
            r.raise_for_status()
            content = r.json()["choices"][0]["message"].get("content")
            if content:
                return content
        except Exception as e:  # noqa: BLE001
            log.warning("sarvam chat failed: %s", e)
    if hf_key():
        try:
            r = await client().post(HF_ROUTER, headers={"Authorization": f"Bearer {hf_key()}"},
                                    json={"model": os.getenv("HF_MODEL", "meta-llama/Llama-3.3-70B-Instruct"),
                                          "messages": messages, "max_tokens": max_tokens,
                                          "temperature": temperature})
            r.raise_for_status()
            return r.json()["choices"][0]["message"].get("content")
        except Exception as e:  # noqa: BLE001
            log.warning("hf chat failed: %s", e)
    return None


def parse_json(text: str | None) -> dict | None:
    if not text:
        return None
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


async def chat_json(messages: list[dict], max_tokens: int = 700) -> dict | None:
    out = parse_json(await chat(messages, max_tokens))
    if out is None:
        retry = messages + [{"role": "user", "content": "Return ONLY valid JSON, nothing else."}]
        out = parse_json(await chat(retry, max_tokens))
    return out
