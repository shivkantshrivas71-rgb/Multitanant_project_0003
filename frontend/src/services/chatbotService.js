import api, { unwrapApiResponse } from "./api";

export async function getChatbotAccessApi() {
  const response = await api.get("/dashboard/chatbot");
  return unwrapApiResponse(response);
}
