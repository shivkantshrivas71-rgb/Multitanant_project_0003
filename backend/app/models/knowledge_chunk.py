"""MongoDB document builder for `knowledge_chunks` collection."""

from datetime import datetime, timezone
from bson import ObjectId


def build_knowledge_chunk(
    *,
    document_id: ObjectId,
    company_id: ObjectId,
    title: str,
    allowed_roles: list[str],
    chunk_index: int,
    content: str,
    embedding: list[float] | None = None,
    source_type: str = "document",
) -> dict:
    """Create a MongoDB chunk payload for `knowledge_chunks`."""
    return {
        "document_id": document_id,
        "company_id": company_id,
        "title": title,
        "allowed_roles": list(allowed_roles),
        "source_type": source_type,
        "chunk_index": chunk_index,
        "content": content,
        "embedding": embedding or [],
        "created_at": datetime.now(timezone.utc),
    }
