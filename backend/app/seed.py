"""Demo patients with a few weeks of earlier check-ins, so the timeline is not empty on first run.

Earlier weeks are clearly marked as seeded (source='seed'). Every new call is fully live.
"""
from __future__ import annotations

import os
import time

from . import db
from .kb import get_kb

WEEK = 7 * 24 * 3600

DEMO = [
    {
        "patient": {"name": "Arjun", "age": "6 years", "sex": "male", "language": "ml-IN",
                    "phone": "+91 98XXXXXX01", "caregiver": "Mother (Sindhu)",
                    "clinic": "District Hospital, Ernakulam", "notes": "Seen at 6 hospitals in 4 years."},
        "weeks": [
            (-4, [("HP:0001945", "present", "ഇടക്കിടെ പനി വരുന്നു", "Fever keeps coming back"),
                  ("HP:0012378", "present", "എപ്പോഴും ക്ഷീണം", "Always tired")]),
            (-3, [("HP:0002240", "present", "വയറ് വീർത്തിരിക്കുന്നു, ഡോക്ടർ കരൾ വലുതാണെന്ന് പറഞ്ഞു", "Tummy is swollen, doctor said the liver is big"),
                  ("HP:0001250", "absent", "ഫിറ്റ്സ് ഒന്നും ഇല്ല", "No fits")]),
            (-2, [("HP:0002653", "present", "കാലിലെ എല്ലുവേദന കൊണ്ട് രാത്രി കരയുന്നു", "Cries at night from bone pain in the legs"),
                  ("HP:0000978", "present", "ചെറുതായി തട്ടിയാലും നീലിക്കുന്നു", "Bruises even with small bumps")]),
            (-1, [("HP:0001744", "present", "സ്കാനിൽ പ്ലീഹ വലുതാണെന്ന് പറഞ്ഞു", "Scan said the spleen is big"),
                  ("HP:0000952", "absent", "കണ്ണിൽ മഞ്ഞ ഇല്ല", "No yellow in the eyes")]),
        ],
    },
    {
        "patient": {"name": "Rohan", "age": "7 years", "sex": "male", "language": "hi-IN",
                    "phone": "+91 98XXXXXX02", "caregiver": "Father (Ramesh)",
                    "clinic": "PHC Barabanki", "notes": "Started walking late; teachers say he tires quickly."},
        "weeks": [
            (-3, [("HP:0002151", "present", "बार बार गिर जाता है", "Falls again and again"),
                  ("HP:0003202", "present", "पैरों की मांसपेशियाँ पतली हो रही हैं", "Leg muscles are getting thin")]),
            (-2, [("HP:0003701", "present", "सीढ़ी चढ़ने में बहुत दिक्कत", "Big difficulty climbing stairs"),
                  ("HP:0001250", "absent", "दौरा कभी नहीं पड़ा", "Never had a fit")]),
            (-1, [("HP:0002093", "present", "रात को सांस लेने में तकलीफ", "Trouble breathing at night")]),
        ],
    },
]


def seed_if_empty() -> None:
    if os.getenv("JEEVANI_SEED", "1") == "0":
        return
    if db.one("SELECT count(*) n FROM patients")["n"]:
        return
    kb = get_kb()
    now = time.time()
    for d in DEMO:
        p = d["patient"]
        pid = db.insert("patients", created=now - 5 * WEEK, **p)
        for wk, items in d["weeks"]:
            ts = now + wk * WEEK
            cid = db.insert("calls", patient_id=pid, channel="seed", language=p["language"],
                            started=ts, ended=ts + 140, status="closed")
            for hpo, status, quote, quote_en in items:
                i = kb.lookup(hpo)
                if i is None:
                    continue
                db.insert("observations", patient_id=pid, call_id=cid, hpo=hpo, label=kb.labels[i],
                          status=status, quote=quote, quote_en=quote_en, confidence=0.9,
                          source="seed", ts=ts)
