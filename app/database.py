"""SQLite schema and data-access layer.

Stores three kinds of record the way a small backend really does:

* users      — username + securely hashed password (never plaintext)
* assets     — binary blobs (e.g. profile pictures) tied to a user, with a
               SHA-256 checksum for integrity and deduplication

The connection uses WAL mode for better read/write concurrency and enforces
foreign keys so orphaned assets can't exist.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from . import security

DB_PATH = Path(__file__).resolve().parent.parent / "vault.db"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    # Resolve at call time (not as a default arg) so tests can override DB_PATH.
    if db_path is None:
        db_path = DB_PATH
    # check_same_thread=False: FastAPI may run the sync DB dependency and an
    # async route handler on different threads within one request.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at    TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS assets (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL,
            filename     TEXT NOT NULL,
            content_type TEXT NOT NULL,
            sha256       TEXT NOT NULL,
            data         BLOB NOT NULL,
            created_at   TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_assets_user ON assets (user_id);
        """
    )
    conn.commit()


# ----- users -----------------------------------------------------------------

def create_user(conn: sqlite3.Connection, username: str, password: str) -> int:
    cur = conn.execute(
        "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
        (username, security.hash_password(password), _utcnow()),
    )
    conn.commit()
    return int(cur.lastrowid)


def get_user(conn: sqlite3.Connection, user_id: int) -> Optional[sqlite3.Row]:
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def get_user_by_username(conn: sqlite3.Connection, username: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()


def verify_credentials(conn: sqlite3.Connection, username: str, password: str) -> bool:
    row = get_user_by_username(conn, username)
    if row is None:
        # Run a dummy verification anyway so response time doesn't reveal
        # whether the username exists.
        security.verify_password(password, "pbkdf2_sha256$1$00$00")
        return False
    return security.verify_password(password, row["password_hash"])


# ----- assets ----------------------------------------------------------------

def add_asset(
    conn: sqlite3.Connection,
    user_id: int,
    filename: str,
    content_type: str,
    data: bytes,
) -> dict:
    checksum = hashlib.sha256(data).hexdigest()
    cur = conn.execute(
        """INSERT INTO assets (user_id, filename, content_type, sha256, data, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (user_id, filename, content_type, checksum, data, _utcnow()),
    )
    conn.commit()
    return {
        "id": int(cur.lastrowid),
        "filename": filename,
        "content_type": content_type,
        "sha256": checksum,
        "size_bytes": len(data),
    }


def list_assets(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    rows = conn.execute(
        """SELECT id, filename, content_type, sha256, length(data) AS size_bytes, created_at
           FROM assets WHERE user_id = ? ORDER BY id""",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_asset(conn: sqlite3.Connection, asset_id: int) -> Optional[sqlite3.Row]:
    return conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
