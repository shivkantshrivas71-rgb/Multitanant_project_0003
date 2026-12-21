import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { AuthSplitLayout } from "../../components/layout/MainLayout";
import { sendVerificationOtpApi } from "../../services/authService";
import { extractErrorMessage } from "../../utils/helpers";
import { validateEmail } from "../../utils/validators";

export default function VerifyEmail() {
  const location = useLocation();
  const navigate = useNavigate();

  const [email, setEmail] = useState(location.state?.email || "");
  const [error, setError] = useState("");
  const [isSending, setIsSending] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    const emailError = validateEmail(email);
    if (emailError) {
      setError(emailError);
      return;
    }

    setIsSending(true);
    try {
      const normalizedEmail = email.trim();
      const data = await sendVerificationOtpApi(normalizedEmail);
      navigate("/verify-otp", {
        replace: true,
        state: {
          email: normalizedEmail,
          message: data.message,
        },
      });
    } catch (err) {
      setError(extractErrorMessage(err, "Could not send verification OTP."));
    } finally {
      setIsSending(false);
    }
  };

  return (
    <AuthSplitLayout
      title="Verify Email"
      subtitle="Enter your registered email to receive a 6-digit verification OTP"
    >
      <form onSubmit={handleSubmit}>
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
          required
        />

        <Button type="submit" disabled={isSending}>
          <span>{isSending ? "Sending OTP..." : "→ Send Verification OTP"}</span>
        </Button>

        <div className="auth-row-options" style={{ marginTop: "14px", marginBottom: 0 }}>
          <Link to="/verify-otp">Already have an OTP?</Link>
          <Link to="/login">Back to Sign In</Link>
        </div>
      </form>

      <div className="auth-divider">or</div>

      <div className="auth-footer-switch">
        Need an account? <Link to="/register">Create Account</Link>
      </div>
    </AuthSplitLayout>
  );
}
