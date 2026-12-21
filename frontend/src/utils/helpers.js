import { ROLE_ROUTES } from "./constants";
import { ROUTES } from "../routes/routeConfig";

export function normalizeRole(role) {
  if (!role || typeof role !== "string") return "";
  const cleaned = role.trim().toLowerCase().replace(/[\s-]+/g, "_");
  if (cleaned === "superadmin") return "super_admin";
  if (cleaned === "companyadmin") return "company_admin";
  return cleaned;
}

// Deep-search nested API response objects for a string field
// (e.g. "role", "email") regardless of the wrapping shape.
export function findDeepValue(payload, key) {
  if (!payload || typeof payload !== "object") return undefined;
  if (typeof payload[key] === "string" && payload[key]) return payload[key];
  for (const value of Object.values(payload)) {
    const found = findDeepValue(value, key);
    if (found) return found;
  }
  return undefined;
}

function findRoleRoute(role) {
  const normalized = normalizeRole(role);
  if (!normalized) return undefined;

  // 1) Direct key hit (role already normalized).
  if (ROLE_ROUTES && ROLE_ROUTES[normalized]) return ROLE_ROUTES[normalized];

  // 2) Any ROLE_ROUTES key that normalizes to the same role
  //    (handles keys like "COMPANY_ADMIN" or "company-admin").
  if (ROLE_ROUTES) {
    const matchKey = Object.keys(ROLE_ROUTES).find(
      (key) => normalizeRole(key) === normalized
    );
    if (matchKey) return ROLE_ROUTES[matchKey];
  }

  // 3) Fallback: canonical dashboard per role.
  if (normalized === "super_admin") return ROUTES.SUPER_ADMIN_DASHBOARD;
  if (normalized === "company_admin") return ROUTES.COMPANY_ADMIN_DASHBOARD;
  if (normalized === "user") return ROUTES.CHATBOT;

  return undefined;
}

export function getDashboardPathByRole(role) {
  return findRoleRoute(role) || "/login";
}

export function hasAllowedRole(user, allowedRoles = []) {
  const normalized = normalizeRole(user?.role);
  if (!normalized) {
    return false;
  }
  if (allowedRoles.length === 0) {
    return true;
  }
  // Compare normalized on BOTH sides so "company_admin", "COMPANY_ADMIN"
  // and "company-admin" all match the same permission.
  return allowedRoles.some((role) => normalizeRole(role) === normalized);
}

export function formatRoleLabel(role) {
  if (!role) return "Unknown";
  return normalizeRole(role)
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function extractErrorMessage(error, fallback = "Something went wrong.") {
  const data = error?.response?.data;
  if (typeof data?.message === "string" && data.message) {
    return data.message;
  }
  if (typeof data?.detail === "string" && data.detail) {
    return data.detail;
  }
  if (Array.isArray(data?.detail) && data.detail.length > 0) {
    return data.detail[0].msg || fallback;
  }
  return fallback;
}
