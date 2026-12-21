import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Loader from "../../components/common/Loader";
import { AuthSplitLayout } from "../../components/layout/MainLayout";
import {
  acceptInviteWithPasswordApi,
  verifyInvitationApi,
} from "../../services/authService";
import { extractErrorMessage } from "../../utils/helpers";

export const INVITE_TOKEN_KEY = "pending_invite_token";
export const INVITE_EMAIL_KEY = "pending_invite_email";

export default function AcceptInvite() {
  const [params] = useSearchParams();
  const navigate = useNavigate();

  const token =
    params.get("token") ||
    params.get("invite_token") ||
    params.get("invite") ||
    "";
  const emailFromUrl = (params.get("email") || "").trim();

  const [inviteDetails, setInviteDetails] = useState(null);
  const [verifying, setVerifying] = useState(Boolean(token));
  const [verifyError, setVerifyError] = useState("");

  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [alreadyRegistered, setAlreadyRegistered] = useState(false);

  useEffect(() => {
    if (!token) {
      setVerifying(false);
      return;
    }

    let mounted = true;
    (async () => {
      setVerifying(true);
      setVerifyError("");
      try {
        const details = await verifyInvitationApi(token);
        if (!mounted) return;
        setInviteDetails(details);
        if (details?.full_name) {
          setFullName(details.full_name);
        }
      } catch (err) {
        if (!mounted) return;
        setVerifyError(
          extractErrorMessage(
            err,
            "This invitation link is invalid or has expired."
          )
        );
      } finally {
        if (mounted) {
          setVerifying(false);
        }
      }
    })();

    return () => {
      mounted = false;
    };
  }, [token]);

  const resolvedEmail = (inviteDetails?.email || emailFromUrl || "").trim();
  const companyName = inviteDetails?.company_name || "Your Company";
  const tenantDisplay = inviteDetails?.tenant_id || inviteDetails?.company_id || "";

  const handleGoToSignIn = () => {
    if (token) {
      localStorage.setItem(INVITE_TOKEN_KEY, token);
      if (resolvedEmail) {
        localStorage.setItem(INVITE_EMAIL_KEY, resolvedEmail);
      } else {
        localStorage.removeItem(INVITE_EMAIL_KEY);
      }
    }
    navigate("/login", {
      state: {
        email: resolvedEmail,
        message: "Sign in with your account to accept your Company Admin invitation.",
      },
    });
  };

  const handleAcceptSubmit = async (event) => {
    event.preventDefault();
    setSubmitError("");
    setAlreadyRegistered(false);

    if (fullName.trim().length < 2) {
      setSubmitError("Full name must be at least 2 characters.");
      return;
    }

    if (!password.trim() || password.length < 6) {
      setSubmitError("Password must be at least 6 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setSubmitError("Password and confirm password do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const data = await acceptInviteWithPasswordApi({
        token,
        full_name: fullName.trim(),
        password,
      });

      localStorage.removeItem(INVITE_TOKEN_KEY);
      localStorage.removeItem(INVITE_EMAIL_KEY);

      navigate("/login", {
        replace: true,
        state: {
          email: data?.user?.email || resolvedEmail,
          message:
            data?.message ||
            "Company Admin invitation accepted! Please sign in to open your Company Admin Dashboard.",
        },
      });
    } catch (err) {
      const statusCode = err?.response?.status;
      if (statusCode === 409) {
        setAlreadyRegistered(true);
      }
      setSubmitError(
        extractErrorMessage(
          err,
          "Could not accept invitation. Please try again."
        )
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (!token) {
    return (
      <AuthSplitLayout
        title="Invalid Invitation"
        subtitle="This invitation link is invalid or incomplete"
      >
        <div className="alert alert-error" role="alert">
          Please ask your Super Admin to send a new invitation link.
        </div>
        <div className="auth-footer-switch">
          <Link to="/login">Back to Sign In</Link>
        </div>
      </AuthSplitLayout>
    );
  }

  if (verifying) {
    return <Loader label="Verifying your invitation..." />;
  }

  if (verifyError) {
    return (
      <AuthSplitLayout
        title="Invitation Unavailable"
        subtitle="This link can no longer be used"
      >
        <div className="alert alert-error" role="alert">
          {verifyError}
        </div>
        <div className="auth-footer-switch">
          Already accepted? <Link to="/login">Sign In</Link>
        </div>
      </AuthSplitLayout>
    );
  }

  return (
    <AuthSplitLayout
      title="Accept Company Admin Invite"
      subtitle={`Set your password to manage ${companyName}`}
    >
      <div className="alert alert-success" role="status">
        <div>
          <strong>Company:</strong> {companyName}
          {tenantDisplay ? ` (Tenant ID: ${tenantDisplay})` : ""}
        </div>
        <div>
          <strong>Email:</strong> {resolvedEmail}
        </div>
        <div>
          <strong>Assigned Role:</strong> Company Admin
        </div>
      </div>

      {submitError && (
        <div className="alert alert-error" role="alert">
          {submitError}
          {alreadyRegistered && (
            <div style={{ marginTop: 8 }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleGoToSignIn}
              >
                Sign In to Accept Invitation
              </button>
            </div>
          )}
        </div>
      )}

      <form onSubmit={handleAcceptSubmit}>
        <Input
          id="invite_full_name"
          type="text"
          label="Full Name"
          placeholder="Enter your full name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          required
        />

        <Input
          id="invite_email"
          type="email"
          label="Invited Email"
          value={resolvedEmail}
          readOnly
        />

        <Input
          id="invite_password"
          type={showPassword ? "text" : "password"}
          label="Create Password"
          placeholder="Minimum 6 characters"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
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

        <Input
          id="invite_confirm_password"
          type={showPassword ? "text" : "password"}
          label="Confirm Password"
          placeholder="Re-enter your password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          required
        />

        <Button type="submit" disabled={submitting}>
          <span>
            {submitting
              ? "Activating Account..."
              : "Accept Invitation & Activate Account"}
          </span>
        </Button>
      </form>

      <div className="auth-divider">or</div>

      <div className="auth-footer-switch">
        Already have an account?{" "}
        <button
          type="button"
          onClick={handleGoToSignIn}
          style={{
            background: "none",
            border: "none",
            color: "#2563eb",
            fontWeight: 600,
            cursor: "pointer",
            padding: 0,
          }}
        >
          Sign In &amp; Accept
        </button>
      </div>
    </AuthSplitLayout>
  );
}
