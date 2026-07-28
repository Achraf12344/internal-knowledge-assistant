from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.schemas.chat_history import ChatHistoryMessage, ChatSessionResponse
from app.schemas.chat import ChatQueryRequest, ChatQueryResponse, ChatSource
from app.services.auth import UserRecord
from app.services.chat_history import get_chat_session
from app.services.chat import answer_question

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/query", response_model=ChatQueryResponse)
async def query_chat(
    request: ChatQueryRequest,
    current_user: UserRecord = Depends(get_current_user),
) -> ChatQueryResponse:
    result = answer_question(
        user_id=current_user.id,
        question=request.question,
        session_id=request.session_id,
        top_k=request.top_k,
        score_threshold=request.score_threshold,
    )

    return ChatQueryResponse(
        session_id=result.session_id,
        message_id=result.message_id,
        question=result.question,
        answer=result.answer,
        used_fallback=result.used_fallback,
        llm_provider=result.llm_provider,
        llm_model_name=result.llm_model_name,
        retrieval_time_ms=result.retrieval_time_ms,
        generation_time_ms=result.generation_time_ms,
        total_sources=len(result.sources),
        sources=[
            ChatSource(
                vector_id=source.vector_id,
                document_id=source.document_id,
                filename=source.filename,
                chunk_index=source.chunk_index,
                start_char=source.start_char,
                end_char=source.end_char,
                similarity_score=source.similarity_score,
            )
            for source in result.sources
        ],
        prompt_preview=result.prompt[:800],
    )


@router.get("/{session_id}", response_model=ChatSessionResponse)
async def get_chat(
    session_id: str,
    current_user: UserRecord = Depends(get_current_user),
) -> ChatSessionResponse:
    session = get_chat_session(session_id, current_user.id)

    return ChatSessionResponse(
        session_id=session.session_id,
        created_at=session.created_at,
        updated_at=session.updated_at,
        total_messages=len(session.messages),
        messages=[
            ChatHistoryMessage(
                message_id=message.message_id,
                question=message.question,
                answer=message.answer,
                used_fallback=message.used_fallback,
                llm_provider=message.llm_provider,
                llm_model_name=message.llm_model_name,
                retrieval_time_ms=message.retrieval_time_ms,
                generation_time_ms=message.generation_time_ms,
                prompt_preview=message.prompt_preview,
                created_at=message.created_at,
                sources=[
                    ChatSource(
                        vector_id=source.vector_id,
                        document_id=source.document_id,
                        filename=source.filename,
                        chunk_index=source.chunk_index,
                        start_char=source.start_char,
                        end_char=source.end_char,
                        similarity_score=source.similarity_score,
                    )
                    for source in message.sources
                ],
            )
            for message in session.messages
        ],
    )
