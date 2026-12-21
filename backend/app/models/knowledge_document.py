"""MongoDB document builder for `knowledge_documents` collection."""

from datetime import datetime, timezone
from bson import ObjectId


def build_knowledge_document(
    *,
    company_id: ObjectId,
    title: str,
    file_name: str,
    allowed_roles: list[str],
    uploaded_by: str,
    source_type: str = "document",
    status: str = "processing",
) -> dict:
    """Create a MongoDB document payload for `knowledge_documents`."""
    now = datetime.now(timezone.utc)
    return {
        "company_id": company_id,
        "title": title,
        "file_name": file_name,
        "allowed_roles": list(allowed_roles),
        "source_type": source_type,
        "status": status,
        "uploaded_by": uploaded_by,
        "chunk_count": 0,
        "error_message": None,
        "created_at": now,
        "updated_at": now,
    }
