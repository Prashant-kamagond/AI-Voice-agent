<div align="center">

```
  ___  _     _   _  ___  ___  ___     ___  ___  ___  _  _  _____
 / _ \| |   | | | |/ _ \| __|| __|   |   \/ __|| __|| \| ||_   _|
| (_) | |__ | |_| | (_) | |  | _|    | - |(__ || _| |    |  | |
 \__,_|____|  \___/ \___/|___|___|   |___/\___||___||_|\_|  |_|

              A I   V O I C E   A G E N T
        100% Local  ·  No Cloud  ·  Hinglish Ready
```

**Talk to your hostel. In English. In Hinglish. At 2 AM.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Ollama](https://img.shields.io/badge/Ollama-qwen2.5%3A7b-black?style=for-the-badge&logo=ollama&logoColor=white)](https://ollama.ai)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-13%2F13%20Passing-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)]()
[![Platform](https://img.shields.io/badge/Platform-Windows%2011-0078D4?style=for-the-badge&logo=windows&logoColor=white)]()

</div>

---

## What Is This?

**AI Voice Agent** is a fully offline voice assistant for hostels and PGs. Students speak to it — in English, Hinglish, or a mix — and it:

- Logs maintenance complaints (geyser broken, Wi-Fi down, sparks in socket)
- Detects duplicate complaints and merges them instead of creating noise
- Records meal skips for the mess
- Answers menu and timing questions instantly
- Gives emergency safety instructions for fire, gas, flooding, and electrical faults

**Zero cloud. Zero subscriptions. Zero data leaving your server.**

---

## Live Demo (What It Looks Like)

```
┌─────────────────────────────────┬──────────────────────────────────┐
│          VOICE INPUT            │          LIVE DASHBOARD          │
│                                 │                                  │
│  ┌─────────────────────────┐    │  ┌──── OPEN TICKETS ──────────┐  │
│  │                         │    │  │ #12 Room 304 · Plumbing    │  │
│  │   [ Press & Hold Mic ]  │    │  │      Geyser not working    │  │
│  │                         │    │  │      MEDIUM · 3 reports    │  │
│  └─────────────────────────┘    │  │                            │  │
│                                 │  │ #11 Room 201 · Wi-Fi       │  │
│  You said:                      │  │      No internet since     │  │
│  "Bhaiya room 304 ka geyser     │  │      yesterday · MEDIUM    │  │
│   kal se kharab hai"            │  └────────────────────────────┘  │
│                                 │                                  │
│  AGENT replied:                 │  ┌──── MEAL SKIPS TODAY ──────┐  │
│  "Your geyser complaint for     │  │ Rahul · Room 202 · Dinner  │  │
│   room 304 has been logged.     │  │ Priya · Room 105 · Lunch   │  │
│   This is the 3rd report."      │  └────────────────────────────┘  │
└─────────────────────────────────┴──────────────────────────────────┘
```

---

## Architecture

```mermaid
flowchart LR
    MIC([🎤 Student\nSpeaks]) --> WEBM[Browser\nMediaRecorder\n.webm upload]
    WEBM --> STT["🔊 STT\nfaster-whisper\nbase · int8 · CPU"]
    STT --> TEXT[Transcribed\nText]
    TEXT --> LLM["🧠 LLM Agent\nOllama qwen2.5:7b\nTool-Calling Loop"]

    LLM -->|check_existing_tickets| DB[(SQLite\nhostel_ops.db)]
    LLM -->|log_maintenance_ticket| DB
    LLM -->|log_meal_skip| DB
    DB --> LLM

    LLM --> REPLY[Reply Text]
    REPLY --> TTS["🔈 TTS\nKokoro-82M\n24kHz WAV"]
    TTS --> AUDIO([🔊 Student\nHears Response])

    DB --> DASH[Live Dashboard\nOpen Tickets\nMeal Skips]
```

**Every component runs locally. Nothing leaves your machine.**

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| **API Server** | FastAPI + Uvicorn | Async, fast, auto-docs at `/docs` |
| **Speech-to-Text** | faster-whisper `base` int8 | Runs on CPU, multilingual, Hinglish-aware |
| **LLM** | Ollama `qwen2.5:7b` | Strong tool-calling, 7B fits in 8 GB RAM |
| **Text-to-Speech** | Kokoro-82M (`af_heart`) | Warm natural voice, 24kHz, offline |
| **Audio Decode** | PyAV 19.x | Handles any browser codec (webm, ogg, mp4) |
| **Database** | SQLite | Zero-config, file-based, persistent |
| **Frontend** | Vanilla JS + Tailwind CDN | No build step, split-screen UI |

---

## Quickstart

### Prerequisites

| Requirement | Check |
|-------------|-------|
| Python 3.10+ | `python --version` |
| Ollama installed | [ollama.com/download](https://ollama.com/download) |
| Git Bash (for `make`) | Comes with Git for Windows |
| ~6 GB free RAM | For the 7B model |

### Step 1 — Setup

```bash
make setup
```

Creates `.venv` and installs all Python dependencies (faster-whisper, kokoro, PyAV, ollama, fastapi, etc.).

### Step 2 — Pull the LLM (one-time, ~4 GB)

```bash
make pull-model
```

> Pulls `qwen2.5:7b` via Ollama. Run once, reuse forever.

### Step 3 — Start the Server

```bash
make run
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser.

---

### PowerShell (no Make required)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\pip install -e .
ollama pull qwen2.5:7b
.\.venv\Scripts\uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

---

## Usage Examples

<details>
<summary><b>🔧 Maintenance Complaints</b></summary>

<br>

| You say | Agent does |
|---------|-------------|
| `"Bhaiya geyser kharab hai"` | Asks for room number — never logs without it |
| `"Room 304"` | Checks DB → logs ticket → confirms in 1 sentence |
| `"304 ka geyser abhi tak kharab hai"` | Detects duplicate → increments report_count → confirms merge |
| `"Mere room mein sparks aa rahe hain"` | Logs CRITICAL electrical ticket + gives safety advice |
| `"Wi-Fi band hai room 201 mein"` | Logs MEDIUM Wi-Fi ticket for Room 201 |

</details>

<details>
<summary><b>🍽️ Mess & Menu</b></summary>

<br>

| You say | Agent does |
|---------|-------------|
| `"Aaj dinner mein kya hai?"` | Answers from hostel_info.json — no DB call needed |
| `"Lunch skip karna hai, Rahul Room 202"` | Calls `log_meal_skip` → confirms in 1 sentence |
| `"Breakfast timing kya hai?"` | Answers directly: 7:30 AM – 9:30 AM |

</details>

<details>
<summary><b>🚨 Emergency Safety</b></summary>

<br>

| You say | Agent does |
|---------|-------------|
| `"Gas smell aa raha hai"` | CRITICAL — instructs: open windows, don't flip switches, call 101 |
| `"Room mein flooding ho rahi hai"` | CRITICAL — instructs: close water valve, move valuables, call warden |
| `"Socket se sparks aa rahe hain"` | CRITICAL — instructs: kill mains switch, don't touch, call warden |

> No internet needed. All emergency protocols are baked into the system prompt.

</details>

<details>
<summary><b>📋 Hostel Info Queries</b></summary>

<br>

| You say | Agent does |
|---------|-------------|
| `"Gate close kab hota hai?"` | 11:00 PM — answered directly |
| `"Visitor hours kya hain?"` | 10:00 AM – 8:00 PM |
| `"Laundry kab hai?"` | Monday, Wednesday, Saturday (8 AM – 6 PM) |

</details>

---

## API Reference

<details>
<summary><b>POST /api/voice-turn</b></summary>

<br>

Upload audio and get a spoken reply.

**Request** — `multipart/form-data`

| Field | Type | Description |
|-------|------|-------------|
| `audio` | File | Any browser audio (webm, ogg, wav, mp4) |
| `session_id` | string | Conversation ID (default: `"default"`) |

**Response** — `200 OK`

```json
{
  "user_text": "Bhaiya geyser kharab hai room 304",
  "agent_text": "Your geyser complaint for room 304 has been logged.",
  "audio_url": "/audio/reply_abc123.wav",
  "tool_events": [
    {
      "tool": "check_existing_tickets",
      "args": {"room_number": "304"},
      "result": "[]"
    },
    {
      "tool": "log_maintenance_ticket",
      "args": {
        "room_number": "304",
        "category": "Plumbing",
        "urgency": "MEDIUM",
        "summary": "Geyser not working"
      },
      "result": "Ticket #12 created"
    }
  ]
}
```

**Error** — `503` when Ollama is unreachable or model not pulled.

</details>

<details>
<summary><b>POST /api/reset-chat</b></summary>

<br>

Clear conversation memory for a session (keeps all DB data).

```bash
curl -X POST http://127.0.0.1:8000/api/reset-chat \
     -d "session_id=default"
```

```json
{"status": "ok", "session_id": "default"}
```

</details>

<details>
<summary><b>GET /api/state</b></summary>

<br>

Live dashboard data — open tickets + today's meal skips.

```bash
curl http://127.0.0.1:8000/api/state
```

```json
{
  "open_tickets": [
    {
      "id": 12,
      "room_number": "304",
      "category": "Plumbing",
      "urgency": "MEDIUM",
      "summary": "Geyser not working",
      "report_count": 3
    }
  ],
  "meal_skips_today": [
    {
      "student_name": "Rahul",
      "room_number": "202",
      "meal_type": "Dinner"
    }
  ]
}
```

</details>

---

## Database Schema

<details>
<summary><b>tickets</b></summary>

<br>

```sql
CREATE TABLE tickets (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    room_number  TEXT    NOT NULL,
    category     TEXT    NOT NULL,   -- Electrical / Plumbing / Wi-Fi / Housekeeping
    urgency      TEXT    NOT NULL,   -- CRITICAL / MEDIUM / LOW
    summary      TEXT    NOT NULL,
    status       TEXT    DEFAULT 'OPEN',
    report_count INTEGER DEFAULT 1,  -- incremented on duplicate complaint
    created_at   TEXT    DEFAULT (datetime('now'))
);
```

</details>

<details>
<summary><b>meal_skips</b></summary>

<br>

```sql
CREATE TABLE meal_skips (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    student_name TEXT    NOT NULL,
    room_number  TEXT    NOT NULL,
    meal_type    TEXT    NOT NULL,   -- Breakfast / Lunch / Snacks / Dinner
    skip_date    TEXT    DEFAULT (date('now')),
    created_at   TEXT    DEFAULT (datetime('now'))
);
```

</details>

---

## Project Structure

```
voice_agent/
│
├── app.py              ← FastAPI server  (/api/voice-turn, /api/state, /api/reset-chat)
├── brain.py            ← LLM agent loop, session memory, tool orchestration
├── speech.py           ← STT (faster-whisper) + TTS (Kokoro-82M) — both load at startup
├── tools.py            ← SQLite tools: log tickets, meal skips, dashboard query
│
├── hostel_info.json    ← Menu, timings, emergency protocols injected into system prompt
├── pyproject.toml      ← PEP 621 package config + all dependencies
├── Makefile            ← setup / pull-model / run / check / clean
├── test_pipeline.py    ← End-to-end tests (13/13 green)
│
├── static/
│   ├── index.html      ← Split-screen UI: mic input on left, dashboard on right
│   └── audio/          ← TTS WAV files served at /audio/*
│
└── hostel_ops.db       ← SQLite database (auto-created on first run)
```

---

## Test Results

```
╔══════════════════════════════════════════════════════════════╗
║              AI Voice Agent — Pipeline Tests                 ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  Test 1 — Ollama + Model                                     ║
║    [PASS] Ollama reachable                                   ║
║    [PASS] Model 'qwen2.5:7b' available                       ║
║                                                              ║
║  Test 2 — Multi-turn Context Retention                       ║
║    [PASS] No premature ticket logging (room number missing)  ║
║    [PASS] Agent asks for room number                         ║
║    [PASS] check_existing_tickets called when room provided   ║
║    [PASS] log_maintenance_ticket called                      ║
║    [PASS] Ticket exists in DB                                ║
║                                                              ║
║  Test 3 — Duplicate Ticket Detection                         ║
║    [PASS] log_maintenance_ticket called (merge path)         ║
║    [PASS] report_count incremented  (before=1  after=2)      ║
║                                                              ║
║  Test 4 — Menu Query + Meal Skip                             ║
║    [PASS] Menu answered correctly (no tool call needed)      ║
║    [PASS] log_meal_skip called                               ║
║    [PASS] Meal skip row in DB                                ║
║                                                              ║
║  Test 5 — Kokoro TTS Synthesis                               ║
║    [PASS] WAV generated and non-empty (214 KB)               ║
║                                                              ║
║  Results: 13 / 13 passed   0 failed                          ║
╚══════════════════════════════════════════════════════════════╝
```

Run them yourself:

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python test_pipeline.py
```

---

## Make Commands

| Command | What it does |
|---------|-------------|
| `make setup` | Create `.venv` and install all dependencies |
| `make pull-model` | Download `qwen2.5:7b` via Ollama (~4 GB, one-time) |
| `make run` | Start server at `http://127.0.0.1:8000` with auto-reload |
| `make check` | Syntax-check all Python source files |
| `make clean` | Delete `.venv`, caches, `hostel_ops.db`, and WAV files |

---

## Configuration

| Env Variable | Default | Description |
|-------------|---------|-------------|
| `OLLAMA_MODEL` | `qwen2.5:3b` | Swap to any Ollama model |

**Set permanently (run once, then just `make run` forever):**

```powershell
# PowerShell — persists across terminal sessions
[Environment]::SetEnvironmentVariable("OLLAMA_MODEL", "qwen2.5:3b", "User")
```

Restart the terminal after running that. From then on, `make run` picks up `qwen2.5:3b` automatically.

**Switch temporarily without changing the permanent setting:**

```powershell
# Use 7b for one session (more accurate, slower)
$env:OLLAMA_MODEL="qwen2.5:7b"; make run

# Use 1.5b for one session (fastest, less accurate)
$env:OLLAMA_MODEL="qwen2.5:1.5b"; make run
```

**Model comparison (all already downloaded):**

| Model | RAM | Speed | Best for |
|-------|-----|-------|---------|
| `qwen2.5:1.5b` | ~2 GB | ~2–3 s/turn | Very low RAM machines |
| `qwen2.5:3b` | ~3 GB | ~3–5 s/turn | Daily use — good balance |
| `qwen2.5:7b` | ~6 GB | ~6–8 s/turn | Maximum accuracy |

---

## How the Agent Thinks

```
Student says: "Bhaiya geyser kharab hai"
                        │
                        ▼
           ┌── Room number present? ──────────┐
           │  NO  → Ask: "Aapka room number?" │
           └──────────────────────────────────┘
                        │
           Student says: "Room 304"
                        │
                        ▼
           ┌── check_existing_tickets("304") ──┐
           │  Duplicate found?                 │
           │  NO  → log_maintenance_ticket()   │
           │        category=Plumbing          │
           │        urgency=MEDIUM             │
           │  YES → increment report_count     │
           └───────────────────────────────────┘
                        │
                        ▼
           Confirm in exactly 1 spoken sentence
                        │
                        ▼
           Kokoro TTS → WAV → browser plays audio
```

**Hard rules baked into the system prompt:**
- Never log a ticket without both issue + room number
- Never say "I will log it" — call the tool immediately, then confirm
- Reply in 1–2 sentences max, zero markdown (spoken text only)
- Use full conversation memory — never ask for info already given in a prior turn

---

## Urgency Classification

| Urgency | Triggers | Examples |
|---------|---------|---------|
| `CRITICAL` | Immediate safety risk | Sparks, flooding, gas leak, fire |
| `MEDIUM` | Daily inconvenience | Geyser broken, no Wi-Fi, clogged drain |
| `LOW` | Minor issue | Cleaning request, slow drain, flickering bulb |

---

## Privacy & Security

- **No data leaves the server.** STT, LLM, and TTS all run locally on your hardware.
- **No API keys.** No OpenAI, no Google Cloud, no Deepgram, no subscriptions.
- **Audio files** are written temporarily to `static/audio/` and not archived.
- **Conversation history** lives in RAM only — cleared on server restart.
- **Operational data** (tickets, meal skips) lives in `hostel_ops.db` — your server, your data, forever.

---

## Troubleshooting

<details>
<summary><b>Ollama not found / connection refused</b></summary>

<br>

```bash
# Start Ollama (run in a separate terminal)
ollama serve

# Then pull the model if not already done
ollama pull qwen2.5:7b
```

On Windows, Ollama usually runs as a system tray app after installation. Right-click the tray icon → Start.

</details>

<details>
<summary><b>No speech detected / hallucination output</b></summary>

<br>

- Speak clearly with 1–2 seconds of silence before and after
- Check browser mic permissions (address bar → lock icon → microphone)
- The system automatically filters known Whisper hallucinations ("you", "thank you", etc.)
- Try a quieter environment — the base Whisper model is sensitive to background noise

</details>

<details>
<summary><b>First turn is slow</b></summary>

<br>

Both Whisper and Kokoro load eagerly at server startup — STT and TTS are always instant. If the **first turn** feels slow, Ollama is loading the 7B model weights into RAM (a one-time cost per server session). Subsequent turns are fast.

</details>

<details>
<summary><b>Unicode errors on Windows terminal</b></summary>

<br>

```bash
# Always run tests with UTF-8 encoding set
PYTHONIOENCODING=utf-8 .venv/Scripts/python test_pipeline.py
```

</details>

<details>
<summary><b>WSL / Linux users</b></summary>

<br>

Edit `Makefile` and change `Scripts/` → `bin/` in the `PYTHON`, `PIP`, and `UVICORN` lines:

```makefile
PYTHON  := .venv/bin/python
PIP     := .venv/bin/pip
UVICORN := .venv/bin/uvicorn
```

</details>

---

## Timing Benchmarks

Every voice turn prints timing to the server console:

```
[TIMING] stt=620ms  llm=3400ms  tts=890ms  total=4910ms
```

| Component | Typical (CPU-only) |
|-----------|-------------------|
| STT (Whisper base int8) | 400 – 800 ms |
| LLM (qwen2.5:7b, 8 GB RAM) | 2 – 5 s |
| TTS (Kokoro-82M) | 600 – 1200 ms |
| **Total round-trip** | **3 – 7 s** |

> GPU acceleration for Whisper or Kokoro will cut these numbers significantly.

---

<div align="center">

**Built for Kaveri Block PG & Hostel, Sector 14, Gurugram**

Warden: Mr. Sharma · +91-98765-43210

---

*100% open-source · 100% offline · 100% yours*

</div>
