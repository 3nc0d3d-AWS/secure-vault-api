#!/usr/bin/env python3
"""Automation script: seed the database with demo users and a sample asset.

Run it directly to get a populated ``vault.db`` you can explore:

    python -m scripts.seed
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import database  # noqa: E402

DEMO_USERS = [
    ("alice", "correct-horse-battery"),
    ("bob", "hunter2-but-longer"),
    ("carol", "s3cure-passphrase!"),
]

# A tiny 1x1 transparent PNG so the seed has a real binary asset.
SAMPLE_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
    "890000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)


def main() -> None:
    conn = database.get_connection()
    database.init_db(conn)

    for username, password in DEMO_USERS:
        if database.get_user_by_username(conn, username):
            print(f"skip  {username} (already exists)")
            continue
        user_id = database.create_user(conn, username, password)
        asset = database.add_asset(
            conn, user_id, "avatar.png", "image/png", SAMPLE_PNG
        )
        print(f"added {username} (id={user_id}) with asset sha={asset['sha256'][:12]}")

    conn.close()
    print("seed complete ->", database.DB_PATH)


if __name__ == "__main__":
    main()
