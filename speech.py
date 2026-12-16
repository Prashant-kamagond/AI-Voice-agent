import re
import numpy as np
import soundfile as sf
from pathlib import Path

# ---------------------------------------------------------------------------
# STT — Faster-Whisper  (base model, int8, eager singleton)
# ---------------------------------------------------------------------------
from faster_whisper import WhisperModel

_WHISPER_INITIAL_PROMPT = (
    "Hostel maintenance complaint. Geyser, Wi-Fi, plumbing, electrical, housekeeping. "
    "Room number, kharab hai, band hai, nahi chal raha. "
    "Mess menu, breakfast, lunch, dinner, skip karna hai. "
    "Bhaiya, please, urgent."
)

print("[STT] Loading Whisper base model (int8)...", flush=True)
_whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
print("[STT] Whisper ready.", flush=True)

_WHISPER_HALLUCINATIONS = {
    "", "you", "you.", "you!", "thank you.", "thank you",
    "thanks.", "thanks", "bye.", "bye", ".", "..", "...",
    "subtitles by", "i", "i.", "[music]", "[silence]",
}


def _load_audio_numpy(file_path: str, target_rate: int = 16000) -> np.ndarray:
    """Decode any browser audio format → float32 mono numpy array via PyAV.

    Uses av.open() without the metadata_errors kwarg — compatible with all
    PyAV versions (12.x, 13.x, 19.x+). Faster-Whisper accepts numpy directly.
    """
    import av as _av

    chunks: list[np.ndarray] = []
    with _av.open(str(file_path)) as container:
        if not container.streams.audio:
            print("[STT] WARNING: no audio stream in uploaded file", flush=True)
            return np.zeros(target_rate, dtype=np.float32)

        stream = container.streams.audio[0]
        print(
            f"[STT] stream: codec={stream.codec_context.name}  "
            f"rate={stream.codec_context.sample_rate}Hz  "
            f"ch={stream.codec_context.channels}",
            flush=True,
        )

        resampler = _av.AudioResampler(format="fltp", layout="mono", rate=target_rate)

        for frame in container.decode(audio=0):
            frame.pts = None
            for out_frame in resampler.resample(frame):
                chunks.append(np.array(out_frame.to_ndarray()[0], dtype=np.float32))

        try:
            for out_frame in resampler.resample(None):
                chunks.append(np.array(out_frame.to_ndarray()[0], dtype=np.float32))
        except Exception:
            pass

    if not chunks:
        print("[STT] WARNING: decoded 0 audio frames — file may be empty/corrupt", flush=True)
        return np.zeros(target_rate, dtype=np.float32)

    audio = np.concatenate(chunks).astype(np.float32)
    duration = len(audio) / target_rate
    print(
        f"[STT] decoded {duration:.2f}s  "
        f"max={audio.max():.4f}  mean_abs={np.abs(audio).mean():.4f}",
        flush=True,
    )
    return audio


def transcribe_audio(file_path: str) -> str:
    import os
    print(f"[STT] file size: {os.path.getsize(file_path):,} bytes", flush=True)
    audio = _load_audio_numpy(file_path)
    segments, info = _whisper_model.transcribe(
        audio,
        language=None,
        beam_size=1,
        vad_filter=True,
        initial_prompt=_WHISPER_INITIAL_PROMPT,
    )
    text = " ".join(seg.text.strip() for seg in segments).strip()
    print(
        f"[STT] lang={info.language} ({info.language_probability:.0%})  text={repr(text)}",
        flush=True,
    )
    if text.lower().rstrip(".!?,") in _WHISPER_HALLUCINATIONS:
        print("[STT] hallucination detected — ignoring", flush=True)
        return "[no speech detected]"
    return text or "[no speech detected]"


# ---------------------------------------------------------------------------
# TTS — Kokoro-82M  (eager singleton)
# ---------------------------------------------------------------------------
from kokoro import KPipeline

_STRIP_MARKDOWN = re.compile(r"[*#`_~>]|(?<!\w)-(?!\w)")

print("[TTS] Loading Kokoro pipeline...", flush=True)
_kokoro_pipeline = KPipeline(lang_code="a")
print("[TTS] Kokoro ready.", flush=True)


def _clean_for_tts(text: str) -> str:
    text = _STRIP_MARKDOWN.sub("", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def synthesize_speech(text: str, output_path: str) -> str:
    clean_text = _clean_for_tts(text)

    audio_chunks: list[np.ndarray] = []
    for _, _, audio in _kokoro_pipeline(clean_text, voice="af_heart", speed=1.0):
        if audio is not None and len(audio) > 0:
            audio_chunks.append(np.array(audio, dtype=np.float32))

    audio_data = (
        np.concatenate(audio_chunks) if audio_chunks else np.zeros(24000, dtype=np.float32)
    )

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), audio_data, samplerate=24000)
    return str(out_path)
