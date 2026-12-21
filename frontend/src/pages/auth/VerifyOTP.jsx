import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { AuthSplitLayout } from "../../components/layout/MainLayout";
import {
  confirmEmailVerificationApi,
  sendVerificationOtpApi,
} from "../../services/authService";
import { extractErrorMessage } from "../../utils/helpers";
import { validateEmail, validateOtp } from "../../utils/validators";

export default function VerifyOTP() {
  const location = useLocation();
  const navigate = useNavigate();

  const [email, setEmail] = useState(location.state?.email || "");
  const [otp, setOtp] = useState("");
  const [message, setMessage] = useState(location.state?.message || "");
  const [error, setError] = useState("");
  const [isConfirming, setIsConfirming] = useState(false);
  const [isResending, setIsResending] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");

    const emailError = validateEmail(email);
    if (emailError) {
      setError(emailError);
      return;
    }

    const otpError = validateOtp(otp);
    if (otpError) {
      setError(otpError);
      return;
    }

    setIsConfirming(true);
    try {
      const normalizedEmail = email.trim();
      const data = await confirmEmailVerificationApi({
        email: normalizedEmail,
        otp: otp.trim(),
      });
      navigate("/login", {
        replace: true,
        state: {
          email: normalizedEmail,
          message: data.message,
        },
      });
    } catch (err) {
      setError(extractErrorMessage(err, "OTP verification failed."));
    } finally {
      setIsConfirming(false);
    }
  };

  const handleResend = async () => {
    setError("");
    setMessage("");
    const emailError = validateEmail(email);
    if (emailError) {
      setError(emailError);
      return;
    }

    setIsResending(true);
    try {
      const data = await sendVerificationOtpApi(email.trim());
      setMessage(data.message);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not resend OTP."));
    } finally {
      setIsResending(false);
    }
  };

  return (
    <AuthSplitLayout
      title="Confirm Email OTP"
      subtitle="Enter the 6-digit OTP sent to your email address"
    >
      <form onSubmit={handleSubmit}>
        {message && (
          <div className="alert alert-success" role="status">
            {message}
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
          required
        />

        <Input
          id="otp"
          type="text"
          inputMode="numeric"
          maxLength={6}
          placeholder="6-Digit OTP"
          value={otp}
          onChange={(e) => setOtp(e.target.value)}
          required
        />

        <Button type="submit" disabled={isConfirming}>
          <span>{isConfirming ? "Verifying..." : "→ Confirm & Verify Email"}</span>
        </Button>

        <div className="auth-row-options" style={{ marginTop: "14px", marginBottom: 0 }}>
          <button
            type="button"
            className="btn-link"
            onClick={handleResend}
            disabled={isResending}
          >
            {isResending ? "Sending..." : "Resend OTP"}
          </button>
          <Link to="/login">Back to Sign In</Link>
        </div>
      </form>

      <div className="auth-divider">or</div>

      <div className="auth-footer-switch">
        Want to change email? <Link to="/verify-email">Re-enter Email</Link>
      </div>
    </AuthSplitLayout>
  );
}
