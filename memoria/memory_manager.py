"""
ZORRO - Memoria Persistente
Short-term : últimos N mensajes en RAM (contexto de conversación)
Long-term  : SQLite — cada interacción guardada con timestamp y session_id
Startup    : resumen de la sesión anterior inyectado en el system prompt
"""

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Optional

from config.config import DATA_DIR, MEMORY_MAX_HISTORY

DB_PATH = DATA_DIR / "zorro_memory.db"


class MemoryManager:

    def __init__(self, session_id: str = None, max_context: int = MEMORY_MAX_HISTORY):
        self.session_id  = session_id or str(uuid.uuid4())[:8]
        self.max_context = max_context
        self._db: Optional[sqlite3.Connection] = None

    # ── setup ─────────────────────────────────────────────────────────────────

    def load(self):
        self._db = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS messages (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT    NOT NULL,
                timestamp  REAL    NOT NULL,
                role       TEXT    NOT NULL,
                content    TEXT    NOT NULL
            );
            CREATE TABLE IF NOT EXISTS summaries (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT    NOT NULL,
                timestamp  REAL    NOT NULL,
                summary    TEXT    NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_messages_session
                ON messages(session_id, timestamp);
        """)
        self._db.commit()

    # ── escritura ─────────────────────────────────────────────────────────────

    def save_turn(self, user_msg: str, assistant_msg: str):
        """Guarda un intercambio completo en SQLite."""
        now = time.time()
        self._db.executemany(
            "INSERT INTO messages (session_id, timestamp, role, content) VALUES (?,?,?,?)",
            [
                (self.session_id, now,        "user",      user_msg),
                (self.session_id, now + 0.001, "assistant", assistant_msg),
            ],
        )
        self._db.commit()

    def save_summary(self, summary: str):
        """Guarda el resumen de la sesión actual."""
        self._db.execute(
            "INSERT INTO summaries (session_id, timestamp, summary) VALUES (?,?,?)",
            (self.session_id, time.time(), summary),
        )
        self._db.commit()

    # ── lectura ───────────────────────────────────────────────────────────────

    def get_recent_context(self, n: int = None) -> list[dict]:
        """
        Devuelve los últimos n mensajes de ESTA sesión como lista de dicts
        {"role": ..., "content": ...} — listos para inyectar en Ollama.
        """
        limit = n or self.max_context
        rows = self._db.execute(
            """
            SELECT role, content FROM messages
            WHERE session_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (self.session_id, limit),
        ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def get_last_session_summary(self) -> Optional[str]:
        """
        Devuelve el resumen de la SESIÓN ANTERIOR (no la actual).
        Usado al arrancar para dar contexto a Zorro.
        """
        row = self._db.execute(
            """
            SELECT summary FROM summaries
            WHERE session_id != ?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (self.session_id,),
        ).fetchone()
        return row["summary"] if row else None

    def get_last_session_messages(self, limit: int = 10) -> list[dict]:
        """
        Devuelve los últimos N mensajes de la sesión anterior.
        Usados para generar el resumen con el LLM.
        """
        # Buscar el session_id más reciente que no sea el actual
        row = self._db.execute(
            """
            SELECT session_id FROM messages
            WHERE session_id != ?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (self.session_id,),
        ).fetchone()

        if not row:
            return []

        prev_session = row["session_id"]
        rows = self._db.execute(
            """
            SELECT role, content FROM messages
            WHERE session_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (prev_session, limit),
        ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def total_messages(self) -> int:
        row = self._db.execute("SELECT COUNT(*) as n FROM messages").fetchone()
        return row["n"]

    def close(self):
        if self._db:
            self._db.close()
