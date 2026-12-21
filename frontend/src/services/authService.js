import api, { unwrapApiResponse } from "./api";

export async function registerUserApi({ full_name, email, password, invite_token }) {
  const payload = { full_name, email, password };
  // Invite token sirf tab bhejo jab ho. Role BACKEND decide karega, frontend nahi.
  if (invite_token) {
    payload.invite_token = invite_token;
  }
  const response = await api.post("/auth/register", payload);
  return unwrapApiResponse(response);
}

export async function sendVerificationOtpApi(email) {
  const response = await api.post("/auth/email-verification/send-otp", {
    email,
  });
  return unwrapApiResponse(response);
}

export async function confirmEmailVerificationApi({ email, otp }) {
  const response = await api.post("/auth/email-verification/confirm", {
    email,
    otp,
  });
  return unwrapApiResponse(response);
}

export async function loginApi({ email, password }) {
  // Never pass client-supplied role or tenant_id on login.
  const response = await api.post("/auth/login", { email, password });
  return unwrapApiResponse(response);
}

// Invitation token verify karne ke liye (public)
export async function verifyInvitationApi(token) {
  const response = await api.get("/invitations/verify", {
    params: { token },
  });
  return unwrapApiResponse(response);
}

// Naya user email invitation link se password set karke Company Admin banega
export async function acceptInviteWithPasswordApi({ token, full_name, password }) {
  const payload = { token, password };
  if (full_name && full_name.trim()) {
    payload.full_name = full_name.trim();
  }
  const response = await api.post("/invitations/accept", payload);
  return unwrapApiResponse(response);
}

// Jo user pehle se registered hai, wo login ke baad invitation accept kare
export async function acceptInvitationApi(invite_token) {
  const response = await api.post("/auth/invitations/accept", { invite_token });
  return unwrapApiResponse(response);
}

export async function forgotPasswordApi(email) {
  const response = await api.post("/auth/forgot-password", { email });
  return unwrapApiResponse(response);
}

export async function resetPasswordApi({
  email,
  otp,
  new_password,
  confirm_password,
}) {
  const response = await api.post("/auth/reset-password", {
    email,
    otp,
    new_password,
    confirm_password,
  });
  return unwrapApiResponse(response);
}

export async function getMeApi() {
  const response = await api.get("/auth/me");
  return unwrapApiResponse(response);
}