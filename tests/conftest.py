import importlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _fake_embed_text(text: str) -> list[float]:
    text_lower = text.lower()
    buckets = {
        "skills": 0,
        "experience": 1,
        "role": 2,
        "contact": 3,
    }
    vector = [0.0, 0.0, 0.0, 0.0]

    if any(token in text_lower for token in ["skill", "technology", "technologies", "stack", "php", "laravel", "react", "vue", "django"]):
        vector[buckets["skills"]] += 1.0
    if any(token in text_lower for token in ["experience", "years", "2022", "present"]):
        vector[buckets["experience"]] += 1.0
    if any(token in text_lower for token in ["developer", "engineer", "role", "profile", "function"]):
        vector[buckets["role"]] += 1.0
    if any(token in text_lower for token in ["rabat", "morocco", "@", "+212", "gmail"]):
        vector[buckets["contact"]] += 1.0

    if vector == [0.0, 0.0, 0.0, 0.0]:
        vector[0] = 0.1

    return vector


def _fake_embed_texts(texts: list[str]) -> list[list[float]]:
    return [_fake_embed_text(text) for text in texts]


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    data_dir = tmp_path / "data"
    uploads_dir = data_dir / "uploads"
    chroma_dir = data_dir / "chroma"
    database_path = data_dir / "app.db"

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("UPLOADS_DIR", str(uploads_dir))
    monkeypatch.setenv("CHROMA_DIR", str(chroma_dir))
    monkeypatch.setenv("DATABASE_PATH", str(database_path))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "test-embedding-model")
    monkeypatch.setenv("LLM_MODEL_NAME", "test-chat-model")

    import app.core.config as config_module
    import app.services.indexing as indexing_module
    import app.services.retrieval as retrieval_module
    import app.services.chat as chat_module
    import app.main as main_module

    config_module.get_settings.cache_clear()
    monkeypatch.setattr(indexing_module, "embed_texts", _fake_embed_texts)
    monkeypatch.setattr(retrieval_module, "embed_text", _fake_embed_text)

    def fake_generate_answer(question, matches):
        from app.services.llm import LLMResponse

        if not matches:
            return LLMResponse(
                answer="I do not have enough context to answer that question.",
                prompt=f"Prompt for: {question}",
                used_fallback=True,
            )

        return LLMResponse(
            answer=f"Answer from chunk {matches[0].chunk_index}: {matches[0].chunk_text[:120]}",
            prompt=f"Prompt for: {question}",
            used_fallback=False,
        )

    monkeypatch.setattr(chat_module, "generate_answer", fake_generate_answer)

    importlib.reload(main_module)
    main_module.app.state.settings = config_module.get_settings()

    with TestClient(main_module.app) as test_client:
        yield test_client
