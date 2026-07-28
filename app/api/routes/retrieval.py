from fastapi import APIRouter

from app.schemas.retrieval import (
    RetrievalQueryRequest,
    RetrievalQueryResponse,
    RetrievedChunk,
)
from app.services.retrieval import retrieve_chunks

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


@router.post("/query", response_model=RetrievalQueryResponse)
async def query_retrieval(request: RetrievalQueryRequest) -> RetrievalQueryResponse:
    result = retrieve_chunks(
        query=request.query,
        top_k=request.top_k,
        score_threshold=request.score_threshold,
    )

    return RetrievalQueryResponse(
        query=result.query,
        top_k=result.top_k,
        score_threshold=result.score_threshold,
        retrieval_time_ms=result.retrieval_time_ms,
        total_matches=len(result.matches),
        chunks=[
            RetrievedChunk(
                vector_id=match.vector_id,
                document_id=match.document_id,
                filename=match.filename,
                chunk_index=match.chunk_index,
                chunk_text=match.chunk_text,
                start_char=match.start_char,
                end_char=match.end_char,
                uploaded_at=match.uploaded_at,
                distance=match.distance,
                similarity_score=match.similarity_score,
            )
            for match in result.matches
        ],
    )
