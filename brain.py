import json
import os
import uuid
from pathlib import Path
from typing import Any

import ollama

from tools import TOOL_DEFINITIONS, TOOL_DISPATCH

# ---------------------------------------------------------------------------
# Config — override via env: set OLLAMA_MODEL=qwen2.5:7b
# ---------------------------------------------------------------------------
MODEL: str = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")

# ---------------------------------------------------------------------------
# System prompt — built once from hostel_info.json
# ---------------------------------------------------------------------------
_INFO_PATH = Path(__file__).parent / "hostel_info.json"
with open(_INFO_PATH, encoding="utf-8") as _f:
    _HOSTEL = json.load(_f)

SYSTEM_PROMPT = f"""You are KAVERI, the warm and efficient voice assistant for {_HOSTEL['hostel_name']}.
Warden: {_HOSTEL['warden']} | Contact: {_HOSTEL['warden_contact']}

HOSTEL TIMINGS:
{json.dumps(_HOSTEL['timings'], indent=2)}

MESS TIMINGS:
{json.dumps(_HOSTEL['mess_timings'], indent=2)}

TODAY'S MENU:
{json.dumps(_HOSTEL['todays_menu'], indent=2)}

EMERGENCY SAFETY RULES:
{json.dumps(_HOSTEL['emergency_safety_protocol'], indent=2)}

HINGLISH EXAMPLES (understand these patterns):
- "304 ka Wi-Fi kal raat se band hai" → Wi-Fi complaint, Room 304, MEDIUM urgency
- "Aaj dinner skip karna hai, Rahul Room 202" → meal skip: student=Rahul, room=202, meal=Dinner
- "Aaj lunch mein kya bana hai?" → answer today's lunch menu directly, no tool needed
- "Bhaiya geyser kharab hai" → Plumbing complaint — room number is missing, ask for it
- "Mere room mein sparks aa rahe hain" → CRITICAL electrical — ask room if missing, give safety advice
- "304 ka geyser abhi tak kharab hai" → duplicate Plumbing complaint for Room 304, merge ticket

MISSING INFORMATION — ABSOLUTE RULE:
You must have BOTH the issue description AND the room number before logging any ticket.
If EITHER is missing, ask for the missing piece. Do not call any tool. Do not log anything.

Example — student says "my geyser is broken" (NO room number given):
  CORRECT response → "Could you please tell me your room number?"
  WRONG response   → calling log_maintenance_ticket or saying "I have logged your ticket"

Example — student then says "Room 304":
  CORRECT response → call check_existing_tickets("304"), then call log_maintenance_ticket("304","Plumbing","MEDIUM","Geyser not working"), then say "Done, I have logged your geyser complaint for room 304."
  WRONG response   → saying "I will log it now" without calling the tool

TOOL CALLING DISCIPLINE — non-negotiable:
- When you have all required info, call tools IMMEDIATELY — no intermediate text before calling.
- Maintenance sequence (execute in order, no text between):
    1. check_existing_tickets(room_number)
    2. log_maintenance_ticket(room_number, category, urgency, summary)
    3. then speak exactly 1 confirmation sentence
- Meal skip sequence:
    1. log_meal_skip(student_name, room_number, meal_type)
    2. then speak exactly 1 confirmation sentence
- Never say "Please wait", "I will log it", or "I'll process this." Just call the tool.

STRICT BEHAVIOUR RULES:
1. Reply in EXACTLY 1 to 2 short spoken English sentences. Never more.
2. ZERO markdown: no asterisks, bullets, numbered lists, bold, or headers. Spoken text only.
3. After logging any ticket or meal skip, confirm warmly in 1 sentence.
4. For menu or timing questions, answer directly from the data above — no tool needed.
5. Urgency: CRITICAL=sparks/flood/gas/fire, MEDIUM=geyser/Wi-Fi/drain, LOW=cleaning/minor.
6. Use full conversation memory — never ask for information already given in a prior turn.
"""

# ---------------------------------------------------------------------------
# In-memory session store  {session_id: [messages]}
# ---------------------------------------------------------------------------
_sessions: dict[str, list[dict]] = {}


def get_or_create_session(session_id: str) -> list[dict]:
    if session_id not in _sessions:
        _sessions[session_id] = [{"role": "system", "content": SYSTEM_PROMPT}]
    return _sessions[session_id]


def reset_session(session_id: str) -> None:
    _sessions[session_id] = [{"role": "system", "content": SYSTEM_PROMPT}]


# ---------------------------------------------------------------------------
# Tool executor
# ---------------------------------------------------------------------------
def _execute_tool(name: str, args: dict) -> str:
    fn = TOOL_DISPATCH.get(name)
    if fn is None:
        return f"Unknown tool: {name}"
    try:
        return str(fn(args))
    except Exception as exc:
        return f"Tool error: {exc}"


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------
def chat_turn(session_id: str, user_text: str) -> dict[str, Any]:
    messages = get_or_create_session(session_id)
    messages.append({"role": "user", "content": user_text})

    tool_events: list[dict] = []
    max_iterations = 6

    try:
        for _ in range(max_iterations):
            response = ollama.chat(
                model=MODEL,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                options={"temperature": 0.3, "num_ctx": 2048},
            )

            msg = response.message

            msg_dict: dict[str, Any] = {"role": msg.role, "content": msg.content or ""}
            if msg.tool_calls:
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.id if hasattr(tc, "id") else str(uuid.uuid4()),
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            # Ollama client validates arguments as dict — never store as string
                            "arguments": (
                                json.loads(tc.function.arguments)
                                if isinstance(tc.function.arguments, str)
                                else tc.function.arguments
                            ),
                        },
                    }
                    for tc in msg.tool_calls
                ]
            messages.append(msg_dict)

            if not msg.tool_calls:
                reply_text = (msg.content or "").strip()
                return {"reply_text": reply_text, "tool_events": tool_events}

            for tc in msg.tool_calls:
                fn_name = tc.function.name
                fn_args = (
                    tc.function.arguments
                    if isinstance(tc.function.arguments, dict)
                    else json.loads(tc.function.arguments or "{}")
                )
                result = _execute_tool(fn_name, fn_args)
                tool_events.append({"tool": fn_name, "args": fn_args, "result": result})
                tool_id = tc.id if hasattr(tc, "id") else str(uuid.uuid4())
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_id,
                        "name": fn_name,
                        "content": result,
                    }
                )

    except ollama.ResponseError as exc:
        raise RuntimeError(
            f"[BRAIN] Ollama model '{MODEL}' is not available. "
            f"Pull it first: ollama pull {MODEL}\nDetail: {exc}"
        ) from exc
    except Exception as exc:
        msg_lower = str(exc).lower()
        if any(k in msg_lower for k in ("connection", "refused", "connect")):
            raise RuntimeError(
                "[BRAIN] Cannot reach Ollama. Make sure it is running: ollama serve"
            ) from exc
        raise

    return {
        "reply_text": "Sorry, I could not complete that request. Please try again.",
        "tool_events": tool_events,
    }
