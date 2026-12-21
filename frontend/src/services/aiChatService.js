import api, { unwrapApiResponse } from "./api";

export async function sendChatMessageApi({ message, conversation_id }) {
  const payload = { message };
  if (conversation_id) payload.conversation_id = conversation_id;
  const response = await api.post("/ai/chat", payload);
  return unwrapApiResponse(response);
}

export async function getConversationsApi() {
  const response = await api.get("/ai/conversations");
  return unwrapApiResponse(response);
}

export async function getConversationMessagesApi(conversationId) {
  const response = await api.get(`/ai/conversations/${conversationId}/messages`);
  return unwrapApiResponse(response);
}

export async function deleteConversationApi(conversationId) {
  const response = await api.delete(`/ai/conversations/${conversationId}`);
  return unwrapApiResponse(response);
}

export async function getAiStatusApi() {
  const response = await api.get("/ai/status");
  return unwrapApiResponse(response);
}