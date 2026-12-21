import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { AuthSplitLayout } from "../../components/layout/MainLayout";
import { forgotPasswordApi, resetPasswordApi } from "../../services/authService";
import { extractErrorMessage } from "../../utils/helpers";
import { validateOtp, validatePassword } from "../../utils/validators";

export default function ResetPassword() {
  const location = useLocation();
  const navigate = useNavigate();

  const [email, setEmail] = useState(location.state?.email || "");
  const [otp, setOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState(location.state?.message || "");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isResending, setIsResending] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");

    const otpError = validateOtp(otp);
    if (otpError) {
      setError(otpError);
      return;
    }

    const pwError = validatePassword(newPassword);
    if (pwError) {
      setError(pwError);
      return;
    }

    if (newPassword !== confirmPassword) {
      setError("New password and confirm password do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      const normalizedEmail = email.trim();
      const data = await resetPasswordApi({
        email: normalizedEmail,
        otp: otp.trim(),
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      navigate("/login", {
        replace: true,
        state: {
          email: normalizedEmail,
          message: data.message,
        },
      });
    } catch (err) {
      setError(extractErrorMessage(err, "Password reset failed."));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResend = async () => {
    setError("");
    setMessage("");
    if (!email.trim()) {
      setError("Please enter your email address first.");
      return;
    }

    setIsResending(true);
    try {
      const data = await forgotPasswordApi(email.trim());
      setMessage(data.message);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not resend OTP."));
    } finally {
      setIsResending(false);
    }
  };

  return (
    <AuthSplitLayout
      title="Reset Password"
      subtitle="Enter the 6-digit OTP sent to your email and set a new password"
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

        <Input
          id="new_password"
          type="password"
          placeholder="New Password"
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          required
        />

        <Input
          id="confirm_password"
          type="password"
          placeholder="Confirm New Password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          required
        />

        <Button type="submit" disabled={isSubmitting}>
          <span>{isSubmitting ? "Updating Password..." : "→ Reset Password"}</span>
        </Button>

        <div className="auth-row-options" style={{ marginTop: "14px", marginBottom: 0 }}>
          <button
            type="button"
            className="btn-link"
            onClick={handleResend}
            disabled={isResending}
          >
            {isResending ? "Sending..." : "Resend Reset OTP"}
          </button>
          <Link to="/login">Back to Sign In</Link>
        </div>
      </form>

      <div className="auth-divider">or</div>

      <div className="auth-footer-switch">
        Go back to <Link to="/login">Sign In</Link>
      </div>
    </AuthSplitLayout>
  );
}
