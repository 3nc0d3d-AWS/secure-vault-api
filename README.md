# Secure Vault API

A small, production-shaped backend that stores **users, credentials, and binary
assets (images)** securely, exposes them over a clean **REST API**, and adds
**AI-powered** description and tagging via the Claude API.

Built to demonstrate the engineering skills behind real apps — secure database
design, password handling done right, REST API design, automation scripting,
testing, and large-language-model integration — in one self-contained,
runnable project.

[![CI](https://github.com/3nc0d3d-AWS/secure-vault-api/actions/workflows/ci.yml/badge.svg)](https://github.com/3nc0d3d-AWS/secure-vault-api/actions)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## What it does

- **Stores structured records in SQLite** — usernames, securely hashed
  passwords, and binary image blobs, each with a SHA-256 checksum and a foreign
  key linking assets to their owner.
- **Never stores passwords in plaintext** — PBKDF2-HMAC-SHA256 with a unique
  per-user salt (600k iterations, OWASP-aligned) and constant-time verification.
- **Serves everything over a REST API** — register, log in, upload/list/download
  assets.
- **Integrates the Claude API** — generate alt-text for an image or classify
  free text into tags, with a local fallback so it runs offline.

## Skills shown

| Area | Where to look |
|------|---------------|
| Secure database design | [`app/database.py`](app/database.py) |
| Password hashing / auth | [`app/security.py`](app/security.py) |
| REST API design (FastAPI) | [`app/main.py`](app/main.py) |
| AI / LLM integration | [`app/ai.py`](app/ai.py) |
| Automation scripting | [`scripts/seed.py`](scripts/seed.py) |
| Testing | [`tests/test_api.py`](tests/test_api.py) |
| CI / DevOps | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |

## Quick start

```bash
git clone https://github.com/3nc0d3d-AWS/secure-vault-api.git
cd secure-vault-api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# (optional) enable live AI features
cp .env.example .env   # then add your ANTHROPIC_API_KEY

# seed some demo data and run the API
python -m scripts.seed
uvicorn app.main:app --reload
```

Open <http://localhost:8000/docs> for interactive API docs.

## Example requests

```bash
# register a user
curl -X POST localhost:8000/users \
  -H 'content-type: application/json' \
  -d '{"username": "alice", "password": "correct-horse-battery"}'

# upload an image
curl -X POST localhost:8000/users/1/assets -F 'file=@photo.png'

# AI-generated alt-text (uses Claude when ANTHROPIC_API_KEY is set)
curl -X POST 'localhost:8000/ai/describe?filename=photo.png&content_type=image/png'
```

## Tests

```bash
pytest -q
```

The suite runs fully offline — the AI layer falls back to deterministic local
logic when no API key is configured.

## Architecture

```
client ──HTTP──> FastAPI (app/main.py)
                    ├── security.py   hashing & verification
                    ├── database.py   SQLite: users + asset blobs
                    └── ai.py         Claude API (graceful fallback)
```

## Notes on security

This is a portfolio project. It demonstrates secure password storage, integrity
checksums, SQL parameterization, and timing-safe credential checks. A real
deployment would add session tokens / JWT auth, per-asset access control, rate
limiting, and object storage for large blobs — happy to talk through how.

## License

MIT — see [LICENSE](LICENSE).
