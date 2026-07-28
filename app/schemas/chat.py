from pydantic import BaseModel, Field


class ChatQueryRequest(BaseModel):
    question: str = Field(min_length=1)
    session_id: str | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)
    score_threshold: float | None = Field(default=None, ge=0)


class ChatSource(BaseModel):
    vector_id: str
    document_id: int
    filename: str
    chunk_index: int
    start_char: int
    end_char: int
    similarity_score: float


class ChatQueryResponse(BaseModel):
    session_id: str
    message_id: int
    question: str
    answer: str
    used_fallback: bool
    llm_provider: str
    llm_model_name: str
    retrieval_time_ms: float
    generation_time_ms: float
    total_sources: int
    sources: list[ChatSource]
    prompt_preview: str
