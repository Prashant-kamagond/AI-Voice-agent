import sqlite3
import os
import json
import requests
from datetime import date
from pathlib import Path

DB_PATH = Path(__file__).parent / "hostel_ops.db"

URGENCY_RANK = {"LOW": 1, "MEDIUM": 2, "CRITICAL": 3}

TELEGRAM_WEBHOOK = os.environ.get("TELEGRAM_WEBHOOK_URL", "")


def _get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _get_conn()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS tickets (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            room_number  TEXT    NOT NULL,
            category     TEXT    NOT NULL,
            urgency      TEXT    NOT NULL,
            summary      TEXT    NOT NULL,
            status       TEXT    NOT NULL DEFAULT 'OPEN',
            report_count INTEGER NOT NULL DEFAULT 1,
            created_at   TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS meal_skips (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name  TEXT NOT NULL,
            room_number   TEXT NOT NULL,
            meal_type     TEXT NOT NULL,
            date          TEXT NOT NULL,
            created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
    """)
    conn.commit()
    conn.close()


def send_critical_alert(room_number: str, category: str, summary: str):
    banner = (
        "\n" + "=" * 70 + "\n"
        f"  !! CRITICAL ALERT !!  Room {room_number}  |  {category}\n"
        f"  {summary}\n"
        "  ACTION REQUIRED: Dispatch staff immediately!\n"
        + "=" * 70 + "\n"
    )
    print(banner, flush=True)

    if TELEGRAM_WEBHOOK:
        payload = {
            "text": (
                f"🚨 *CRITICAL ALERT* 🚨\n"
                f"*Room:* {room_number}\n"
                f"*Category:* {category}\n"
                f"*Issue:* {summary}"
            )
        }
        try:
            requests.post(TELEGRAM_WEBHOOK, json=payload, timeout=5)
        except Exception:
            pass


def check_existing_tickets(room_number: str) -> str:
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, category, urgency, summary, report_count, created_at "
        "FROM tickets WHERE room_number=? AND status='OPEN' ORDER BY id DESC",
        (room_number,),
    )
    rows = cur.fetchall()
    conn.close()

    if not rows:
        return f"No open tickets found for room {room_number}."

    parts = [f"Open tickets for room {room_number}:"]
    for r in rows:
        dup = f" (reported {r['report_count']}x)" if r['report_count'] > 1 else ""
        parts.append(
            f"  Ticket #{r['id']}: [{r['urgency']}] {r['category']} - {r['summary']}{dup} (since {r['created_at']})"
        )
    return "\n".join(parts)


def log_maintenance_ticket(
    room_number: str, category: str, urgency: str, summary: str
) -> str:
    urgency = urgency.upper()
    if urgency not in URGENCY_RANK:
        urgency = "MEDIUM"

    category_clean = category.strip().title()

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, urgency, report_count FROM tickets "
        "WHERE room_number=? AND category=? AND status='OPEN' "
        "ORDER BY id DESC LIMIT 1",
        (room_number, category_clean),
    )
    existing = cur.fetchone()

    if existing:
        ticket_id = existing["id"]
        old_urgency = existing["urgency"]
        new_count = existing["report_count"] + 1

        final_urgency = (
            urgency
            if URGENCY_RANK.get(urgency, 0) > URGENCY_RANK.get(old_urgency, 0)
            else old_urgency
        )

        cur.execute(
            "UPDATE tickets SET report_count=?, urgency=? WHERE id=?",
            (new_count, final_urgency, ticket_id),
        )
        conn.commit()
        conn.close()

        result = (
            f"Duplicate detected: existing {category_clean} ticket #{ticket_id} for room {room_number} "
            f"updated (report count: {new_count}, urgency: {final_urgency})."
        )

        if final_urgency == "CRITICAL":
            send_critical_alert(room_number, category_clean, summary)

        return result

    cur.execute(
        "INSERT INTO tickets (room_number, category, urgency, summary) VALUES (?,?,?,?)",
        (room_number, category_clean, urgency, summary),
    )
    new_id = cur.lastrowid
    conn.commit()
    conn.close()

    if urgency == "CRITICAL":
        send_critical_alert(room_number, category_clean, summary)

    return (
        f"Ticket #{new_id} logged for room {room_number}: "
        f"[{urgency}] {category_clean} - {summary}."
    )


def log_meal_skip(student_name: str, room_number: str, meal_type: str) -> str:
    meal_type = meal_type.strip().title()
    today = date.today().isoformat()

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO meal_skips (student_name, room_number, meal_type, date) VALUES (?,?,?,?)",
        (student_name, room_number, meal_type, today),
    )
    conn.commit()
    conn.close()

    return (
        f"Meal skip logged: {student_name} (Room {room_number}) is skipping "
        f"{meal_type} today ({today})."
    )


def get_dashboard_state() -> dict:
    today = date.today().isoformat()
    conn = _get_conn()
    cur = conn.cursor()

    cur.execute(
        "SELECT id, room_number, category, urgency, summary, status, report_count, created_at "
        "FROM tickets ORDER BY id DESC"
    )
    tickets = [dict(r) for r in cur.fetchall()]

    cur.execute(
        "SELECT id, student_name, room_number, meal_type, date, created_at "
        "FROM meal_skips ORDER BY id DESC"
    )
    meal_skips = [dict(r) for r in cur.fetchall()]

    cur.execute(
        "SELECT meal_type, COUNT(*) as cnt FROM meal_skips WHERE date=? GROUP BY meal_type",
        (today,),
    )
    counts_raw = {r["meal_type"]: r["cnt"] for r in cur.fetchall()}
    conn.close()

    skip_counts = {
        "Breakfast": counts_raw.get("Breakfast", 0),
        "Lunch": counts_raw.get("Lunch", 0),
        "Dinner": counts_raw.get("Dinner", 0),
    }

    open_tickets = [t for t in tickets if t["status"] == "OPEN"]
    critical_count = sum(1 for t in open_tickets if t["urgency"] == "CRITICAL")

    return {
        "tickets": tickets,
        "meal_skips": meal_skips,
        "meal_skip_counts": skip_counts,
        "stats": {
            "open_tickets": len(open_tickets),
            "critical_alerts": critical_count,
            "total_skips_today": sum(skip_counts.values()),
        },
    }


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "check_existing_tickets",
            "description": (
                "Check all OPEN maintenance tickets for a given room number. "
                "Call this BEFORE logging a new maintenance ticket so you know if one already exists."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "room_number": {
                        "type": "string",
                        "description": "The room number to check, e.g. '304' or 'A-12'.",
                    }
                },
                "required": ["room_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "log_maintenance_ticket",
            "description": (
                "Log a new maintenance complaint or merge it with an existing open ticket "
                "for the same room and category. Handles deduplication automatically."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "room_number": {"type": "string", "description": "Room number of the resident."},
                    "category": {
                        "type": "string",
                        "enum": ["Electrical", "Plumbing", "Wi-Fi", "Housekeeping"],
                        "description": "Maintenance category.",
                    },
                    "urgency": {
                        "type": "string",
                        "enum": ["LOW", "MEDIUM", "CRITICAL"],
                        "description": "Urgency level: CRITICAL for safety risks, MEDIUM for significant inconvenience, LOW for minor issues.",
                    },
                    "summary": {"type": "string", "description": "Brief description of the issue."},
                },
                "required": ["room_number", "category", "urgency", "summary"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "log_meal_skip",
            "description": "Log that a student is skipping a specific meal today.",
            "parameters": {
                "type": "object",
                "properties": {
                    "student_name": {"type": "string", "description": "Full name of the student."},
                    "room_number": {"type": "string", "description": "Room number of the student."},
                    "meal_type": {
                        "type": "string",
                        "enum": ["Breakfast", "Lunch", "Dinner"],
                        "description": "Which meal they are skipping.",
                    },
                },
                "required": ["student_name", "room_number", "meal_type"],
            },
        },
    },
]

TOOL_DISPATCH = {
    "check_existing_tickets": lambda args: check_existing_tickets(**args),
    "log_maintenance_ticket": lambda args: log_maintenance_ticket(**args),
    "log_meal_skip": lambda args: log_meal_skip(**args),
}
