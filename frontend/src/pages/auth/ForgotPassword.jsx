import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { AuthSplitLayout } from "../../components/layout/MainLayout";
import { forgotPasswordApi } from "../../services/authService";
import { extractErrorMessage } from "../../utils/helpers";
import { validateEmail } from "../../utils/validators";

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    const emailError = validateEmail(email);
    if (emailError) {
      setError(emailError);
      return;
    }

    setIsSubmitting(true);
    try {
      const normalizedEmail = email.trim();
      const data = await forgotPasswordApi(normalizedEmail);
      navigate("/reset-password", {
        replace: true,
        state: {
          email: normalizedEmail,
          message: data.message,
        },
      });
    } catch (err) {
      setError(extractErrorMessage(err, "Could not send reset OTP."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthSplitLayout
      title="Forgot Password?"
      subtitle="Enter your registered email to receive a 6-digit reset OTP"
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

        <Button type="submit" disabled={isSubmitting}>
          <span>{isSubmitting ? "Sending OTP..." : "→ Send Reset OTP"}</span>
        </Button>

        <div className="auth-row-options" style={{ marginTop: "14px", marginBottom: 0 }}>
          <Link to="/reset-password">Already have an OTP?</Link>
          <Link to="/login">Back to Sign In</Link>
        </div>
      </form>

      <div className="auth-divider">or</div>

      <div className="auth-footer-switch">
        Remembered your password? <Link to="/login">Sign In</Link>
      </div>
    </AuthSplitLayout>
  );
}
