"""
SQLite storage for run history
"""

import sqlite3
from config.constants import RUNS_DB_PATH
from observability.logging import get_logger

logger = get_logger()


def init_runs_db():
    conn = sqlite3.connect(RUNS_DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS runs(
                 thread_id TEXT PRIMARY KEY,
                 topic TEXT,
                 duration INTEGER,
                 orientation TEXT,
                 status TEXT,
                 title TEXT,
                 video_path TEXT,
                 thumbnail_path TEXT,
                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP                
        )
    """)
    conn.commit()
    conn.close()
    logger.info("Runs database initialized")


def create_run(request, thread_id):
    conn = sqlite3.connect(RUNS_DB_PATH)
    conn.execute(
         "INSERT INTO runs (thread_id, topic, duration, orientation, status) VALUES (?,?,?,?,?)",
         (thread_id, request.topic, request.duration, request.orientation, "running")
    )
    conn.commit()
    conn.close()
    logger.info(f"Run created: {thread_id}")


def update_runs(state, thread_id):
    conn = sqlite3.connect(RUNS_DB_PATH)
    conn.execute(
        "UPDATE runs SET status=?, title=?, video_path=?, thumbnail_path=? WHERE thread_id=?",
        ("done", state.get("title"), state.get("video_path"), state.get("thumbnail_path"), thread_id)
    )
    conn.commit()
    conn.close()
    logger.info(f"Run updated: {thread_id}")


def get_all_runs():
    conn = sqlite3.connect(RUNS_DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM runs ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_run(thread_id: str):
    conn = sqlite3.connect(RUNS_DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM runs WHERE thread_id=?", (thread_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_run(thread_id: str):
    conn = sqlite3.connect(RUNS_DB_PATH)
    conn.execute("DELETE FROM runs WHERE thread_id=?", (thread_id,))
    conn.commit()
    conn.close()
    logger.info(f"Run deleted: {thread_id}")