from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException, status

from app.db.session import get_connection
from app.services.retrieval import RetrievalMatch


@dataclass
class PersistedChatMessage:
    session_id: str
    message_id: int


@dataclass
class StoredChatSource:
    vector_id: str
    document_id: int
    filename: str
    chunk_index: int
    start_char: int
    end_char: int
    similarity_score: float


@dataclass
class StoredChatMessage:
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
    sources: list[StoredChatSource]


@dataclass
class StoredChatSession:
    session_id: str
    created_at: str
    updated_at: str
    messages: list[StoredChatMessage]


def persist_chat_interaction(
    *,
    user_id: int,
    session_id: str | None,
    question: str,
    answer: str,
    used_fallback: bool,
    llm_provider: str,
    llm_model_name: str,
    retrieval_time_ms: float,
    generation_time_ms: float,
    prompt_preview: str,
    sources: list[RetrievalMatch],
) -> PersistedChatMessage:
    active_session_id = session_id or str(uuid4())
    timestamp = datetime.now(UTC).isoformat()

    with get_connection() as connection:
        _ensure_session(connection, active_session_id, user_id, timestamp)
        cursor = connection.execute(
            """
            INSERT INTO chat_messages (
                session_id, question, answer, used_fallback, llm_provider, llm_model_name,
                retrieval_time_ms, generation_time_ms, prompt_preview, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                active_session_id,
                question,
                answer,
                int(used_fallback),
                llm_provider,
                llm_model_name,
                retrieval_time_ms,
                generation_time_ms,
                prompt_preview,
                timestamp,
            ),
        )
        message_id = int(cursor.lastrowid)

        if sources:
            connection.executemany(
                """
                INSERT INTO chat_message_sources (
                    message_id, vector_id, document_id, filename, chunk_index,
                    start_char, end_char, similarity_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        message_id,
                        source.vector_id,
                        source.document_id,
                        source.filename,
                        source.chunk_index,
                        source.start_char,
                        source.end_char,
                        source.similarity_score,
                    )
                    for source in sources
                ],
            )

        connection.execute(
            """
            UPDATE chat_sessions
            SET updated_at = ?
            WHERE id = ?
            """,
            (timestamp, active_session_id),
        )
        connection.commit()

    return PersistedChatMessage(session_id=active_session_id, message_id=message_id)


def get_chat_session(session_id: str, user_id: int) -> StoredChatSession:
    with get_connection() as connection:
        session_row = connection.execute(
            """
            SELECT id, created_at, updated_at
            FROM chat_sessions
            WHERE id = ? AND user_id = ?
            """,
            (session_id, user_id),
        ).fetchone()

        if session_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found.",
            )

        message_rows = connection.execute(
            """
            SELECT id, question, answer, used_fallback, llm_provider, llm_model_name,
                   retrieval_time_ms, generation_time_ms, prompt_preview, created_at
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY created_at ASC, id ASC
            """,
            (session_id,),
        ).fetchall()

        messages = [
            StoredChatMessage(
                message_id=row["id"],
                question=row["question"],
                answer=row["answer"],
                used_fallback=bool(row["used_fallback"]),
                llm_provider=row["llm_provider"],
                llm_model_name=row["llm_model_name"],
                retrieval_time_ms=float(row["retrieval_time_ms"]),
                generation_time_ms=float(row["generation_time_ms"]),
                prompt_preview=row["prompt_preview"],
                created_at=row["created_at"],
                sources=_get_message_sources(connection, row["id"]),
            )
            for row in message_rows
        ]

    return StoredChatSession(
        session_id=session_row["id"],
        created_at=session_row["created_at"],
        updated_at=session_row["updated_at"],
        messages=messages,
    )


def _ensure_session(
    connection,
    session_id: str,
    user_id: int,
    timestamp: str,
) -> None:
    existing = connection.execute(
        """
        SELECT id
        FROM chat_sessions
        WHERE id = ? AND user_id = ?
        """,
        (session_id, user_id),
    ).fetchone()

    if existing is None:
        connection.execute(
            """
            INSERT INTO chat_sessions (id, user_id, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, user_id, timestamp, timestamp),
        )


def _get_message_sources(connection, message_id: int) -> list[StoredChatSource]:
    rows = connection.execute(
        """
        SELECT vector_id, document_id, filename, chunk_index, start_char, end_char, similarity_score
        FROM chat_message_sources
        WHERE message_id = ?
        ORDER BY id ASC
        """,
        (message_id,),
    ).fetchall()

    return [
        StoredChatSource(
            vector_id=row["vector_id"],
            document_id=int(row["document_id"]),
            filename=row["filename"],
            chunk_index=int(row["chunk_index"]),
            start_char=int(row["start_char"]),
            end_char=int(row["end_char"]),
            similarity_score=float(row["similarity_score"]),
        )
        for row in rows
    ]
