from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from app.core.config import get_settings
from app.db.session import get_connection
from app.services.indexing import index_document
from app.utils.file_hash import generate_file_hash

ALLOWED_CONTENT_TYPES = {
    ".pdf": {"application/pdf", "application/octet-stream"},
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
}
ALLOWED_SUFFIXES = {".pdf", ".txt", ".md"}


@dataclass
class StoredDocument:
    id: int
    filename: str
    content_type: str
    file_hash: str
    file_path: str
    extracted_text: str
    uploaded_at: str
    chunk_count: int
    is_duplicate: bool = False


async def store_document(upload: UploadFile, user_id: int | None = None) -> StoredDocument:
    settings = get_settings()
    filename = upload.filename or "uploaded_file"
    suffix = Path(filename).suffix.lower()
    content_type = upload.content_type or _guess_content_type(suffix)

    _validate_upload(filename=filename, content_type=content_type, suffix=suffix)

    content = await upload.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Uploaded file exceeds the maximum allowed size.",
        )

    file_hash = generate_file_hash(content)
    existing = _get_document_by_hash(file_hash)
    if existing is not None:
        if existing.chunk_count == 0:
            indexing_result = index_document(
                document_id=existing.id,
                user_id=user_id,
                filename=existing.filename,
                file_hash=existing.file_hash,
                uploaded_at=existing.uploaded_at,
                extracted_text=existing.extracted_text,
            )
            existing.chunk_count = indexing_result.chunk_count
        existing.is_duplicate = True
        return existing

    extracted_text = _extract_text(content=content, suffix=suffix)
    if not extracted_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No extractable text was found in the uploaded file.",
        )

    stored_filename = f"{file_hash}{suffix}"
    file_path = settings.uploads_dir / stored_filename
    file_path.write_bytes(content)

    uploaded_at = datetime.now(UTC).isoformat()
    document_id = _insert_document(
        filename=filename,
        user_id=user_id,
        content_type=content_type,
        file_hash=file_hash,
        file_path=str(file_path),
        extracted_text=extracted_text,
        uploaded_at=uploaded_at,
    )
    indexing_result = index_document(
        document_id=document_id,
        user_id=user_id,
        filename=filename,
        file_hash=file_hash,
        uploaded_at=uploaded_at,
        extracted_text=extracted_text,
    )

    return StoredDocument(
        id=document_id,
        filename=filename,
        content_type=content_type,
        file_hash=file_hash,
        file_path=str(file_path),
        extracted_text=extracted_text,
        uploaded_at=uploaded_at,
        chunk_count=indexing_result.chunk_count,
    )


def _validate_upload(*, filename: str, content_type: str, suffix: str) -> None:
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension. Allowed: pdf, txt, md.",
        )
    if content_type not in ALLOWED_CONTENT_TYPES[suffix]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported content type for upload.",
        )
    if not filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required.",
        )


def _guess_content_type(suffix: str) -> str:
    mapping = {
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".md": "text/markdown",
    }
    return mapping.get(suffix, "application/octet-stream")


def _extract_text(*, content: bytes, suffix: str) -> str:
    if suffix in {".txt", ".md"}:
        return content.decode("utf-8")
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported file type for text extraction.",
    )


def _get_document_by_hash(file_hash: str) -> StoredDocument | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, filename, content_type, file_hash, file_path, extracted_text, uploaded_at
            FROM documents
            WHERE file_hash = ?
            """,
            (file_hash,),
        ).fetchone()

    if row is None:
        return None

    return StoredDocument(
        id=row["id"],
        filename=row["filename"],
        content_type=row["content_type"],
        file_hash=row["file_hash"],
        file_path=row["file_path"],
        extracted_text=row["extracted_text"],
        uploaded_at=row["uploaded_at"],
        chunk_count=_get_chunk_count(row["id"]),
    )


def _insert_document(
    *,
    filename: str,
    user_id: int | None,
    content_type: str,
    file_hash: str,
    file_path: str,
    extracted_text: str,
    uploaded_at: str,
) -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO documents (
                user_id, filename, content_type, file_hash, file_path, extracted_text, uploaded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, filename, content_type, file_hash, file_path, extracted_text, uploaded_at),
        )
        connection.commit()
        return int(cursor.lastrowid)


def _get_chunk_count(document_id: int) -> int:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS chunk_count
            FROM document_chunks
            WHERE document_id = ?
            """,
            (document_id,),
        ).fetchone()

    return int(row["chunk_count"]) if row is not None else 0
