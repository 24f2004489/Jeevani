"""Tests run fully offline: every provider key is blanked so the app uses its no-key fallbacks."""
import os
import sys
import tempfile
from pathlib import Path

for key in ("SARVAM_API_KEY", "HF_TOKEN", "WISPR_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_PHONE_NUMBER_ID",
            "JEEVANI_ELEVENLABS_AGENT_ID", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER"):
    os.environ[key] = ""  # empty (not unset) so a local .env is never loaded
os.environ["JEEVANI_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
