export const ROLES = {
  SUPER_ADMIN: "super_admin",
  COMPANY_ADMIN: "company_admin",
  USER: "user",
};

export const ROLE_ROUTES = {
  [ROLES.SUPER_ADMIN]: "/super-admin/dashboard",
  [ROLES.COMPANY_ADMIN]: "/company-admin/dashboard",
  [ROLES.USER]: "/chatbot",
};

export const TOKEN_STORAGE_KEY = "ai_chatbot_access_token";
export const AUTH_EXPIRED_EVENT = "auth:session-expired";

