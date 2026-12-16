"""
End-to-end pipeline test for Kaveri Hostel Voice Agent.

Run with:
    python test_pipeline.py

Tests:
  1. Ollama connection + model availability
  2. Multi-turn context: geyser complaint → room number → ticket logged
  3. Duplicate ticket detection: same complaint → report_count incremented
  4. Menu query (no tool) + meal skip (log_meal_skip called)
  5. Kokoro TTS synthesis — WAV file generated and non-empty
"""

import sys
import json
import uuid
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from tools import init_db
from brain import chat_turn, MODEL

DB_PATH = ROOT / "hostel_ops.db"
_results: list[tuple[str, bool]] = []

# Room / name used exclusively by this test script
_TEST_ROOM = "T304"
_TEST_NAME = "TestAnkit"
_TEST_SKIP_ROOM = "T105"


def check(label: str, condition: bool, detail: str = "") -> bool:
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {label}")
    if detail:
        print(f"         → {detail}")
    _results.append((label, condition))
    return condition


def _clean_test_data() -> None:
    """Delete rows created by previous test runs so counts are predictable."""
    if not DB_PATH.exists():
        return
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("DELETE FROM tickets   WHERE room_number=?",  (_TEST_ROOM,))
    conn.execute("DELETE FROM meal_skips WHERE room_number=? AND student_name LIKE ?",
                 (_TEST_SKIP_ROOM, f"%{_TEST_NAME}%"))
    conn.commit()
    conn.close()
    print(f"[SETUP] Cleaned test data for rooms {_TEST_ROOM} / {_TEST_SKIP_ROOM}.", flush=True)


def _tools_or_nudge(sid: str, r, nudge_msg: str, label: str) -> list[str]:
    """Return tool names from response r; if log_maintenance_ticket missing, send nudge."""
    tools = [e["tool"] for e in r["tool_events"]]
    if "log_maintenance_ticket" not in tools:
        print(f"         (model deferred logging — nudging: {repr(nudge_msg)})", flush=True)
        r2 = chat_turn(sid, nudge_msg)
        tools.extend([e["tool"] for e in r2["tool_events"]])
    return tools


# ---------------------------------------------------------------------------
# Test 1 — Ollama connection & model availability
# ---------------------------------------------------------------------------
def test_ollama() -> bool:
    print("\n── Test 1: Ollama connection + model availability ──────────────")
    try:
        import ollama
        response = ollama.list()
        available = [m.model for m in response.models]
        base_name = MODEL.split(":")[0]
        model_ok = any(base_name in name for name in available)
        check("Ollama reachable", True)
        check(f"Model '{MODEL}' available", model_ok,
              f"Models on this machine: {available}")
        return model_ok
    except Exception as exc:
        check("Ollama reachable", False, str(exc))
        return False


# ---------------------------------------------------------------------------
# Test 2 — Multi-turn context: geyser → room → ticket logged
# ---------------------------------------------------------------------------
def test_multiturn_context() -> tuple[str, int | None]:
    print("\n── Test 2: Multi-turn context retention ────────────────────────")
    sid = f"test_{uuid.uuid4().hex[:8]}"

    # Turn 1: issue only, no room number
    r1 = chat_turn(sid, "Bhaiya my geyser is not working")
    reply1 = r1["reply_text"]
    tools1 = [e["tool"] for e in r1["tool_events"]]

    # Model should ask for room, NOT log a ticket yet
    asks_room = any(w in reply1.lower() for w in ["room", "number", "which room"])
    logged_early = "log_maintenance_ticket" in tools1
    check("Turn 1 — no premature logging (room missing)",
          not logged_early,
          f"Tools: {tools1}")
    check("Turn 1 — agent asks for room number",
          asks_room,
          f"Reply: {repr(reply1)}")

    # If model jumped ahead and logged without room, nudge it back on track
    if logged_early or not asks_room:
        print("         (model skipped room-ask — sending corrective turn)", flush=True)
        chat_turn(sid, f"Actually ignore that, please ask me for my room number first.")

    # Turn 2: provide the test room number
    r2 = chat_turn(sid, f"Room {_TEST_ROOM}")
    tools2 = [e["tool"] for e in r2["tool_events"]]
    check("Turn 2 — check_existing_tickets called",
          "check_existing_tickets" in tools2,
          f"Tools: {tools2}")

    all_tools = _tools_or_nudge(sid, r2,
                                f"Please go ahead and log the geyser complaint for room {_TEST_ROOM}.",
                                "Turn 2")
    check("log_maintenance_ticket called (Turn 2 or nudge)",
          "log_maintenance_ticket" in all_tools,
          f"All tools: {all_tools}")

    # Verify DB
    conn = sqlite3.connect(str(DB_PATH))
    row = conn.execute(
        "SELECT id, category, urgency, report_count FROM tickets "
        "WHERE room_number=? AND status='OPEN' ORDER BY id DESC LIMIT 1",
        (_TEST_ROOM,),
    ).fetchone()
    conn.close()
    check("Ticket exists in DB", row is not None, str(row))
    return sid, row[0] if row else None


# ---------------------------------------------------------------------------
# Test 3 — Duplicate detection: same complaint → report_count incremented
# ---------------------------------------------------------------------------
def test_duplicate(sid: str, ticket_id: int | None) -> None:
    print("\n── Test 3: Duplicate ticket detection ──────────────────────────")
    if ticket_id is None:
        check("Ticket id available from Test 2", False, "skipping")
        return

    conn = sqlite3.connect(str(DB_PATH))
    count_before = conn.execute(
        "SELECT report_count FROM tickets WHERE id=?", (ticket_id,)
    ).fetchone()
    conn.close()
    before_val = count_before[0] if count_before else 0

    # Fresh session so long Test-2 history doesn't confuse the model
    sid_dup = f"test_dup_{uuid.uuid4().hex[:8]}"
    r3 = chat_turn(sid_dup, f"Bhaiya room {_TEST_ROOM} ka geyser kal se kharab hai, please fix it")
    all_tools = _tools_or_nudge(
        sid_dup, r3,
        f"My room is {_TEST_ROOM} and the geyser issue is still not fixed, please log the complaint.",
        "Turn 3",
    )
    check("log_maintenance_ticket called (merge/duplicate path)",
          "log_maintenance_ticket" in all_tools,
          f"All tools: {all_tools}")

    conn = sqlite3.connect(str(DB_PATH))
    count_after = conn.execute(
        "SELECT report_count FROM tickets WHERE id=?", (ticket_id,)
    ).fetchone()
    conn.close()
    after_val = count_after[0] if count_after else 0
    check("report_count incremented",
          after_val > before_val,
          f"before={before_val}  after={after_val}")


# ---------------------------------------------------------------------------
# Test 4 — Menu query (no tool) + meal skip
# ---------------------------------------------------------------------------
def test_menu_and_skip() -> None:
    print("\n── Test 4: Menu query + meal skip ──────────────────────────────")
    sid2 = f"test_{uuid.uuid4().hex[:8]}"

    with open(ROOT / "hostel_info.json", encoding="utf-8") as f:
        info = json.load(f)
    dinner_items = info["todays_menu"]["dinner"].lower()
    expected_words = [w for w in dinner_items.replace(",", " ").split() if len(w) > 3][:4]

    r4a = chat_turn(sid2, "Aaj dinner mein kya hai?")
    reply4a = r4a["reply_text"].lower()
    menu_ok = any(w in reply4a for w in expected_words)
    check("Menu query answered correctly (no tool call)",
          menu_ok and not r4a["tool_events"],
          f"Expected any of {expected_words}  Reply: {repr(r4a['reply_text'])}")

    r4b = chat_turn(sid2, f"Skip dinner for {_TEST_NAME} from Room {_TEST_SKIP_ROOM}")
    tools4b = [e["tool"] for e in r4b["tool_events"]]
    check("log_meal_skip called",
          "log_meal_skip" in tools4b,
          f"Tools: {tools4b}  Reply: {repr(r4b['reply_text'])}")

    conn = sqlite3.connect(str(DB_PATH))
    skip_row = conn.execute(
        "SELECT id FROM meal_skips WHERE student_name LIKE ? AND room_number=?",
        (f"%{_TEST_NAME}%", _TEST_SKIP_ROOM),
    ).fetchone()
    conn.close()
    check("Meal skip row in DB", skip_row is not None, str(skip_row))


# ---------------------------------------------------------------------------
# Test 5 — Kokoro TTS synthesis
# ---------------------------------------------------------------------------
def test_tts() -> None:
    print("\n── Test 5: Kokoro TTS synthesis ────────────────────────────────")
    try:
        from speech import synthesize_speech
        wav_path = ROOT / "static" / "audio" / "test_tts_check.wav"
        synthesize_speech(
            "Your geyser complaint for room three-oh-four has been logged successfully.",
            str(wav_path),
        )
        size = wav_path.stat().st_size if wav_path.exists() else 0
        check("WAV generated and non-empty", size > 2000,
              f"size={size} bytes  path={wav_path}")
        if wav_path.exists():
            wav_path.unlink()
    except Exception as exc:
        check("TTS synthesis", False, str(exc))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("  Kaveri Hostel Voice Agent — End-to-End Pipeline Test")
    print(f"  Ollama model : {MODEL}")
    print(f"  Test room    : {_TEST_ROOM}  |  Test skip room: {_TEST_SKIP_ROOM}")
    print("=" * 60)

    init_db()
    _clean_test_data()

    ollama_ok = test_ollama()
    if not ollama_ok:
        print(f"\n  Model not ready. Run:  ollama pull {MODEL}\n")
        sys.exit(1)

    sid, ticket_id = test_multiturn_context()
    test_duplicate(sid, ticket_id)
    test_menu_and_skip()
    test_tts()

    total = len(_results)
    passed = sum(1 for _, ok in _results if ok)
    failed = total - passed

    print("\n" + "=" * 60)
    print(f"  Results: {passed}/{total} passed   {failed} failed")
    print("=" * 60)
    sys.exit(0 if failed == 0 else 1)
