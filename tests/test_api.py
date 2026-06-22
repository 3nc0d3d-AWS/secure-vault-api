"""End-to-end tests. They run fully offline — the AI layer uses its fallback
when no ANTHROPIC_API_KEY is present.
"""

import importlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import database, main, security


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # Point the database at a throwaway file for each test.
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(database, "DB_PATH", Path(db_file))
    importlib.reload(main)
    return TestClient(main.app)


def test_password_hashing_roundtrip():
    encoded = security.hash_password("super-secret")
    assert "super-secret" not in encoded  # never stored in the clear
    assert security.verify_password("super-secret", encoded)
    assert not security.verify_password("wrong", encoded)


def test_register_and_login(client):
    r = client.post("/users", json={"username": "dave", "password": "passw0rd123"})
    assert r.status_code == 201
    assert r.json()["username"] == "dave"

    ok = client.post("/login", json={"username": "dave", "password": "passw0rd123"})
    assert ok.status_code == 200 and ok.json()["authenticated"] is True

    bad = client.post("/login", json={"username": "dave", "password": "nope-nope-nope"})
    assert bad.status_code == 401


def test_duplicate_username_rejected(client):
    client.post("/users", json={"username": "eve", "password": "passw0rd123"})
    dup = client.post("/users", json={"username": "eve", "password": "passw0rd123"})
    assert dup.status_code == 409


def test_asset_upload_list_download(client):
    user = client.post("/users", json={"username": "fay", "password": "passw0rd123"}).json()
    uid = user["id"]

    upload = client.post(
        f"/users/{uid}/assets",
        files={"file": ("pic.png", b"\x89PNG\r\n\x1a\n binary data", "image/png")},
    )
    assert upload.status_code == 201
    asset = upload.json()
    assert asset["size_bytes"] > 0 and len(asset["sha256"]) == 64

    listing = client.get(f"/users/{uid}/assets").json()["assets"]
    assert len(listing) == 1 and listing[0]["filename"] == "pic.png"

    blob = client.get(f"/assets/{asset['id']}")
    assert blob.status_code == 200 and blob.content.startswith(b"\x89PNG")


def test_ai_endpoints_fallback(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    desc = client.post("/ai/describe", params={"filename": "sunset.jpg", "content_type": "image/jpeg"})
    assert desc.status_code == 200 and "sunset.jpg" in desc.json()["description"]

    tags = client.post("/ai/tag", json={"text": "a photo of a cat", "choices": ["cat", "dog", "car"]})
    assert tags.json()["tags"] == ["cat"]
