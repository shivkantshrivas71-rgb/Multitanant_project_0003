from fastapi import APIRouter, Depends

from app.dependencies import get_current_user
from app.schemas.ai_chat import ChatMessageRequest
from app.services.ai_chat_service import (
    delete_conversation,
    get_ai_status,
    get_conversation_messages,
    list_conversations,
    send_chat_message,
)

router = APIRouter(prefix="/ai", tags=["AI Chat"])


@router.get("/status")
async def ai_status_api(_current_user=Depends(get_current_user)):
    """Check karo ki Gemini key set hai ya nahi (key kabhi return nahi hoti)."""
    return await get_ai_status()


@router.post("/chat")
async def send_chat_message_api(
    data: ChatMessageRequest,
    current_user=Depends(get_current_user),
):
    """Message bhejo. conversation_id na ho to nayi conversation banegi."""
    return await send_chat_message(current_user, data.message, data.conversation_id)


@router.get("/conversations")
async def list_conversations_api(current_user=Depends(get_current_user)):
    return await list_conversations(current_user)


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages_api(
    conversation_id: str,
    current_user=Depends(get_current_user),
):
    return await get_conversation_messages(current_user, conversation_id)


@router.delete("/conversations/{conversation_id}")
async def delete_conversation_api(
    conversation_id: str,
    current_user=Depends(get_current_user),
):
    return await delete_conversation(current_user, conversation_id)