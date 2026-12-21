"""MongoDB + Gemini RAG service for CompanyBrain & Company Chatbot."""

from fastapi import HTTPException

from app.config import settings
from app.core.permissions import ensure_company_active
from app.integrations.ai.embeddings import embed_texts
from app.integrations.ai.gemini_provider import AIProviderError, generate_gemini_reply
from app.repositories import knowledge_repository as repo

RAG_SYSTEM_PROMPT = (
    "You are NEXA AI CompanyBrain, a helpful and accurate business assistant. "
    "Answer ONLY using the company context provided below. "
    "Reply in the same language as the user's question (Hindi, Hinglish, or English). "
    "If the answer is not present in the context, clearly reply: "
    "'Is sawal ka jawab company documents me nahi mila.' "
    "Do not invent figures, sales numbers, or policies outside the context."
)


async def retrieve_company_context(db, current_user: dict, question: str) -> list[dict]:
    """Resolve user's company in MongoDB and retrieve authorized RAG chunks."""
    tenant_ref = current_user.get("tenant_id")
    if not tenant_ref:
        return []

    company = await ensure_company_active(tenant_ref, db)
    company_oid = company["_id"]
    role = current_user.get("role", "user")

    vectors = await embed_texts([question])
    query_vec = vectors[0] if vectors else []
    top_k = int(getattr(settings, "RAG_TOP_K", 5) or 5)

    return await repo.search_chunks(
        db,
        company_oid=company_oid,
        role=role,
        query_text=question,
        query_embedding=query_vec,
        top_k=top_k,
    )


async def answer_question(db, current_user: dict, question: str) -> dict:
    """Answer a question strictly from the authenticated user's company RAG knowledge."""
    tenant_ref = current_user.get("tenant_id")
    if not tenant_ref:
        raise HTTPException(status_code=403, detail="Ye user kisi company se linked nahi hai.")

    rows = await retrieve_company_context(db, current_user, question)
    if not rows:
        return {
            "answer": "Is sawal ka jawab company documents me nahi mila.",
            "sources": [],
        }

    context = "\n\n".join(
        f"[{idx + 1}] Source: {row['title']}\n{row['content']}"
        for idx, row in enumerate(rows)
    )
    prompt = f"Company Context:\n{context}\n\nUser Question: {question}"

    try:
        reply = await generate_gemini_reply(
            prompt,
            history=None,
            system_prompt=RAG_SYSTEM_PROMPT,
        )
    except AIProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    seen_docs = set()
    sources = []
    for row in rows:
        doc_id = row["document_id"]
        if doc_id not in seen_docs:
            seen_docs.add(doc_id)
            sources.append({"document_id": doc_id, "title": row["title"]})

    return {
        "answer": reply["text"],
        "sources": sources,
    }
