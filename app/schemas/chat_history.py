from pydantic import BaseModel

from app.schemas.chat import ChatSource


class ChatHistoryMessage(BaseModel):
    message_id: int
    question: str
    answer: str
    used_fallback: bool
    llm_provider: str
    llm_model_name: str
    retrieval_time_ms: float
    generation_time_ms: float
    prompt_preview: str
    created_at: str
    sources: list[ChatSource]


class ChatSessionResponse(BaseModel):
    session_id: str
    created_at: str
    updated_at: str
    total_messages: int
    messages: list[ChatHistoryMessage]
