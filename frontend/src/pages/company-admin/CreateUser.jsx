import { useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { unwrapApiResponse } from "../../services/api";
import { extractErrorMessage } from "../../utils/helpers";

export default function CreateUser() {
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (fullName.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }

    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }

    setLoading(true);
    try {
      const response = await api.post("/company-admin/users", {
        full_name: fullName.trim(),
        email: email.trim(),
        password,
      });
      const data = unwrapApiResponse(response);
      setSuccess(data?.message || "User created successfully.");
      setFullName("");
      setEmail("");
      setPassword("");
      setTimeout(() => navigate("/company-admin/users"), 800);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to create user."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: 24 }}>
      <div
        style={{
          maxWidth: 560,
          background: "#fff",
          border: "1px solid #eef0f4",
          borderRadius: 14,
          padding: 28,
          boxShadow: "0 2px 10px rgba(15,23,42,0.04)",
        }}
      >
        <h2 style={{ margin: "0 0 6px", color: "#111827" }}>Add Company User</h2>
        <p style={{ margin: "0 0 20px", color: "#6b7280", fontSize: 14 }}>
          Create a user account automatically linked to your company.
        </p>

        {success && (
          <div className="alert alert-success" role="status" style={{ marginBottom: 14 }}>
            {success}
          </div>
        )}
        {error && (
          <div className="alert alert-error" role="alert" style={{ marginBottom: 14 }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: 14 }}>
            <label htmlFor="ca-user-name" style={{ display: "block", fontWeight: 600, marginBottom: 6, fontSize: 14 }}>
              Full Name
            </label>
            <input
              id="ca-user-name"
              type="text"
              placeholder="Enter full name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
              style={{ width: "100%", padding: 11, borderRadius: 8, border: "1px solid #d1d5db" }}
            />
          </div>

          <div style={{ marginBottom: 14 }}>
            <label htmlFor="ca-user-email" style={{ display: "block", fontWeight: 600, marginBottom: 6, fontSize: 14 }}>
              Email Address
            </label>
            <input
              id="ca-user-email"
              type="email"
              placeholder="user@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              style={{ width: "100%", padding: 11, borderRadius: 8, border: "1px solid #d1d5db" }}
            />
          </div>

          <div style={{ marginBottom: 20 }}>
            <label htmlFor="ca-user-password" style={{ display: "block", fontWeight: 600, marginBottom: 6, fontSize: 14 }}>
              Password
            </label>
            <input
              id="ca-user-password"
              type="password"
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              style={{ width: "100%", padding: 11, borderRadius: 8, border: "1px solid #d1d5db" }}
            />
          </div>

          <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
            <button
              type="button"
              onClick={() => navigate("/company-admin/users")}
              disabled={loading}
              style={{
                padding: "10px 16px",
                borderRadius: 8,
                border: "1px solid #d1d5db",
                background: "#fff",
                cursor: "pointer",
              }}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              style={{
                padding: "10px 18px",
                borderRadius: 8,
                border: "none",
                background: "#2563eb",
                color: "#fff",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              {loading ? "Creating..." : "+ Create User"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
