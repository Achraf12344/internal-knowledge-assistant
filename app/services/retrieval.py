import logging
import re
from dataclasses import dataclass

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.db.session import get_connection
from app.services.embeddings import embed_text
from app.services.vector_store import get_collection
from app.utils.timers import Timer

logger = logging.getLogger(__name__)
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
TOKEN_ALIASES = {
    "exp": "experience",
    "yrs": "years",
    "yr": "year",
    "dev": "developer",
    "cv": "resume",
    "technos": "technologies",
    "techno": "technology",
    "fonction": "role",
}
QUERY_EXPANSIONS = {
    "technologies": {"skills", "stack", "tools", "frameworks"},
    "technology": {"skills", "stack", "tools", "frameworks"},
    "role": {"function", "position", "title", "job"},
    "experience": {"years", "background"},
    "developer": {"engineer", "web"},
}


@dataclass
class RetrievalMatch:
    vector_id: str
    document_id: int
    filename: str
    chunk_index: int
    chunk_text: str
    start_char: int
    end_char: int
    uploaded_at: str
    distance: float
    similarity_score: float
    ranking_score: float


@dataclass
class RetrievalResult:
    query: str
    top_k: int
    score_threshold: float | None
    retrieval_time_ms: float
    matches: list[RetrievalMatch]


def retrieve_chunks(
    *,
    query: str,
    top_k: int | None = None,
    score_threshold: float | None = None,
    user_id: int | None = None,
) -> RetrievalResult:
    settings = get_settings()
    normalized_query = query.strip()
    if not normalized_query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query must not be empty.",
        )
    expanded_query = _expand_query(normalized_query)

    effective_top_k = top_k or settings.retrieval_default_top_k
    candidate_count = min(effective_top_k * settings.retrieval_candidate_multiplier, 20)
    effective_threshold = (
        score_threshold
        if score_threshold is not None
        else settings.retrieval_score_threshold
    )

    timer = Timer()
    collection = get_collection()
    if collection.count() == 0:
        retrieval_time_ms = timer.elapsed_ms()
        logger.info(
            "retrieval query=%r top_k=%s threshold=%s matches=%s duration_ms=%s",
            normalized_query,
            effective_top_k,
            effective_threshold,
            0,
            retrieval_time_ms,
        )
        return RetrievalResult(
            query=normalized_query,
            top_k=effective_top_k,
            score_threshold=effective_threshold,
            retrieval_time_ms=retrieval_time_ms,
            matches=[],
        )

    query_kwargs = {
        "query_embeddings": [embed_text(expanded_query)],
        "n_results": candidate_count,
        "include": ["documents", "metadatas", "distances"],
    }
    if user_id is not None:
        query_kwargs["where"] = {"user_id": user_id}

    results = collection.query(**query_kwargs)
    matches = _build_matches(
        results,
        effective_threshold,
        expanded_query,
        accessible_document_ids=_get_accessible_document_ids(user_id),
    )
    matches = matches[:effective_top_k]
    retrieval_time_ms = timer.elapsed_ms()
    logger.info(
        "retrieval query=%r top_k=%s threshold=%s matches=%s duration_ms=%s",
        normalized_query,
        effective_top_k,
        effective_threshold,
        len(matches),
        retrieval_time_ms,
    )

    return RetrievalResult(
        query=normalized_query,
        top_k=effective_top_k,
        score_threshold=effective_threshold,
        retrieval_time_ms=retrieval_time_ms,
        matches=matches,
    )


def _build_matches(
    results: dict,
    score_threshold: float | None,
    query: str,
    *,
    accessible_document_ids: set[int] | None,
) -> list[RetrievalMatch]:
    settings = get_settings()
    ids = results.get("ids", [[]])[0]
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    query_tokens = _normalize_tokens(query)
    ranked_matches: list[tuple[float, RetrievalMatch]] = []
    for vector_id, document, metadata, distance in zip(
        ids, documents, metadatas, distances, strict=False
    ):
        document_id = int(metadata["document_id"])
        if (
            accessible_document_ids is not None
            and document_id not in accessible_document_ids
        ):
            continue

        distance_value = float(distance)
        if score_threshold is not None and distance_value > score_threshold:
            continue

        similarity_score = 1.0 / (1.0 + max(distance_value, 0.0))
        ranking_score = _compute_hybrid_score(
            query=query,
            query_tokens=query_tokens,
            match_similarity_score=similarity_score,
            match_text=str(document),
            semantic_weight=settings.retrieval_semantic_weight,
            lexical_weight=settings.retrieval_lexical_weight,
        )
        match = RetrievalMatch(
                vector_id=vector_id,
                document_id=document_id,
                filename=str(metadata["filename"]),
                chunk_index=int(metadata["chunk_index"]),
                chunk_text=str(document),
                start_char=int(metadata["start_char"]),
                end_char=int(metadata["end_char"]),
                uploaded_at=str(metadata["uploaded_at"]),
                distance=distance_value,
                similarity_score=round(similarity_score, 6),
                ranking_score=round(ranking_score, 6),
        )
        ranked_matches.append((ranking_score, match))

    ranked_matches.sort(
        key=lambda item: (item[0], item[1].similarity_score),
        reverse=True,
    )
    return [match for _, match in ranked_matches]


def _get_accessible_document_ids(user_id: int | None) -> set[int] | None:
    if user_id is None:
        return None

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id
            FROM documents
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchall()

    return {int(row["id"]) for row in rows}


def _compute_rerank_score(query: str, match: RetrievalMatch) -> float:
    return _compute_hybrid_score(
        query=query,
        query_tokens=_normalize_tokens(query),
        match_similarity_score=match.similarity_score,
        match_text=match.chunk_text,
        semantic_weight=get_settings().retrieval_semantic_weight,
        lexical_weight=get_settings().retrieval_lexical_weight,
    )


def _compute_hybrid_score(
    *,
    query: str,
    query_tokens: set[str],
    match_similarity_score: float,
    match_text: str,
    semantic_weight: float,
    lexical_weight: float,
) -> float:
    chunk_tokens = _normalize_tokens(match_text)
    lexical_score = _compute_lexical_score(query, query_tokens, chunk_tokens, match_text)
    return (match_similarity_score * semantic_weight) + (lexical_score * lexical_weight)


def _compute_lexical_score(
    query: str,
    query_tokens: set[str],
    chunk_tokens: set[str],
    chunk_text: str,
) -> float:
    if not query_tokens:
        return 0.0

    overlap_ratio = len(query_tokens & chunk_tokens) / len(query_tokens)
    query_lower = query.lower()
    chunk_lower = chunk_text.lower()

    phrase_boost = 0.0
    if query_lower in chunk_lower:
        phrase_boost += 0.2

    significant_tokens = [token for token in query_tokens if len(token) >= 4]
    if significant_tokens:
        significant_overlap = sum(token in chunk_tokens for token in significant_tokens) / len(significant_tokens)
    else:
        significant_overlap = overlap_ratio

    return min(1.0, (overlap_ratio * 0.55) + (significant_overlap * 0.35) + phrase_boost)


def _normalize_tokens(text: str) -> set[str]:
    tokens = TOKEN_PATTERN.findall(text.lower())
    normalized = {TOKEN_ALIASES.get(token, token) for token in tokens}
    return {token for token in normalized if token}


def _expand_query(query: str) -> str:
    tokens = list(_normalize_tokens(query))
    expanded_tokens = set(tokens)
    for token in tokens:
        expanded_tokens.update(QUERY_EXPANSIONS.get(token, set()))
    return " ".join(sorted(expanded_tokens))
