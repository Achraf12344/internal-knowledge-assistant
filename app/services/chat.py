import logging
from dataclasses import dataclass

from app.core.config import get_settings
from app.services.chat_history import persist_chat_interaction
from app.services.llm import generate_answer
from app.services.retrieval import RetrievalMatch, retrieve_chunks
from app.utils.timers import Timer

logger = logging.getLogger(__name__)


@dataclass
class ChatResult:
    session_id: str
    message_id: int
    question: str
    answer: str
    used_fallback: bool
    llm_provider: str
    llm_model_name: str
    retrieval_time_ms: float
    generation_time_ms: float
    sources: list[RetrievalMatch]
    prompt: str


def answer_question(
    *,
    user_id: int,
    question: str,
    session_id: str | None = None,
    top_k: int | None = None,
    score_threshold: float | None = None,
) -> ChatResult:
    settings = get_settings()
    retrieval_result = retrieve_chunks(
        query=question,
        top_k=top_k,
        score_threshold=score_threshold,
        user_id=user_id,
    )
    filtered_matches = _select_useful_matches(retrieval_result.matches)

    generation_timer = Timer()
    llm_response = generate_answer(question, filtered_matches)
    generation_time_ms = generation_timer.elapsed_ms()

    logger.info(
        "generation question=%r provider=%s model=%s used_fallback=%s sources=%s duration_ms=%s",
        question,
        settings.llm_provider,
        settings.llm_model_name,
        llm_response.used_fallback,
        len(filtered_matches),
        generation_time_ms,
    )
    persisted = persist_chat_interaction(
        user_id=user_id,
        session_id=session_id,
        question=question,
        answer=llm_response.answer,
        used_fallback=llm_response.used_fallback,
        llm_provider=settings.llm_provider,
        llm_model_name=settings.llm_model_name,
        retrieval_time_ms=retrieval_result.retrieval_time_ms,
        generation_time_ms=generation_time_ms,
        prompt_preview=llm_response.prompt[:800],
        sources=filtered_matches,
    )

    return ChatResult(
        session_id=persisted.session_id,
        message_id=persisted.message_id,
        question=question,
        answer=llm_response.answer,
        used_fallback=llm_response.used_fallback,
        llm_provider=settings.llm_provider,
        llm_model_name=settings.llm_model_name,
        retrieval_time_ms=retrieval_result.retrieval_time_ms,
        generation_time_ms=generation_time_ms,
        sources=filtered_matches,
        prompt=llm_response.prompt,
    )


def _select_useful_matches(matches: list[RetrievalMatch]) -> list[RetrievalMatch]:
    settings = get_settings()
    filtered = [
        match
        for match in matches
        if match.ranking_score >= settings.generation_min_similarity_score
    ]
    if filtered:
        return filtered
    return matches[:1]
