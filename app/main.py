"""FastAPI application exposing the vault as a REST API.

Endpoints
---------
POST   /users                      register a user (password stored hashed)
POST   /login                      verify credentials
POST   /users/{id}/assets          upload a binary asset (e.g. an image)
GET    /users/{id}/assets          list a user's assets (metadata only)
GET    /assets/{id}                download an asset
POST   /ai/describe                AI-generated description for an asset
POST   /ai/tag                     AI tag classification for free text
GET    /health                     liveness probe
"""

from __future__ import annotations

import sqlite3

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import __version__, ai, database

app = FastAPI(title="Secure Vault API", version=__version__)


def get_db():
    conn = database.get_connection()
    try:
        database.init_db(conn)
        yield conn
    finally:
        conn.close()


# ----- schemas ---------------------------------------------------------------

class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=256)


class TagRequest(BaseModel):
    text: str
    choices: list[str]


# ----- routes ----------------------------------------------------------------

@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "ai_enabled": ai.available()}


@app.post("/users", status_code=201)
def register(creds: Credentials, db: sqlite3.Connection = Depends(get_db)) -> dict:
    if database.get_user_by_username(db, creds.username):
        raise HTTPException(status_code=409, detail="username already taken")
    user_id = database.create_user(db, creds.username, creds.password)
    return {"id": user_id, "username": creds.username}


@app.post("/login")
def login(creds: Credentials, db: sqlite3.Connection = Depends(get_db)) -> dict:
    if not database.verify_credentials(db, creds.username, creds.password):
        raise HTTPException(status_code=401, detail="invalid credentials")
    return {"authenticated": True, "username": creds.username}


@app.post("/users/{user_id}/assets", status_code=201)
async def upload_asset(
    user_id: int,
    file: UploadFile = File(...),
    db: sqlite3.Connection = Depends(get_db),
) -> dict:
    if database.get_user(db, user_id) is None:
        raise HTTPException(status_code=404, detail="user not found")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty file")
    return database.add_asset(
        db, user_id, file.filename, file.content_type or "application/octet-stream", data
    )


@app.get("/users/{user_id}/assets")
def list_user_assets(
    user_id: int, db: sqlite3.Connection = Depends(get_db)
) -> dict:
    if database.get_user(db, user_id) is None:
        raise HTTPException(status_code=404, detail="user not found")
    return {"assets": database.list_assets(db, user_id)}


@app.get("/assets/{asset_id}")
def download_asset(asset_id: int, db: sqlite3.Connection = Depends(get_db)) -> Response:
    row = database.get_asset(db, asset_id)
    if row is None:
        raise HTTPException(status_code=404, detail="asset not found")
    return Response(content=row["data"], media_type=row["content_type"])


@app.post("/ai/describe")
def ai_describe(filename: str, content_type: str = "image/png") -> dict:
    return {"description": ai.describe_asset(filename, content_type)}


@app.post("/ai/tag")
def ai_tag(req: TagRequest) -> dict:
    return {"tags": ai.suggest_tags(req.text, req.choices)}
