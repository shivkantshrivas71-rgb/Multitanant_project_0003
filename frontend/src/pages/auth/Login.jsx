import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Loader from "../../components/common/Loader";
import { AuthSplitLayout } from "../../components/layout/MainLayout";
import { useAuth } from "../../hooks/useAuth";
import { acceptInvitationApi } from "../../services/authService";
import { setStoredToken } from "../../services/api";
import {
  extractErrorMessage,
  findDeepValue,
  getDashboardPathByRole,
} from "../../utils/helpers";
import { INVITE_TOKEN_KEY, INVITE_EMAIL_KEY } from "./AcceptInvite";

function MailIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="2" y="4" width="20" height="16" rx="2" />
      <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
    </svg>
  );
}

function LockIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="11" width="18" height="11" rx="2" />
      <path d="M7 11V7a5 5 0 0 1 10 0v4" />
    </svg>
  );
}

function EyeIcon({ visible }) {
  if (visible) {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
        <circle cx="12" cy="12" r="3" />
      </svg>
    );
  }
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
      <line x1="1" y1="1" x2="23" y2="23" />
    </svg>
  );
}

/**
 * Agar koi pending invitation hai to use accept karo aur naya role lao.
 * Return: naya role (string) ya null.
 */
async function acceptPendingInvite(userEmail, refreshUser, remember = false) {
  const token = localStorage.getItem(INVITE_TOKEN_KEY);
  if (!token) return null;

  const invitedEmail = localStorage.getItem(INVITE_EMAIL_KEY);
  if (
    invitedEmail &&
    userEmail &&
    invitedEmail.toLowerCase() !== String(userEmail).toLowerCase()
  ) {
    // Ye invite kisi aur email ke liye hai, is account par apply mat karo
    return null;
  }

  let acceptedRole = null;
  try {
    const inviteRes = await acceptInvitationApi(token);
    if (inviteRes?.access_token) {
      setStoredToken(inviteRes.access_token, remember);
    }
    acceptedRole = inviteRes?.user?.role || null;
  } catch (err) {
    console.warn("Invitation accept skipped:", err);
  } finally {
    localStorage.removeItem(INVITE_TOKEN_KEY);
    localStorage.removeItem(INVITE_EMAIL_KEY);
  }

  try {
    const freshUser = await refreshUser();
    return freshUser?.role || acceptedRole || null;
  } catch {
    return acceptedRole;
  }
}

export default function Login() {
  const { login, refreshUser, user, isAuthenticated, isInitializing } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const invitedEmail = localStorage.getItem(INVITE_EMAIL_KEY) || "";
  const hasPendingInvite = Boolean(localStorage.getItem(INVITE_TOKEN_KEY));

  const [email, setEmail] = useState(location.state?.email || invitedEmail || "");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState("");
  const [info] = useState(location.state?.message || "");
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Jab form submit ho raha ho tab auto-redirect mat karo
  const submittingRef = useRef(false);

  // Pehle se logged-in user ko uske dashboard par bhejo
  useEffect(() => {
    if (submittingRef.current) return;
    if (isInitializing || !isAuthenticated || !user?.role) return;

    let cancelled = false;
    (async () => {
      const newRole = await acceptPendingInvite(user.email, refreshUser);
      if (!cancelled) {
        navigate(getDashboardPathByRole(newRole || user.role), { replace: true });
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [isInitializing, isAuthenticated, user, navigate, refreshUser]);

  if (isInitializing) {
    return <Loader label="Checking session..." />;
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);
    submittingRef.current = true;

    try {
      const normalizedEmail = email.trim();
      const data = await login({
        email: normalizedEmail,
        password,
        remember: rememberMe,
      });

      let role = findDeepValue(data, "role") || data?.user?.role;

      // Pending invitation ho to accept karke naya role lo
      const inviteRole = await acceptPendingInvite(
        data?.user?.email || normalizedEmail,
        refreshUser,
        rememberMe
      );
      if (inviteRole) role = inviteRole;

      // The user's role decides the dashboard. The backend `redirect_to` is
      // only a fallback for unknown roles — a wrong redirect_to must never
      // send a Company Admin to the user area.
      const roleRoute = getDashboardPathByRole(role);

      const inAppRedirect =
        typeof data?.redirect_to === "string" &&
        data.redirect_to.startsWith("/") &&
        !data.redirect_to.startsWith("//")
          ? data.redirect_to
          : "";

      const targetRoute =
        roleRoute !== "/login" ? roleRoute : inAppRedirect || "/login";

      navigate(targetRoute, { replace: true });
    } catch (err) {
      submittingRef.current = false;
      setError(
        extractErrorMessage(
          err,
          "Login failed. Please check your credentials and try again."
        )
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthSplitLayout
      title="Welcome Back!"
      subtitle="Sign in to your admin account"
    >
      <form onSubmit={handleSubmit}>
        {hasPendingInvite && (
          <div className="alert alert-success" role="status">
            🎉 Sign in to accept your <strong>Company Admin</strong> invitation
          </div>
        )}
        {info && (
          <div className="alert alert-success" role="status">
            {info}
          </div>
        )}
        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <Input
          id="email"
          type="email"
          placeholder="Email Address"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          leftIcon={<MailIcon />}
          autoComplete="email"
          required
        />

        <Input
          id="password"
          type={showPassword ? "text" : "password"}
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          leftIcon={<LockIcon />}
          autoComplete="current-password"
          rightAction={
            <button
              type="button"
              className="input-right-btn"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              <EyeIcon visible={showPassword} />
            </button>
          }
          required
        />

        <div className="auth-row-options">
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
            />
            Remember Me
          </label>
          <Link to="/forgot-password">Forgot Password?</Link>
        </div>

        <Button type="submit" disabled={isSubmitting}>
          <span>{isSubmitting ? "Signing In..." : "→ Sign In"}</span>
        </Button>
      </form>

      <div className="auth-divider">or</div>

      <div className="auth-footer-switch">
        Don&apos;t have an account? <Link to="/register">Create Account</Link>
      </div>
    </AuthSplitLayout>
  );
}