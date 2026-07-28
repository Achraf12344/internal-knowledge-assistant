from app.services.retrieval import RetrievalMatch


def build_qa_prompt(question: str, matches: list[RetrievalMatch]) -> str:
    context_blocks = []
    for match in matches:
        context_blocks.append(
            "\n".join(
                [
                    f"Source: {match.filename}",
                    f"Chunk Index: {match.chunk_index}",
                    f"Vector ID: {match.vector_id}",
                    "Context:",
                    match.chunk_text,
                ]
            )
        )

    joined_context = "\n\n---\n\n".join(context_blocks)
    return (
        "You are an internal knowledge assistant.\n"
        "Answer only using the provided context.\n"
        "If the answer is not supported by the context, say you do not have enough information.\n"
        "Keep the answer concise and factual.\n\n"
        f"Question:\n{question}\n\n"
        f"Retrieved Context:\n{joined_context}\n"
    )
