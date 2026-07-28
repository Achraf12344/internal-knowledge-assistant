from dataclasses import dataclass
from datetime import UTC, datetime

from app.db.session import get_connection
from app.services.chunking import TextChunk, split_text
from app.services.embeddings import embed_texts
from app.services.vector_store import get_collection, get_collection_name


@dataclass
class IndexingResult:
    chunk_count: int
    vector_ids: list[str]


def index_document(
    *,
    document_id: int,
    user_id: int | None,
    filename: str,
    file_hash: str,
    uploaded_at: str,
    extracted_text: str,
) -> IndexingResult:
    collection_name = get_collection_name()
    existing_vector_ids = _get_existing_vector_ids(document_id, collection_name)
    if existing_vector_ids:
        return IndexingResult(chunk_count=len(existing_vector_ids), vector_ids=existing_vector_ids)

    chunks = split_text(extracted_text)
    if not chunks:
        return IndexingResult(chunk_count=0, vector_ids=[])

    vector_ids = [
        f"{collection_name}-doc-{document_id}-chunk-{chunk.chunk_index}"
        for chunk in chunks
    ]
    embeddings = embed_texts([chunk.text for chunk in chunks])
    metadata = [
        {
            "document_id": document_id,
            "user_id": user_id if user_id is not None else -1,
            "filename": filename,
            "file_hash": file_hash,
            "chunk_index": chunk.chunk_index,
            "start_char": chunk.start_char,
            "end_char": chunk.end_char,
            "uploaded_at": uploaded_at,
        }
        for chunk in chunks
    ]

    collection = get_collection()
    collection.upsert(
        ids=vector_ids,
        embeddings=embeddings,
        documents=[chunk.text for chunk in chunks],
        metadatas=metadata,
    )
    _persist_chunks(
        document_id=document_id,
        collection_name=collection_name,
        chunks=chunks,
        vector_ids=vector_ids,
    )

    return IndexingResult(chunk_count=len(chunks), vector_ids=vector_ids)


def _get_existing_vector_ids(document_id: int, collection_name: str) -> list[str]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT vector_id
            FROM document_chunks
            WHERE document_id = ? AND collection_name = ?
            ORDER BY chunk_index ASC
            """,
            (document_id, collection_name),
        ).fetchall()

    return [row["vector_id"] for row in rows]


def _persist_chunks(
    *,
    document_id: int,
    collection_name: str,
    chunks: list[TextChunk],
    vector_ids: list[str],
) -> None:
    created_at = datetime.now(UTC).isoformat()
    with get_connection() as connection:
        connection.executemany(
            """
            INSERT INTO document_chunks (
                document_id, collection_name, chunk_index, vector_id, chunk_text, start_char, end_char, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    document_id,
                    collection_name,
                    chunk.chunk_index,
                    vector_id,
                    chunk.text,
                    chunk.start_char,
                    chunk.end_char,
                    created_at,
                )
                for chunk, vector_id in zip(chunks, vector_ids, strict=True)
            ],
        )
        connection.commit()
