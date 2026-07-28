from fastapi import APIRouter, Depends, File, Response, UploadFile, status

from app.api.deps import get_current_user
from app.schemas.document import DocumentUploadResponse
from app.services.auth import UserRecord
from app.services.ingestion import store_document

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    response: Response,
    file: UploadFile = File(...),
    current_user: UserRecord = Depends(get_current_user),
) -> DocumentUploadResponse:
    document = await store_document(file, user_id=current_user.id)
    if document.is_duplicate:
        response.status_code = status.HTTP_200_OK

    return DocumentUploadResponse(
        id=document.id,
        filename=document.filename,
        content_type=document.content_type,
        file_hash=document.file_hash,
        uploaded_at=document.uploaded_at,
        is_duplicate=document.is_duplicate,
        chunk_count=document.chunk_count,
        extracted_text_preview=document.extracted_text[:300],
    )
