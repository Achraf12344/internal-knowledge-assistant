from pydantic import BaseModel, Field


class RetrievalQueryRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=20)
    score_threshold: float | None = Field(default=None, ge=0)


class RetrievedChunk(BaseModel):
    vector_id: str
    document_id: int
    filename: str
    chunk_index: int
    chunk_text: str
    start_char: int
    end_char: int
    uploaded_at: str
    distance: float
    similarity_score: float


class RetrievalQueryResponse(BaseModel):
    query: str
    top_k: int
    score_threshold: float | None
    retrieval_time_ms: float
    total_matches: int
    chunks: list[RetrievedChunk]
