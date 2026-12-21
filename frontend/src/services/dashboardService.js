import api, { unwrapApiResponse } from "./api";

export async function getDashboardStatsApi() {
  const response = await api.get("/dashboard/stats");
  return unwrapApiResponse(response);
}

export async function getDashboardActivityApi(limit = 10) {
  const response = await api.get("/dashboard/activity", { params: { limit } });
  return unwrapApiResponse(response);
}

export async function getDashboardUsageApi(period = "30D") {
  const response = await api.get("/dashboard/usage", { params: { period } });
  return unwrapApiResponse(response);
}

export async function getDashboardCompaniesApi() {
  const response = await api.get("/companies");
  return unwrapApiResponse(response);
}

export async function getSuperAdminDashboardApi() {
  const response = await api.get("/dashboard/super-admin");
  return unwrapApiResponse(response);
}

export async function getCompanyAdminDashboardApi() {
  const response = await api.get("/dashboard/company-admin");
  return unwrapApiResponse(response);
}

export async function getUserDashboardApi() {
  const response = await api.get("/dashboard/user");
  return unwrapApiResponse(response);
}
