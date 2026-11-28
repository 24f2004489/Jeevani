"""Jeevani API + static frontend."""
from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel


def _load_dotenv() -> None:
    """Local dev convenience: read ../.env if present (Docker passes env vars directly)."""
    f = Path(__file__).resolve().parents[2] / ".env"
    if f.is_file():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

from . import db, dialogue, providers  # noqa: E402
from .brief import build_brief  # noqa: E402
from .kb import get_kb  # noqa: E402
from .languages import LANG, LANGUAGES  # noqa: E402
from .seed import seed_if_empty  # noqa: E402
from .telephony import router as phone_router  # noqa: E402

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("jeevani")

@asynccontextmanager
async def lifespan(_: FastAPI):
    kb = get_kb()
    db.con()
    seed_if_empty()
    log.info("KB ready: %d diseases, HPO %s, providers %s", kb.n_diseases, kb.hpo_version, providers.status())
    yield


app = FastAPI(title="Jeevani", version="1.0", lifespan=lifespan)
app.include_router(phone_router)
STATIC = Path(os.getenv("JEEVANI_STATIC", Path(__file__).resolve().parents[2] / "frontend" / "dist"))


@app.api_route("/api/health", methods=["GET", "HEAD"])
def health() -> dict:
    return {"ok": True}


@app.get("/api/config")
def config() -> dict:
    kb = get_kb()
    return {
        "providers": providers.status(),
        "kb": {"diseases": kb.n_diseases, "phenotypes": len(kb.term_ids), "hpo_version": kb.hpo_version},
        "languages": [LANG[row[0]] for row in LANGUAGES],
    }


class PatientIn(BaseModel):
    name: str
    age: str | None = None
    sex: str | None = None
    language: str = "ml-IN"
    phone: str | None = None
    caregiver: str | None = None
    clinic: str | None = None
    notes: str | None = None


def _patient_summary(p: dict) -> dict:
    last = db.one("SELECT started, status FROM calls WHERE patient_id=? ORDER BY started DESC LIMIT 1", p["id"])
    nobs = db.one("SELECT count(*) n FROM observations WHERE patient_id=?", p["id"])["n"]
    flag = db.one("SELECT kind, ts FROM flags WHERE patient_id=? AND resolved=0 AND kind='emergency' "
                  "ORDER BY ts DESC LIMIT 1", p["id"])
    top = dialogue.differential(p["id"], top=1)["candidates"]
    return {**p, "last_call": last, "n_observations": nobs, "red_flag": flag,
            "top_candidate": top[0] if top else None}


@app.get("/api/patients")
def list_patients() -> list[dict]:
    return [_patient_summary(p) for p in db.rows("SELECT * FROM patients ORDER BY created DESC")]


@app.post("/api/patients")
def create_patient(p: PatientIn) -> dict:
    if p.language not in LANG:
        raise HTTPException(400, "unsupported language")
    pid = db.insert("patients", created=time.time(), **p.model_dump())
    return db.one("SELECT * FROM patients WHERE id=?", pid)


@app.get("/api/patients/{pid}")
def get_patient(pid: int) -> dict:
    p = db.one("SELECT * FROM patients WHERE id=?", pid)
    if not p:
        raise HTTPException(404)
    kb = get_kb()
    obs = db.rows("SELECT * FROM observations WHERE patient_id=? ORDER BY ts", pid)
    for o in obs:
        i = kb.lookup(o["hpo"])
        o["lay"] = kb.lay[i][0] if i is not None and kb.lay[i] else None
    return {
        "patient": p,
        "observations": obs,
        "labs": db.rows("SELECT * FROM labs WHERE patient_id=? ORDER BY ts", pid),
        "flags": db.rows("SELECT * FROM flags WHERE patient_id=? ORDER BY ts DESC", pid),
        "calls": db.rows("SELECT id, channel, language, started, ended, status FROM calls WHERE patient_id=? "
                         "ORDER BY started DESC", pid),
        "differential": dialogue.differential(pid),
    }


@app.get("/api/calls/{cid}/transcript")
def transcript(cid: int) -> list[dict]:
    return db.rows("SELECT role, text, text_en, meta, ts FROM turns WHERE call_id=? ORDER BY id", cid)


@app.post("/api/patients/{pid}/calls")
async def start_call(pid: int) -> dict:
    if not db.one("SELECT id FROM patients WHERE id=?", pid):
        raise HTTPException(404)
    st, agent = await dialogue.start_call(pid)
    return {"call_id": st.call_id, "phase": st.phase, "done": False, "agent": agent,
            "differential": dialogue.differential(pid)}


@app.post("/api/calls/{cid}/turn")
async def turn(cid: int, text: Annotated[str | None, Form()] = None,
               audio: Annotated[UploadFile | None, File()] = None) -> dict:
    try:
        st = dialogue.load_state(cid)
    except KeyError:
        raise HTTPException(404, "call not found") from None
    if st.done:
        raise HTTPException(409, "call already ended")
    async with dialogue.lock(cid):
        heard_lang, res = None, None
        if audio is not None:
            if not (providers.sarvam_key() or providers.wispr_key()):
                raise HTTPException(400, "Speech key not set (SARVAM_API_KEY / WISPR_API_KEY): use browser speech recognition")
            data = await audio.read()
            pat = db.one("SELECT name, caregiver FROM patients WHERE id=?", st.patient_id) or {}
            last = db.one("SELECT text FROM turns WHERE call_id=? AND role='agent' ORDER BY id DESC LIMIT 1", cid)
            ctx = {"dictionary_context": [w for w in (pat.get("name"), pat.get("caregiver")) if w],
                   "conversation": {"id": f"call-{cid}",
                                    "messages": [{"role": "assistant", "content": last["text"]}] if last else []}}
            res = await providers.stt(data, audio.filename or "speech.webm", st.language, ctx)
            text = (res or {}).get("transcript", "")
            heard_lang = (res or {}).get("language_code")
            if not text.strip():
                text = "__silence__"
        if text is None:
            raise HTTPException(400, "send text or audio")
        out = await dialogue.handle_turn(st, text.strip() or "__silence__")
        out["heard"]["transcript"] = None if text == "__silence__" else text
        out["heard"]["language"] = heard_lang
        out["heard"]["stt"] = (res or {}).get("provider") if audio is not None else "browser"
        return out


@app.post("/api/calls/{cid}/end")
def end_call(cid: int) -> dict:
    st = dialogue.load_state(cid)
    if not st.done:
        st.done, st.phase = True, "ended"
        db.update("calls", cid, ended=time.time(), status="ended", state=st.dump())
    return {"ok": True}


class TTSIn(BaseModel):
    text: str
    language: str


@app.post("/api/tts")
async def tts(body: TTSIn) -> dict:
    return await dialogue.voice(body.text, body.language, native=body.text)


@app.get("/api/patients/{pid}/brief")
async def brief(pid: int) -> dict:
    if not db.one("SELECT id FROM patients WHERE id=?", pid):
        raise HTTPException(404)
    return await build_brief(pid)


@app.post("/api/flags/{fid}/resolve")
def resolve_flag(fid: int) -> dict:
    db.update("flags", fid, resolved=1)
    return {"ok": True}


@app.get("/api/hpo/search")
def hpo_search(q: str) -> list[dict]:
    kb = get_kb()
    return [{**kb.term(i), "score": s} for i, s in kb.search(q, 8)]


# ---------- static frontend (built React app) ----------
if STATIC.exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    def spa(path: str):
        f = STATIC / path
        if path and f.is_file():
            return FileResponse(f)
        return FileResponse(STATIC / "index.html")
else:
    @app.api_route("/", methods=["GET", "HEAD"])
    def no_frontend():
        return JSONResponse({"message": "Jeevani API running. Frontend not built (run npm run build in frontend/)."})
