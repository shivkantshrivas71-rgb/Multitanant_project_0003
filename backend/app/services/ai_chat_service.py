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
from app.services.rag_service import retrieve_company_context
from app.utils.response import success_response

MAX_HISTORY_MESSAGES = 20

DEFAULT_SYSTEM_PROMPT = (
    "You are NEXA AI, a helpful, friendly and professional assistant. "
    "Always reply in the same language the user writes in "
    "(Hindi, Hinglish or English). Keep answers clear, accurate and well formatted."
)


def _utc_now():
    return datetime.now(timezone.utc)


def _iso(dt):
    if not dt:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _to_object_id(value):
    if value is None:
        return None
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        return None


def _serialize_message(doc):
    return {
        "id": str(doc["_id"]),
        "role": doc.get("role"),
        "content": doc.get("content", ""),
        "created_at": _iso(doc.get("created_at")),
    }


def _serialize_conversation(doc):
    return {
        "id": str(doc["_id"]),
        "title": doc.get("title") or "New chat",
        "last_message": doc.get("last_message", ""),
        "message_count": doc.get("message_count", 0),
        "created_at": _iso(doc.get("created_at")),
        "updated_at": _iso(doc.get("updated_at")),
    }


def _current_user_oid(current_user):
    user_oid = _to_object_id(current_user.get("id"))
    if not user_oid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid user session. Please log in again.")
    return user_oid


async def _get_owned_conversation(conversation_id, user_oid):
    conv_oid = _to_object_id(conversation_id)
    conversation = None
    if conv_oid:
        conversation = await database.chat_conversations.find_one(
            {"_id": conv_oid, "user_id": user_oid})
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Conversation not found.")
    return conversation


async def get_ai_status():
    return success_response("AI status fetched.",
                            {"configured": is_gemini_configured(), "model": get_gemini_model()})


async def send_chat_message(current_user, message, conversation_id=None):
    text = (message or "").strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Message cannot be empty.")

    user_oid = _current_user_oid(current_user)
    tenant_oid = _to_object_id(current_user.get("tenant_id"))
    conversation = None
    history = []

    if conversation_id:
        conversation = await _get_owned_conversation(conversation_id, user_oid)
        recent = await (
            database.chat_messages.find({"conversation_id": conversation["_id"]})
            .sort("_id", -1).limit(MAX_HISTORY_MESSAGES).to_list(length=MAX_HISTORY_MESSAGES)
        )
        history = list(reversed(recent))

    system_prompt = DEFAULT_SYSTEM_PROMPT
    if current_user.get("tenant_id"):
        try:
            rag_rows = await retrieve_company_context(database, current_user, text)
            if rag_rows:
                context_block = "\n\n".join(
                    f"[{idx + 1}] {row['title']}: {row['content']}"
                    for idx, row in enumerate(rag_rows)
                )
                system_prompt = (
                    f"{DEFAULT_SYSTEM_PROMPT}\n\n"
                    "Relevant company knowledge base & financial context (use this when answering company-related questions):\n"
                    f"{context_block}"
                )
        except Exception:
            pass

    try:
        ai_reply = await generate_gemini_reply(text, history, system_prompt)
    except AIProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    now = _utc_now()

    if conversation is None:
        title = text if len(text) <= 50 else text[:47].rstrip() + "..."
        conversation = {
            "user_id": user_oid, "tenant_id": tenant_oid, "title": title,
            "last_message": "", "message_count": 0, "total_tokens": 0,
            "created_at": now, "updated_at": now,
        }
        result = await database.chat_conversations.insert_one(conversation)
        conversation["_id"] = result.inserted_id

    user_msg = {
        "conversation_id": conversation["_id"], "user_id": user_oid, "tenant_id": tenant_oid,
        "role": "user", "content": text, "created_at": now,
    }
    bot_msg = {
        "conversation_id": conversation["_id"], "user_id": user_oid, "tenant_id": tenant_oid,
        "role": "assistant", "content": ai_reply["text"], "model": ai_reply["model"],
        "total_tokens": ai_reply["total_tokens"],
        "created_at": now + timedelta(milliseconds=1),
    }
    await database.chat_messages.insert_many([user_msg, bot_msg])
    await database.chat_conversations.update_one(
        {"_id": conversation["_id"]},
        {"$set": {"updated_at": now, "last_message": ai_reply["text"][:120]},
         "$inc": {"message_count": 2, "total_tokens": ai_reply["total_tokens"]}},
    )

    return success_response("Reply generated successfully.", {
        "conversation_id": str(conversation["_id"]),
        "conversation_title": conversation.get("title"),
        "user_message": _serialize_message(user_msg),
        "reply": _serialize_message(bot_msg),
    })


async def list_conversations(current_user):
    user_oid = _current_user_oid(current_user)
    docs = await (database.chat_conversations.find({"user_id": user_oid})
                  .sort("updated_at", -1).limit(100).to_list(length=100))
    return success_response("Conversations fetched successfully.",
                            {"conversations": [_serialize_conversation(d) for d in docs]})


async def get_conversation_messages(current_user, conversation_id):
    user_oid = _current_user_oid(current_user)
    conversation = await _get_owned_conversation(conversation_id, user_oid)
    docs = await (database.chat_messages.find({"conversation_id": conversation["_id"]})
                  .sort("_id", 1).limit(500).to_list(length=500))
    return success_response("Messages fetched successfully.", {
        "conversation": _serialize_conversation(conversation),
        "messages": [_serialize_message(d) for d in docs],
    })


async def delete_conversation(current_user, conversation_id):
    user_oid = _current_user_oid(current_user)
    conversation = await _get_owned_conversation(conversation_id, user_oid)
    await database.chat_messages.delete_many({"conversation_id": conversation["_id"]})
    await database.chat_conversations.delete_one({"_id": conversation["_id"]})
    return success_response("Conversation deleted successfully.")