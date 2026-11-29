"""One-page English brief for the doctor."""
from __future__ import annotations

import time
from collections import OrderedDict
from datetime import datetime

from . import db, providers
from .dialogue import differential
from .kb import get_kb

_tests_cache: dict[str, dict] = {}

GENERIC_TESTS = {
    "tests": ["Review by a clinical geneticist", "Targeted gene panel or clinical exome sequencing"],
    "reasoning": None,
}


async def tests_for(candidate: dict, phenotypes: list[str]) -> dict:
    did = candidate["id"]
    if did in _tests_cache:
        return _tests_cache[did]
    out = dict(GENERIC_TESTS)
    if providers.status()["llm"]:
        data = await providers.chat_json([
            {"role": "system", "content": "You are a clinical genetics assistant writing for a doctor in India. "
                                          "Be concise and factual. Output JSON."},
            {"role": "user", "content": f"Candidate rare disease: {candidate['name']} ({did}). Patient phenotypes: "
                                        f"{', '.join(phenotypes)}. Return {{\"tests\": [2-3 specific confirmatory "
                                        f"tests available in India, cheapest first, each under 10 words], \"reasoning\": one sentence why "
                                        f"this candidate fits or does not}}."}], max_tokens=300)
        if data and data.get("tests"):
            out = {"tests": [str(t) for t in data["tests"]][:3], "reasoning": data.get("reasoning")}
    _tests_cache[did] = out
    return out


async def build_brief(pid: int) -> dict:
    kb = get_kb()
    p = db.one("SELECT * FROM patients WHERE id=?", pid)
    obs = db.rows("SELECT * FROM observations WHERE patient_id=? ORDER BY ts", pid)
    labs = db.rows("SELECT * FROM labs WHERE patient_id=? ORDER BY ts", pid)
    flags = db.rows("SELECT * FROM flags WHERE patient_id=? AND kind='emergency' ORDER BY ts DESC", pid)
    calls = db.rows("SELECT * FROM calls WHERE patient_id=? ORDER BY started", pid)

    timeline: OrderedDict[str, list[dict]] = OrderedDict()
    for o in obs:
        day = datetime.fromtimestamp(o["ts"]).strftime("%d %b %Y")
        timeline.setdefault(day, []).append({
            "hpo": o["hpo"], "label": o["label"], "status": o["status"], "quote": o["quote"],
            "quote_en": o["quote_en"], "source": o["source"], "confidence": o["confidence"], "onset": o.get("onset")})

    latest: dict[str, dict] = {}
    for o in obs:
        latest[o["hpo"]] = o
    present = [o["label"] for o in latest.values() if o["status"] == "present"]
    absent = [o["label"] for o in latest.values() if o["status"] == "absent"]

    diff = differential(pid, top=3)
    for c in diff["candidates"]:
        c.update(await tests_for(c, present))

    return {
        "generated": time.time(),
        "patient": p,
        "calls": {"total": len(calls), "completed": sum(1 for c in calls if c["status"] == "closed"),
                  "first": calls[0]["started"] if calls else None},
        "present": present, "absent": absent,
        "timeline": [{"date": d, "items": items} for d, items in timeline.items()],
        "labs": labs, "red_flags": flags,
        "differential": diff,
        "ask_next_visit": diff["candidates"][0]["missing"] if diff["candidates"] else [],
        "kb": {"diseases": kb.n_diseases, "hpo_version": kb.hpo_version},
        "disclaimer": "Clinical decision support only, not a medical diagnosis. Every phenotype is shown with "
                      "the caregiver's own words for verification. Demo data. Not medical advice.",
    }
