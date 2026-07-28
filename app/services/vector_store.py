from chromadb import PersistentClient
from chromadb.api.models.Collection import Collection

from app.core.config import get_settings


def get_collection_name() -> str:
    settings = get_settings()
    normalized_model = settings.embedding_model.lower().replace("-", "_").replace(".", "_")
    return f"{settings.chroma_collection_name}__{normalized_model}"


def get_collection() -> Collection:
    settings = get_settings()
    client = PersistentClient(path=str(settings.chroma_dir))
    return client.get_or_create_collection(name=get_collection_name())
