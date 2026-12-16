import os
import time
import uuid
import shutil
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from tools import init_db, get_dashboard_state
from speech import transcribe_audio, synthesize_speech
from brain import chat_turn, reset_session, MODEL

# ---------------------------------------------------------------------------
# Directories
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
AUDIO_DIR = STATIC_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="Kaveri Hostel Voice Agent")

app.mount("/audio", StaticFiles(directory=str(AUDIO_DIR)), name="audio")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.on_event("startup")
def on_startup():
    init_db()
    print(f"[APP] Database ready. Ollama model: {MODEL}", flush=True)
    print("[APP] STT and TTS models loaded at import — first turn will be fast.", flush=True)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", response_class=FileResponse)
def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.post("/api/voice-turn")
async def voice_turn(
    audio: UploadFile = File(...),
    session_id: str = Form(default="default"),
):
    suffix = Path(audio.filename).suffix if audio.filename else ".webm"
    tmp_path = AUDIO_DIR / f"upload_{uuid.uuid4().hex}{suffix}"

    user_text = ""
    reply_text = ""
    audio_url = ""
    tool_events: list = []
    t0 = time.perf_counter()

    try:
        # Save upload
        with open(tmp_path, "wb") as f:
            shutil.copyfileobj(audio.file, f)

        # STT
        t1 = time.perf_counter()
        user_text = transcribe_audio(str(tmp_path))
        stt_ms = (time.perf_counter() - t1) * 1000

        # Don't call LLM if mic captured nothing
        if user_text == "[no speech detected]":
            return JSONResponse({
                "user_text": "",
                "agent_text": "",
                "audio_url": "",
                "tool_events": [],
                "error": "no_speech",
            })

        # LLM agent turn
        t2 = time.perf_counter()
        result = chat_turn(session_id, user_text)
        llm_ms = (time.perf_counter() - t2) * 1000
        reply_text = result["reply_text"]
        tool_events = result["tool_events"]

        # TTS
        t3 = time.perf_counter()
        wav_name = f"reply_{uuid.uuid4().hex}.wav"
        wav_path = AUDIO_DIR / wav_name
        synthesize_speech(reply_text, str(wav_path))
        tts_ms = (time.perf_counter() - t3) * 1000

        total_ms = (time.perf_counter() - t0) * 1000
        audio_url = f"/audio/{wav_name}"

        print(
            f"[TIMING] stt={stt_ms:.0f}ms  llm={llm_ms:.0f}ms  "
            f"tts={tts_ms:.0f}ms  total={total_ms:.0f}ms",
            flush=True,
        )

    except RuntimeError as exc:
        # Ollama unreachable or model missing — surface a clear message
        print(f"[APP] ERROR: {exc}", flush=True)
        reply_text = str(exc)
        return JSONResponse(
            {"user_text": user_text, "agent_text": reply_text,
             "audio_url": "", "tool_events": []},
            status_code=503,
        )
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    return JSONResponse(
        {
            "user_text": user_text,
            "agent_text": reply_text,
            "audio_url": audio_url,
            "tool_events": tool_events,
        }
    )


@app.post("/api/reset-chat")
def reset_chat(session_id: str = Form(default="default")):
    reset_session(session_id)
    return {"status": "ok", "session_id": session_id}


@app.get("/api/state")
def get_state():
    return get_dashboard_state()
