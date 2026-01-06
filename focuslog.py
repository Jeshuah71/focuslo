#!/usr/bin/env python3
"""
FocusLog - tiny CLI study/reading tracker (SQLite)

Commands:
  init                      Create the database
  add   --subject ...        Add a session
  stats --days N             Show stats for last N days (default 7)
  export --out file.csv      Export all sessions to CSV
"""

from __future__ import annotations

import argparse
import csv
import os
import sqlite3
from datetime import datetime, date, timedelta
from typing import Optional, Tuple

DB_NAME = "focuslog.db"
VALID_COMPREHENSION = {"Poor", "Fair", "Good", "Great"}


def db_path() -> str:
    return os.path.join(os.getcwd(), DB_NAME)


def connect() -> sqlite3.Connection:
    return sqlite3.connect(db_path())


def init_db() -> None:
    with connect() as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_date TEXT NOT NULL,
                subject TEXT NOT NULL,
                minutes INTEGER NOT NULL,
                words INTEGER,
                comprehension TEXT,
                notes TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        con.execute("CREATE INDEX IF NOT EXISTS idx_sessions_date ON sessions(session_date);")
        con.execute("CREATE INDEX IF NOT EXISTS idx_sessions_subject ON sessions(subject);")


def parse_date(s: Optional[str]) -> str:
    if not s:
        return date.today().isoformat()
    try:
        # Accept YYYY-MM-DD
        return datetime.strptime(s, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError("Date must be YYYY-MM-DD")


def ensure_db_exists() -> None:
    if not os.path.exists(db_path()):
        raise SystemExit("Database not found. Run: python focuslog.py init")


def add_session(
    session_date: str,
    subject: str,
    minutes: int,
    words: Optional[int],
    comprehension: Optional[str],
    notes: Optional[str],
) -> None:
    if minutes <= 0:
        raise SystemExit("--minutes must be > 0")
    if words is not None and words < 0:
        raise SystemExit("--words must be >= 0")
    if comprehension is not None and comprehension not in VALID_COMPREHENSION:
        raise SystemExit(f"--comprehension must be one of: {', '.join(sorted(VALID_COMPREHENSION))}")

    created_at = datetime.now().isoformat(timespec="seconds")

    with connect() as con:
        con.execute(
            """
            INSERT INTO sessions (session_date, subject, minutes, words, comprehension, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (session_date, subject.strip(), minutes, words, comprehension, notes, created_at),
        )


def fetch_sessions_since(days: int) -> list[Tuple]:
    ensure_db_exists()
    start = (date.today() - timedelta(days=days - 1)).isoformat()  # inclusive window
    with connect() as con:
        cur = con.execute(
            """
            SELECT id, session_date, subject, minutes, words, comprehension, notes
            FROM sessions
            WHERE session_date >= ?
            ORDER BY session_date DESC, id DESC;
            """,
            (start,),
        )
        return cur.fetchall()


def compute_stats(rows: list[Tuple]) -> dict:
    total_minutes = 0
    total_words = 0
    words_minutes = 0  # minutes only where words exist
    by_subject: dict[str, dict[str, float]] = {}

    for (_id, _d, subj, mins, w, comp, _notes) in rows:
        total_minutes += int(mins)
        if w is not None:
            total_words += int(w)
            words_minutes += int(mins)

        if subj not in by_subject:
            by_subject[subj] = {"minutes": 0, "sessions": 0, "words": 0}
        by_subject[subj]["minutes"] += int(mins)
        by_subject[subj]["sessions"] += 1
        if w is not None:
            by_subject[subj]["words"] += int(w)

    avg_wpm = (total_words / words_minutes) if words_minutes > 0 else None

    return {
        "sessions": len(rows),
        "total_minutes": total_minutes,
        "total_words": total_words,
        "avg_wpm": avg_wpm,
        "by_subject": by_subject,
    }


def print_stats(days: int) -> None:
    rows = fetch_sessions_since(days)
    stats = compute_stats(rows)

    print(f"\nFocusLog Stats (last {days} days)")
    print("-" * 40)
    print(f"Sessions:      {stats['sessions']}")
    print(f"Total minutes: {stats['total_minutes']}")
    if stats["total_words"] > 0:
        print(f"Total words:   {stats['total_words']}")
    if stats["avg_wpm"] is not None:
        print(f"Avg WPM:       {stats['avg_wpm']:.1f}")

    print("\nBy subject:")
    if not stats["by_subject"]:
        print("  (no sessions yet)")
    else:
        for subj, s in sorted(stats["by_subject"].items(), key=lambda kv: kv[1]["minutes"], reverse=True):
            line = f"  - {subj}: {int(s['minutes'])} min across {int(s['sessions'])} session(s)"
            if s["words"] > 0:
                wpm = (s["words"] / s["minutes"]) if s["minutes"] > 0 else 0
                line += f", {int(s['words'])} words (~{wpm:.1f} WPM)"
            print(line)

    print("\nLast sessions:")
    for r in rows[:8]:
        _id, d, subj, mins, w, comp, notes = r
        wpm = (w / mins) if (w is not None and mins) else None
        extra = []
        if w is not None:
            extra.append(f"{w} words")
        if wpm is not None:
            extra.append(f"{wpm:.1f} wpm")
        if comp:
            extra.append(comp)
        if notes:
            extra.append(f"notes: {notes[:40]}{'...' if len(notes) > 40 else ''}")
        extra_str = " | ".join(extra) if extra else ""
        print(f"  [{d}] {subj} - {mins} min" + (f"  ({extra_str})" if extra_str else ""))

    print("")


def export_csv(out_file: str) -> None:
    ensure_db_exists()
    with connect() as con:
        cur = con.execute(
            """
            SELECT id, session_date, subject, minutes, words, comprehension, notes, created_at
            FROM sessions
            ORDER BY session_date ASC, id ASC;
            """
        )
        rows = cur.fetchall()

    headers = ["id", "session_date", "su_]()
