import os

import httpx

from app.config import settings

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


class AIProviderError(Exception):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _read(name, default=""):
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    value = getattr(settings, name, None) or os.getenv(name) or default
    return str(value).strip().strip('"').strip("'")


def get_gemini_api_key():
    return _read("GEMINI_API_KEY")


def get_gemini_model():
    return _read("GEMINI_MODEL", "gemini-3.5-flash-lite")


def is_gemini_configured():
    key = get_gemini_api_key()
    return bool(key) and not key.lower().startswith("your")


async def generate_gemini_reply(user_message, history=None, system_prompt=None):
    if not is_gemini_configured():
        raise AIProviderError("GEMINI_API_KEY is not avlable from .env file please chack the .env file.", 503)

    contents = []
    for item in history or []:
        text = (item.get("content") or "").strip()
        if text:
            role = "model" if item.get("role") == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": text}]})
    contents.append({"role": "user", "parts": [{"text": user_message}]})

    payload = {"contents": contents, "generationConfig": {"temperature": 0.7, "maxOutputTokens": 8192}}
    if system_prompt:
        payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    model = get_gemini_model()
    url = f"{GEMINI_API_BASE}/models/{model}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": get_gemini_api_key()}

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload, headers=headers)
    except httpx.HTTPError:
        raise AIProviderError("Plase chack the internet or that is not connect api key.", 503)

    if response.status_code != 200:
        print(f"[Gemini ERROR] HTTP {response.status_code}: {response.text[:300]}")
        if response.status_code == 429:
            raise AIProviderError("Your AI LIMIT is cross please please try again after 1 minit", 429)
        raise AIProviderError(f"Gemini error {response.status_code}. Please chack the AI Model.", 503)

    data = response.json()
    candidates = data.get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts", []) if candidates else []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        raise AIProviderError("AI ne khaali jawab diya.This AI answer in ronge please try again.", 502)

    usage = data.get("usageMetadata") or {}
    return {"text": text, "model": model, "total_tokens": usage.get("totalTokenCount", 0)}