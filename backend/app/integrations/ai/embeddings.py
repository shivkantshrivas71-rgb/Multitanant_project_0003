"""Embeddings integration using Gemini REST API via httpx with safe fallback."""

import logging
import httpx

from app.config import settings
from app.integrations.ai.gemini_provider import get_gemini_api_key, is_gemini_configured

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


async def _embed_single_gemini(
    client: httpx.AsyncClient,
    text: str,
    api_key: str,
    model_name: str,
) -> list[float] | None:
    url = f"{GEMINI_API_BASE}/models/{model_name}:embedContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    payload = {"content": {"parts": [{"text": text}]}}
    try:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            values = (resp.json().get("embedding") or {}).get("values")
            if isinstance(values, list) and values:
                return [float(x) for x in values]
    except httpx.HTTPError as exc:
        logger.debug("Gemini embedding HTTP error (%s): %s", model_name, exc)
    return None


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate vector embeddings using Gemini API; returns [] per item if unavailable."""
    cleaned = [t.strip() for t in texts if t and t.strip()]
    if not cleaned or not is_gemini_configured():
        return [[] for _ in texts]

    api_key = get_gemini_api_key()
    preferred_model = getattr(settings, "EMBEDDING_MODEL", "gemini-embedding-001") or "gemini-embedding-001"
    candidate_models = []
    for m in (preferred_model, "gemini-embedding-001", "text-embedding-004"):
        if m not in candidate_models:
            candidate_models.append(m)

    vectors: list[list[float]] = []
    async with httpx.AsyncClient(timeout=20.0) as client:
        active_model = candidate_models[0]
        for idx, text in enumerate(texts):
            if not text or not text.strip():
                vectors.append([])
                continue
            vec = None
            if idx == 0:
                for model_name in candidate_models:
                    vec = await _embed_single_gemini(client, text[:4000], api_key, model_name)
                    if vec:
                        active_model = model_name
                        break
            else:
                vec = await _embed_single_gemini(client, text[:4000], api_key, active_model)
            vectors.append(vec or [])

    return vectors
