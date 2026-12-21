"""AI chat: conversations + messages MongoDB me save, reply Gemini se.

Collections: chat_conversations, chat_messages
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status

from app.database import database
from app.integrations.ai.gemini_provider import (
    AIProviderError,
    generate_gemini_reply,
    get_gemini_model,
    is_gemini_configured,
)
from app.utils.response import success_response

MAX_HISTORY_MESSAGES = 20  # Gemini ko pichle kitne messages context me bhejne hain

DEFAULT_SYSTEM_PROMPT = (
    "You are NEXA AI, a helpful, friendly and professional assistant. "
    "Always reply in the same language the user writes in "
    "(Hindi, bhoali, bundelkhandi, marbadhi, Hinglish or English). Keep answers clear, accurate and well formatted. "
    "Use bullet points and short paragraphs where helpful."
    "shivkant great full for your help"
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    if not dt:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _to_object_id(value) -> ObjectId | None:
    if value is None:
        return None
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        return None


def _serialize_message(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "role": doc.get("role"),
        "content": doc.get("content", ""),
        "created_at": _iso(doc.get("created_at")),
    }


def _serialize_conversation(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "title": doc.get("title") or "New chat",
        "last_message": doc.get("last_message", ""),
        "message_count": doc.get("message_count", 0),
        "created_at": _iso(doc.get("created_at")),
        "updated_at": _iso(doc.get("updated_at")),
    }


def _current_user_oid(current_user: dict) -> ObjectId:
    user_oid = _to_object_id(current_user.get("id"))
    if not user_oid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user session. Please log in again.",
        )
    return user_oid


async def _get_owned_conversation(conversation_id: str, user_oid: ObjectId) -> dict:
    """Sirf apni conversation milegi. Kisi aur user ki nahi."""
    conv_oid = _to_object_id(conversation_id)
    conversation = None
    if conv_oid:
        conversation = await database.chat_conversations.find_one(
            {"_id": conv_oid, "user_id": user_oid}
        )
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return conversation


async def _get_system_prompt(tenant_id) -> str:
    """Company ki chatbot settings ho to unke instructions bhi jod do."""
    prompt = DEFAULT_SYSTEM_PROMPT
    if not tenant_id:
        return prompt

    try:
        tenant_values = [str(tenant_id)]
        tenant_oid = _to_object_id(tenant_id)
        if tenant_oid:
            tenant_values.append(tenant_oid)

        settings_doc = await database.chatbot_settings.find_one({
            "$or": [
                {"tenant_id": {"$in": tenant_values}},
                {"company_id": {"$in": tenant_values}},
            ]
        })
    except Exception:
        return prompt

    if not settings_doc:
        return prompt

    bot_name = settings_doc.get("bot_name") or settings_doc.get("name")
    custom = (
        settings_doc.get("system_prompt")
        or settings_doc.get("instructions")
        or settings_doc.get("prompt")
    )
    if bot_name:
        prompt += f"\nYour name is {bot_name}."
    if custom:
        prompt += f"\n\nCompany instructions:\n{custom}"
    return prompt


async def get_ai_status() -> dict:
    return success_response(
        "AI status fetched.",
        {"configured": is_gemini_configured(), "model": get_gemini_model()},
    )


async def send_chat_message(
    current_user: dict,
    message: str,
    conversation_id: str | None = None,
) -> dict:
    text = (message or "").strip()
    if not text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty.",
        )

    user_oid = _current_user_oid(current_user)
    tenant_id = current_user.get("tenant_id")

    conversation = None
    history: list[dict] = []

    if conversation_id:
        conversation = await _get_owned_conversation(conversation_id, user_oid)
        recent = await (
            database.chat_messages.find({"conversation_id": conversation["_id"]})
            .sort("_id", -1)
            .limit(MAX_HISTORY_MESSAGES)
            .to_list(length=MAX_HISTORY_MESSAGES)
        )
        history = list(reversed(recent))

    system_prompt = await _get_system_prompt(tenant_id)

    # Pehle AI se reply lo. Fail hua to database me kuch save nahi hoga.
    try:
        ai_reply = await generate_gemini_reply(
            user_message=text,
            history=history,
            system_prompt=system_prompt,
        )
    except AIProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    now = _utc_now()
    tenant_oid = _to_object_id(tenant_id) if tenant_id else None

    if conversation is None:
        title = text if len(text) <= 50 else text[:47].rstrip() + "..."
        conversation = {
            "user_id": user_oid,
            "tenant_id": tenant_oid,
            "title": title,
            "last_message": "",
            "message_count": 0,
            "total_tokens": 0,
            "created_at": now,
            "updated_at": now,
        }
        result = await database.chat_conversations.insert_one(conversation)
        conversation["_id"] = result.inserted_id

    user_msg = {
        "conversation_id": conversation["_id"],
        "user_id": user_oid,
        "tenant_id": tenant_oid,
        "role": "user",
        "content": text,
        "created_at": now,
    }
    bot_msg = {
        "conversation_id": conversation["_id"],
        "user_id": user_oid,
        "tenant_id": tenant_oid,
        "role": "assistant",
        "content": ai_reply["text"],
        "model": ai_reply["model"],
        "prompt_tokens": ai_reply["prompt_tokens"],
        "output_tokens": ai_reply["output_tokens"],
        "total_tokens": ai_reply["total_tokens"],
        "finish_reason": ai_reply["finish_reason"],
        "created_at": now + timedelta(milliseconds=1),
    }
    await database.chat_messages.insert_many([user_msg, bot_msg])

    await database.chat_conversations.update_one(
        {"_id": conversation["_id"]},
        {
            "$set": {"updated_at": now, "last_message": ai_reply["text"][:120]},
            "$inc": {"message_count": 2, "total_tokens": ai_reply["total_tokens"]},
        },
    )

    return success_response(
        "Reply generated successfully.",
        {
            "conversation_id": str(conversation["_id"]),
            "conversation_title": conversation.get("title"),
            "user_message": _serialize_message(user_msg),
            "reply": _serialize_message(bot_msg),
        },
    )


async def list_conversations(current_user: dict) -> dict:
    user_oid = _current_user_oid(current_user)
    docs = await (
        database.chat_conversations.find({"user_id": user_oid})
        .sort("updated_at", -1)
        .limit(100)
        .to_list(length=100)
    )
    return success_response(
        "Conversations fetched successfully.",
        {"conversations": [_serialize_conversation(d) for d in docs]},
    )


async def get_conversation_messages(current_user: dict, conversation_id: str) -> dict:
    user_oid = _current_user_oid(current_user)
    conversation = await _get_owned_conversation(conversation_id, user_oid)
    docs = await (
        database.chat_messages.find({"conversation_id": conversation["_id"]})
        .sort("_id", 1)
        .limit(500)
        .to_list(length=500)
    )
    return success_response(
        "Messages fetched successfully.",
        {
            "conversation": _serialize_conversation(conversation),
            "messages": [_serialize_message(d) for d in docs],
        },
    )


async def delete_conversation(current_user: dict, conversation_id: str) -> dict:
    user_oid = _current_user_oid(current_user)
    conversation = await _get_owned_conversation(conversation_id, user_oid)
    await database.chat_messages.delete_many({"conversation_id": conversation["_id"]})
    await database.chat_conversations.delete_one({"_id": conversation["_id"]})
    return success_response("Conversation deleted successfully.")