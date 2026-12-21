import api, { unwrapApiResponse } from "./api";

export async function getCurrentUserProfileApi() {
  const response = await api.get("/auth/me");
  return unwrapApiResponse(response);
}
