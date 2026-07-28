from pydantic import BaseModel


class DocumentUploadResponse(BaseModel):
    id: int
    filename: str
    content_type: str
    file_hash: str
    uploaded_at: str
    is_duplicate: bool
    chunk_count: int
    extracted_text_preview: str
