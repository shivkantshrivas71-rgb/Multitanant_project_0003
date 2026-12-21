import api, { unwrapApiResponse } from "./api";

export const knowledgeService = {
  list: () => api.get("/knowledge/documents").then((r) => r.data),

  upload: (formData) =>
    api
      .post("/knowledge/documents", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data),

  remove: (id) => api.delete(`/knowledge/documents/${id}`),

  ask: (question) =>
    api.post("/knowledge/ask", { question }).then((r) => r.data),
};

export async function getBusinessDataApi() {
  const response = await api.get("/company-admin/business-data");
  return unwrapApiResponse(response);
}

export async function saveBusinessProfileApi(profileData) {
  const response = await api.put("/company-admin/business-data/profile", profileData);
  return unwrapApiResponse(response);
}

export async function saveMonthlyRecordApi(recordData) {
  const response = await api.post("/company-admin/business-data/records", recordData);
  return unwrapApiResponse(response);
}

export async function deleteMonthlyRecordApi(recordId) {
  const response = await api.delete(`/company-admin/business-data/records/${recordId}`);
  return unwrapApiResponse(response);
}
