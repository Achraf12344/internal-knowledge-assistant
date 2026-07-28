from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import get_settings


@dataclass
class TextChunk:
    chunk_index: int
    text: str
    start_char: int
    end_char: int


def split_text(text: str) -> list[TextChunk]:
    settings = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunk_texts = splitter.split_text(text)

    chunks: list[TextChunk] = []
    cursor = 0
    for index, chunk_text in enumerate(chunk_texts):
        start_char = text.find(chunk_text, max(0, cursor - settings.chunk_overlap))
        if start_char == -1:
            start_char = cursor
        end_char = start_char + len(chunk_text)
        chunks.append(
            TextChunk(
                chunk_index=index,
                text=chunk_text,
                start_char=start_char,
                end_char=end_char,
            )
        )
        cursor = end_char

    return chunks
