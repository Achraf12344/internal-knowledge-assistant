from dataclasses import dataclass

from fastapi import HTTPException, status
from openai import OpenAI

from app.core.config import get_settings
from app.prompts.qa_prompt import build_qa_prompt
from app.services.retrieval import RetrievalMatch

_client: OpenAI | None = None


@dataclass
class LLMResponse:
    answer: str
    prompt: str
    used_fallback: bool


def _get_client() -> OpenAI:
    global _client
    settings = get_settings()
    if not settings.openai_api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OPENAI_API_KEY is not configured.",
        )
    if _client is None:
        _client = OpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.openai_timeout_seconds,
            max_retries=settings.openai_max_retries,
        )
    return _client


def generate_answer(question: str, matches: list[RetrievalMatch]) -> LLMResponse:
    prompt = build_qa_prompt(question, matches)

    if not matches:
        return LLMResponse(
            answer="I do not have enough context to answer that question.",
            prompt=prompt,
            used_fallback=True,
        )

    settings = get_settings()
    response = _get_client().responses.create(
        model=settings.llm_model_name,
        input=prompt,
    )

    return LLMResponse(
        answer=response.output_text,
        prompt=prompt,
        used_fallback=False,
    )
