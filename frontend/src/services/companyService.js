import api, { unwrapApiResponse } from "./api";

export async function getCompanyTenantAccessApi(companyId) {
  const response = await api.get(`/dashboard/companies/${companyId}`);
  return unwrapApiResponse(response);
}

export async function getCompaniesApi() {
  const response = await api.get("/companies");
  return unwrapApiResponse(response);
}

export async function createCompanyApi(companyData) {
  const response = await api.post("/companies", companyData);
  return response;
}

export async function inviteCompanyAdminApi({
  tenant_id,
  email,
  full_name,
  message = "",
}) {
  const payload = {
    tenant_id,
    email: email.trim(),
    message: message.trim(),
  };
  if (full_name && full_name.trim()) {
    payload.full_name = full_name.trim();
  }
  const response = await api.post("/super-admin/invitations", payload);
  return unwrapApiResponse(response);
}

// --- NAYE FUNCTIONS THREE-DOTS MENU KE LIYE ---

// 1. Plan 30 din badhana ya plan badalna
export async function updateCompanyPlanApi(companyId, planData) {
  const response = await api.patch(`/companies/${companyId}/plan`, planData);
  return unwrapApiResponse(response);
}

// 2. Company Suspend / Activate toggle
export async function toggleCompanyStatusApi(companyId) {
  const response = await api.patch(`/companies/${companyId}/toggle-status`);
  return unwrapApiResponse(response);
}