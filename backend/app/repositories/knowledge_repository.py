"""MongoDB repository for Knowledge Base documents and RAG vector/keyword chunks."""

import math
import re
from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId


def _to_object_id(value) -> ObjectId | None:
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError, ValueError):
        return None


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9\u0900-\u097f]+", (text or "").lower()))


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def serialize_document(doc: dict) -> dict:
    created_at = doc.get("created_at")
    if isinstance(created_at, datetime) and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return {
        "id": str(doc["_id"]),
        "title": doc.get("title", "Untitled"),
        "file_name": doc.get("file_name", ""),
        "status": doc.get("status", "processing"),
        "source_type": doc.get("source_type", "document"),
        "allowed_roles": list(doc.get("allowed_roles") or []),
        "chunk_count": int(doc.get("chunk_count", 0) or 0),
        "error_message": doc.get("error_message"),
        "created_at": created_at or datetime.now(timezone.utc),
    }


async def list_documents(database, company_oid: ObjectId) -> list[dict]:
    cursor = database["knowledge_documents"].find({
        "company_id": {"$in": [company_oid, str(company_oid)]}
    }).sort("created_at", -1)
    docs = []
    async for doc in cursor:
        docs.append(serialize_document(doc))
    return docs


async def get_document(database, doc_id: str, company_oid: ObjectId) -> dict | None:
    doc_oid = _to_object_id(doc_id)
    if not doc_oid:
        return None
    return await database["knowledge_documents"].find_one({
        "_id": doc_oid,
        "company_id": {"$in": [company_oid, str(company_oid)]},
    })


async def delete_document_and_chunks(database, doc_oid: ObjectId, company_oid: ObjectId) -> bool:
    result = await database["knowledge_documents"].delete_one({
        "_id": doc_oid,
        "company_id": {"$in": [company_oid, str(company_oid)]},
    })
    await database["knowledge_chunks"].delete_many({
        "document_id": {"$in": [doc_oid, str(doc_oid)]},
    })
    return getattr(result, "deleted_count", 1) > 0


async def search_chunks(
    database,
    *,
    company_oid: ObjectId,
    role: str,
    query_text: str,
    query_embedding: list[float] | None,
    top_k: int = 5,
) -> list[dict]:
    """Retrieve top-k tenant-scoped, role-authorized chunks using hybrid similarity."""
    doc_filter: dict = {
        "company_id": {"$in": [company_oid, str(company_oid)]},
        "status": "ready",
    }

    normalized_role = (role or "user").strip().lower()
    if normalized_role not in {"company_admin", "super_admin"}:
        if normalized_role == "user":
            allowed_match = ["user", "employee"]
        else:
            allowed_match = [normalized_role, "user"]
        doc_filter["allowed_roles"] = {"$in": allowed_match}

    ready_docs_cursor = database["knowledge_documents"].find(doc_filter)
    ready_docs: dict[str, dict] = {}
    async for doc in ready_docs_cursor:
        ready_docs[str(doc["_id"])] = doc

    if not ready_docs:
        return []

    doc_id_candidates = []
    for doc_id_str in ready_docs:
        doc_id_candidates.append(doc_id_str)
        oid = _to_object_id(doc_id_str)
        if oid:
            doc_id_candidates.append(oid)

    chunk_cursor = database["knowledge_chunks"].find({
        "company_id": {"$in": [company_oid, str(company_oid)]},
        "document_id": {"$in": doc_id_candidates},
    })

    query_tokens = _tokenize(query_text)
    scored: list[tuple[float, dict]] = []

    async for chunk in chunk_cursor:
        doc_id_str = str(chunk.get("document_id", ""))
        parent_doc = ready_docs.get(doc_id_str)
        if not parent_doc:
            continue

        content = chunk.get("content", "")
        chunk_tokens = _tokenize(content) | _tokenize(parent_doc.get("title", ""))
        lexical = (
            len(query_tokens & chunk_tokens) / max(len(query_tokens), 1)
            if query_tokens
            else 0.0
        )
        vec_score = _cosine_similarity(query_embedding or [], chunk.get("embedding") or [])

        if query_embedding and chunk.get("embedding"):
            score = (0.72 * vec_score) + (0.28 * lexical)
        else:
            score = lexical

        # Boost structured business/financial docs slightly on generic business queries
        if parent_doc.get("source_type") in {"business_profile", "monthly_financial"}:
            score += 0.05

        scored.append((
            score,
            {
                "document_id": doc_id_str,
                "title": parent_doc.get("title") or chunk.get("title") or "Company Document",
                "source_type": parent_doc.get("source_type", "document"),
                "content": content,
                "score": score,
            },
        ))

    scored.sort(key=lambda pair: pair[0], reverse=True)

    # Filter out totally irrelevant chunks when lexical+vector score is zero,
    # unless the company only has structured profile/financial context.
    top_items = [item for score, item in scored[:top_k] if score > 0.04]
    if not top_items and scored:
        top_items = [
            item
            for _, item in scored[:top_k]
            if item.get("source_type") in {"business_profile", "monthly_financial"}
        ]
    return top_items
