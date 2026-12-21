import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { unwrapApiResponse } from "../../services/api";
import { extractErrorMessage } from "../../utils/helpers";

export default function CompanyUsers() {
  const [users, setUsers] = useState([]);
  const [companyName, setCompanyName] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get("/company-admin/users");
      const data = unwrapApiResponse(response);
      setUsers(Array.isArray(data?.users) ? data.users : []);
      setCompanyName(data?.company_name || "");
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load company users."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  return (
    <div style={{ padding: 24 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
          marginBottom: 20,
        }}
      >
        <div>
          <h2 style={{ margin: "0 0 4px", color: "#111827" }}>
            {companyName ? `${companyName} — Users` : "Company Users"} ({users.length})
          </h2>
          <p style={{ margin: 0, color: "#6b7280", fontSize: 14 }}>
            Users belonging to your company tenant.
          </p>
        </div>

        <div style={{ display: "flex", gap: 10 }}>
          <button
            type="button"
            onClick={loadUsers}
            disabled={loading}
            style={{
              padding: "9px 14px",
              borderRadius: 8,
              border: "1px solid #d1d5db",
              background: "#fff",
              cursor: "pointer",
              fontWeight: 600,
            }}
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
          <Link
            to="/company-admin/users/create"
            style={{
              padding: "9px 16px",
              borderRadius: 8,
              background: "#2563eb",
              color: "#fff",
              textDecoration: "none",
              fontWeight: 600,
            }}
          >
            + Add User
          </Link>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert" style={{ marginBottom: 16 }}>
          {error}
        </div>
      )}

      <div
        style={{
          background: "#fff",
          border: "1px solid #eef0f4",
          borderRadius: 14,
          padding: 20,
          boxShadow: "0 2px 10px rgba(15,23,42,0.04)",
          overflowX: "auto",
        }}
      >
        {loading ? (
          <p style={{ color: "#6b7280", textAlign: "center", padding: 24 }}>
            Loading company users...
          </p>
        ) : users.length === 0 ? (
          <div style={{ textAlign: "center", padding: 32, color: "#6b7280" }}>
            <p style={{ marginBottom: 14 }}>No users added to this company yet.</p>
            <Link
              to="/company-admin/users/create"
              style={{
                display: "inline-block",
                padding: "10px 16px",
                borderRadius: 8,
                background: "#2563eb",
                color: "#fff",
                textDecoration: "none",
                fontWeight: 600,
              }}
            >
              + Add Your First User
            </Link>
          </div>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
            <thead>
              <tr style={{ borderBottom: "1px solid #e5e7eb", color: "#6b7280", fontSize: 12 }}>
                <th style={{ padding: "10px 12px" }}>NAME</th>
                <th style={{ padding: "10px 12px" }}>EMAIL</th>
                <th style={{ padding: "10px 12px" }}>ROLE</th>
                <th style={{ padding: "10px 12px" }}>STATUS</th>
                <th style={{ padding: "10px 12px" }}>CREATED</th>
              </tr>
            </thead>
            <tbody>
              {users.map((item) => (
                <tr key={item.id} style={{ borderBottom: "1px solid #f1f5f9", fontSize: 14 }}>
                  <td style={{ padding: "12px", fontWeight: 600 }}>{item.full_name}</td>
                  <td style={{ padding: "12px" }}>{item.email}</td>
                  <td style={{ padding: "12px" }}>
                    <span
                      style={{
                        padding: "3px 10px",
                        borderRadius: 999,
                        background: item.role === "company_admin" ? "#dbeafe" : "#f1f5f9",
                        color: item.role === "company_admin" ? "#1d4ed8" : "#334155",
                        fontSize: 12,
                        fontWeight: 600,
                      }}
                    >
                      {item.role}
                    </span>
                  </td>
                  <td style={{ padding: "12px" }}>
                    <span
                      style={{
                        padding: "3px 10px",
                        borderRadius: 999,
                        background: item.is_active ? "#dcfce7" : "#fee2e2",
                        color: item.is_active ? "#15803d" : "#b91c1c",
                        fontSize: 12,
                        fontWeight: 600,
                      }}
                    >
                      {item.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td style={{ padding: "12px", color: "#6b7280" }}>
                    {item.created_at
                      ? new Date(item.created_at).toLocaleDateString("en-IN")
                      : "--"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
