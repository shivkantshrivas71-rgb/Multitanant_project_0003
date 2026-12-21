import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { AuthSplitLayout } from "../../components/layout/MainLayout";
import { registerUserApi } from "../../services/authService";
import { extractErrorMessage } from "../../utils/helpers";
import { validateEmail, validatePassword } from "../../utils/validators";
import { INVITE_TOKEN_KEY, INVITE_EMAIL_KEY } from "./AcceptInvite";

function UserIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
      <circle cx="12" cy="7" r="4" />
    </svg>
  );
}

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

export default function Register() {
  const navigate = useNavigate();
  const location = useLocation();

  // Invitation se aaye ho to token + email localStorage me milega
  const inviteToken = localStorage.getItem(INVITE_TOKEN_KEY) || "";
  const invitedEmail = localStorage.getItem(INVITE_EMAIL_KEY) || "";
  const isInvited = Boolean(inviteToken);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState(location.state?.email || invitedEmail || "");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (fullName.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }

    const emailError = validateEmail(email);
    if (emailError) {
      setError(emailError);
      return;
    }

    const pwError = validatePassword(password);
    if (pwError) {
      setError(pwError);
      return;
    }

    const normalizedEmail = email.trim();

    // Token sirf usi email ke saath bhejo jis par invite aaya tha
    const emailMatchesInvite =
      !invitedEmail || invitedEmail.toLowerCase() === normalizedEmail.toLowerCase();

    if (isInvited && !emailMatchesInvite) {
      setError(
        `This invitation was sent to ${invitedEmail}. Please register with that email.`
      );
      return;
    }

    setIsSubmitting(true);
    try {
      const data = await registerUserApi({
        full_name: fullName.trim(),
        email: normalizedEmail,
        password,
        invite_token: isInvited ? inviteToken : undefined,
      });
      // Note: invite token yahan delete nahi kar rahe.
      // Login ke time agar role abhi bhi galat hua to Login usse dobara try karega.
      navigate("/login", {
        replace: true,
        state: {
          email: normalizedEmail,
          message: data.message,
        },
      });
    } catch (err) {
      setError(extractErrorMessage(err, "Registration failed."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthSplitLayout
      title={isInvited ? "Create Company Admin Account" : "Create Account"}
      subtitle={
        isInvited
          ? "Complete your registration to access your company dashboard"
          : "Register with your name, email, and password"
      }
    >
      <form onSubmit={handleSubmit}>
        {isInvited && (
          <div className="alert alert-success" role="status">
            🎉 You are registering as a <strong>Company Admin</strong>
            {invitedEmail && (
              <>
                {" "}for <strong>{invitedEmail}</strong>
              </>
            )}
          </div>
        )}

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <Input
          id="full_name"
          type="text"
          placeholder="Full Name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          leftIcon={<UserIcon />}
          required
        />

        <Input
          id="email"
          type="email"
          placeholder="Email Address"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          leftIcon={<MailIcon />}
          readOnly={isInvited && Boolean(invitedEmail)}
          required
        />

        <Input
          id="password"
          type={showPassword ? "text" : "password"}
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          leftIcon={<LockIcon />}
          rightAction={
            <button
              type="button"
              className="input-right-btn"
              onClick={() => setShowPassword((prev) => !prev)}
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          }
          required
        />

        <Button type="submit" disabled={isSubmitting}>
          <span>{isSubmitting ? "Creating Account..." : "→ Create Account"}</span>
        </Button>
      </form>

      <div className="auth-divider">or</div>

      <div className="auth-footer-switch">
        Already have an account? <Link to="/login" state={{ email }}>Sign In</Link>
        <div style={{ marginTop: "8px" }}>
          Verify email? <Link to="/verify-email">Send Verification OTP</Link>
        </div>
      </div>
    </AuthSplitLayout>
  );
}