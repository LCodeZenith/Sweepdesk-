import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple


BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)
DEFAULT_DB_PATH = BASE_DIR / "sweepdesk_history.db"


class HistoryDatabase:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self._init_tables()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    target_dir TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    files_count INTEGER NOT NULL,
                    bytes_recoverable INTEGER NOT NULL,
                    undone INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS moves (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    source_path TEXT NOT NULL,
                    dest_path TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                )
            """)

    def record_session(
        self,
        target_dir: str,
        moves: List[Tuple[str, str]],
        bytes_recoverable: int,
    ) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO sessions (target_dir, created_at, files_count, bytes_recoverable)
                VALUES (?, ?, ?, ?)
                """,
                (target_dir, now, len(moves), bytes_recoverable),
            )
            session_id = cursor.lastrowid
            conn.executemany(
                """
                INSERT INTO moves (session_id, source_path, dest_path)
                VALUES (?, ?, ?)
                """,
                [(session_id, src, dst) for src, dst in moves],
            )
            return session_id

    def get_last_active_session(self) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM sessions
                WHERE undone = 0
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()
            return dict(row) if row else None

    def get_session_moves(self, session_id: int) -> List[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT source_path, dest_path
                FROM moves
                WHERE session_id = ?
                ORDER BY id DESC
                """,
                (session_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_session_undone(self, session_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET undone = 1 WHERE id = ?",
                (session_id,),
            )
