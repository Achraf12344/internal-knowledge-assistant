import sqlite3
from pathlib import Path


SAMPLE_RESUME = """ALAMI ACHRAF
Rabat, Morocco · +212 7 62 62 83 23 · achrafalami611@gmail.com
PROFILE
Full-stack web developer with 3+ years of experience shipping scalable applications.
CORE SKILLS
Backend: PHP 8, Laravel 11, Django 5
Frontend: Vue 3, React 19, Next.js 15, TypeScript
EXPERIENCE
Web Developer — RFC Digital · Aug 2022 – Present
"""

LONG_RESUME = """ALAMI ACHRAF
Rabat, Morocco · +212 7 62 62 83 23 · achrafalami611@gmail.com
PROFILE
Full-stack web developer with 3+ years of experience shipping scalable applications across healthcare, automotive, government, and industrial sectors.
CORE SKILLS
Backend: PHP 8, Laravel 11, Django 5, REST APIs, Redis, RabbitMQ
Frontend: Vue 3, React 19, Next.js 15, TypeScript, Tailwind CSS
Data & Infra: MySQL, PostgreSQL, Docker, Linux, Nginx
SELECTED PROJECTS
Built healthcare staffing workflows, dashboards, exports, notifications, and secure deployments.
Created institutional CMS tools, audit trails, multilingual content flows, and API integrations.
EXPERIENCE
Web Developer — RFC Digital · Aug 2022 – Present
Delivered backend and frontend features, integrations, testing, CI/CD, and secure deployments.
EDUCATION
Professional License, Web Technology & Programming.
"""


def _db_path(client) -> Path:
    return Path(client.app.state._state["settings"].database_path) if "settings" in client.app.state._state else Path("data/app.db")


def test_file_upload_and_duplicate(client):
    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("resume.md", SAMPLE_RESUME.encode("utf-8"), "text/markdown")},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["filename"] == "resume.md"
    assert payload["is_duplicate"] is False
    assert payload["chunk_count"] >= 1
    assert "3+ years of experience" in payload["extracted_text_preview"]

    duplicate = client.post(
        "/api/v1/documents/upload",
        files={"file": ("resume.md", SAMPLE_RESUME.encode("utf-8"), "text/markdown")},
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["is_duplicate"] is True


def test_document_parsing_and_chunking(client):
    long_text = "Profile\n" + ("Laravel React Django testing deployment " * 80)

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("long_resume.md", long_text.encode("utf-8"), "text/markdown")},
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["chunk_count"] > 1

    db_path = _db_path(client)
    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            "SELECT extracted_text FROM documents WHERE id = ?",
            (payload["id"],),
        ).fetchone()
        chunk_rows = connection.execute(
            "SELECT chunk_index, chunk_text FROM document_chunks WHERE document_id = ? ORDER BY chunk_index",
            (payload["id"],),
        ).fetchall()

    assert row is not None
    assert "Laravel React Django" in row[0]
    assert len(chunk_rows) == payload["chunk_count"]
    assert chunk_rows[0][0] == 0


def test_retrieval_returns_relevant_chunk(client):
    client.post(
        "/api/v1/documents/upload",
        files={"file": ("resume.md", LONG_RESUME.encode("utf-8"), "text/markdown")},
    )

    response = client.post(
        "/api/v1/retrieval/query",
        json={"query": "which technos achraf has ?", "top_k": 4},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_matches"] >= 1
    assert any(
        any(token in chunk["chunk_text"].lower() for token in ["react", "vue", "laravel", "django", "skills"])
        for chunk in payload["chunks"]
    )


def test_chat_endpoint_persists_history(client):
    client.post(
        "/api/v1/documents/upload",
        files={"file": ("resume.md", LONG_RESUME.encode("utf-8"), "text/markdown")},
    )

    first = client.post(
        "/api/v1/chat/query",
        json={"question": "how many years of exp achraf has", "top_k": 4},
    )
    assert first.status_code == 200
    first_payload = first.json()
    assert first_payload["session_id"]
    assert first_payload["total_sources"] >= 1

    second = client.post(
        "/api/v1/chat/query",
        json={
            "session_id": first_payload["session_id"],
            "question": "which technos achraf has ?",
            "top_k": 4,
        },
    )
    assert second.status_code == 200

    history = client.get(f"/api/v1/chat/{first_payload['session_id']}")
    assert history.status_code == 200
    history_payload = history.json()
    assert history_payload["total_messages"] == 2
    assert history_payload["messages"][0]["question"] == "how many years of exp achraf has"
    assert history_payload["messages"][1]["question"] == "which technos achraf has ?"


def test_empty_and_invalid_file_behavior(client):
    empty = client.post(
        "/api/v1/documents/upload",
        files={"file": ("empty.md", b"", "text/markdown")},
    )
    assert empty.status_code == 400
    assert empty.json()["error"]["message"] == "Uploaded file is empty."

    invalid = client.post(
        "/api/v1/documents/upload",
        files={"file": ("image.jpg", b"fake-image", "image/jpeg")},
    )
    assert invalid.status_code == 400
    assert "Unsupported file extension" in invalid.json()["error"]["message"]
