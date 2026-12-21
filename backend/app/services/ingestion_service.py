"""Document text extraction, chunking, embedding, and MongoDB RAG ingestion."""

from datetime import datetime, timezone
from io import BytesIO
import logging
import re
import xml.etree.ElementTree as ET
import zipfile

from bson import ObjectId

from app.config import settings
from app.database import database
from app.integrations.ai.embeddings import embed_texts
from app.models.knowledge_chunk import build_knowledge_chunk
from app.models.knowledge_document import build_knowledge_document

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "md", "csv", "json"}


def _extract_docx_text(data: bytes) -> str:
    """Extract paragraph text from a .docx archive using stdlib zipfile + XML."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        xml_bytes = archive.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs = []
    for p_elem in root.iter():
        if p_elem.tag.endswith("}p") or p_elem.tag == "p":
            texts = [t.text for t in p_elem.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text]
            if texts:
                paragraphs.append("".join(texts))
    return "\n".join(paragraphs)


def _extract_pdf_text(data: bytes) -> str:
    """Extract PDF text using pypdf when installed, else basic literal-text fallback."""
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except ImportError:
        # Basic fallback for uncompressed text objects inside simple PDFs
        raw = data.decode("latin-1", errors="ignore")
        matches = re.findall(r"\(([^()]{2,200})\)\s*Tj", raw)
        if matches:
            return " ".join(matches)
        raise ValueError(
            "PDF parsing library (pypdf) install nahi hai. Kripya .txt, .csv, .md, .docx upload karein ya pypdf install karein."
        )


def extract_text(file_name: str, data: bytes) -> str:
    if "." not in file_name:
        raise ValueError("File extension missing")
    ext = file_name.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        return _extract_pdf_text(data)
    if ext == "docx":
        return _extract_docx_text(data)
    if ext in {"txt", "md", "csv", "json"}:
        return data.decode("utf-8", errors="ignore")
    raise ValueError("Unsupported file type")


def chunk_text(text: str, size: int = 800, overlap: int = 150) -> list[str]:
    if overlap >= size:
        overlap = max(0, size // 4)
    normalized = " ".join((text or "").split())
    if not normalized:
        return []
    chunks, start = [], 0
    while start < len(normalized):
        piece = normalized[start : start + size].strip()
        if piece:
            chunks.append(piece)
        if start + size >= len(normalized):
            break
        start += size - overlap
    return chunks


async def ingest_raw_text(
    db,
    *,
    doc_oid: ObjectId,
    company_oid: ObjectId,
    title: str,
    allowed_roles: list[str],
    raw_text: str,
    source_type: str = "document",
) -> int:
    """Chunk text, compute embeddings, store chunks in MongoDB, and mark doc ready."""
    chunk_size = int(getattr(settings, "RAG_CHUNK_SIZE", 800) or 800)
    chunk_overlap = int(getattr(settings, "RAG_CHUNK_OVERLAP", 150) or 150)
    chunks = chunk_text(raw_text, chunk_size, chunk_overlap)
    if not chunks:
        raise ValueError("Document me readable text nahi mila.")

    vectors = await embed_texts(chunks)

    await db["knowledge_chunks"].delete_many({"document_id": {"$in": [doc_oid, str(doc_oid)]}})
    chunk_docs = [
        build_knowledge_chunk(
            document_id=doc_oid,
            company_id=company_oid,
            title=title,
            allowed_roles=allowed_roles,
            chunk_index=idx,
            content=content,
            embedding=vector,
            source_type=source_type,
        )
        for idx, (content, vector) in enumerate(zip(chunks, vectors))
    ]
    if chunk_docs:
        await db["knowledge_chunks"].insert_many(chunk_docs)

    await db["knowledge_documents"].update_one(
        {"_id": doc_oid},
        {
            "$set": {
                "status": "ready",
                "chunk_count": len(chunk_docs),
                "error_message": None,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    return len(chunk_docs)


async def process_document_job(doc_id: str, data: bytes) -> None:
    """Background task to parse uploaded file bytes and populate MongoDB chunks."""
    try:
        doc_oid = ObjectId(doc_id)
    except Exception:
        return

    document = await database["knowledge_documents"].find_one({"_id": doc_oid})
    if not document:
        return

    try:
        text = extract_text(document.get("file_name", ""), data)
        await ingest_raw_text(
            database,
            doc_oid=doc_oid,
            company_oid=document["company_id"],
            title=document.get("title", "Document"),
            allowed_roles=document.get("allowed_roles") or ["company_admin", "user"],
            raw_text=text,
            source_type=document.get("source_type", "document"),
        )
    except Exception as exc:
        logger.exception("Knowledge ingestion failed for doc %s", doc_id)
        await database["knowledge_documents"].update_one(
            {"_id": doc_oid},
            {
                "$set": {
                    "status": "failed",
                    "error_message": str(exc),
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )


async def upsert_system_knowledge_document(
    db,
    *,
    company_oid: ObjectId,
    title: str,
    file_name: str,
    source_type: str,
    text_content: str,
    allowed_roles: list[str],
    uploaded_by: str,
) -> str:
    """Create or replace a structured RAG document (e.g., company profile or P/L summary)."""
    existing = await db["knowledge_documents"].find_one({
        "company_id": company_oid,
        "source_type": source_type,
    })

    if existing:
        doc_oid = existing["_id"]
        await db["knowledge_documents"].update_one(
            {"_id": doc_oid},
            {
                "$set": {
                    "title": title,
                    "file_name": file_name,
                    "allowed_roles": list(allowed_roles),
                    "status": "processing",
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
    else:
        doc_payload = build_knowledge_document(
            company_id=company_oid,
            title=title,
            file_name=file_name,
            allowed_roles=allowed_roles,
            uploaded_by=uploaded_by,
            source_type=source_type,
            status="processing",
        )
        res = await db["knowledge_documents"].insert_one(doc_payload)
        doc_oid = res.inserted_id

    await ingest_raw_text(
        db,
        doc_oid=doc_oid,
        company_oid=company_oid,
        title=title,
        allowed_roles=allowed_roles,
        raw_text=text_content,
        source_type=source_type,
    )
    return str(doc_oid)
