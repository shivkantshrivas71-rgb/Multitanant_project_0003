import { useEffect, useState } from "react";
import { useAuth } from "../../hooks/useAuth";
import api, { unwrapApiResponse } from "../../services/api";

export default function CompanyAdminProfile() {
  const { user } = useAuth();
  const [companyInfo, setCompanyInfo] = useState(null);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const res = await api.get("/company-admin/dashboard/stats");
        const data = unwrapApiResponse(res);
        if (mounted) setCompanyInfo(data);
      } catch {
        // Ignore if stats fail
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <div style={{ padding: 24 }}>
      <div
        style={{
          maxWidth: 620,
          background: "#fff",
          border: "1px solid #eef0f4",
          borderRadius: 16,
          padding: 28,
          boxShadow: "0 2px 10px rgba(15,23,42,0.04)",
        }}
      >
        <h2 style={{ margin: "0 0 6px", color: "#111827" }}>Company Admin Profile</h2>
        <p style={{ margin: "0 0 20px", color: "#6b7280", fontSize: 14 }}>
          Your verified role and tenant details from MongoDB.
        </p>

        <div style={{ display: "grid", gap: 14 }}>
          <div>
            <small style={{ color: "#6b7280" }}>Full Name</small>
            <div style={{ fontWeight: 600, fontSize: 15 }}>{user?.full_name || "--"}</div>
          </div>
          <div>
            <small style={{ color: "#6b7280" }}>Email</small>
            <div style={{ fontWeight: 600, fontSize: 15 }}>{user?.email || "--"}</div>
          </div>
          <div>
            <small style={{ color: "#6b7280" }}>Role</small>
            <div style={{ fontWeight: 600, fontSize: 15 }}>{user?.role || "--"}</div>
          </div>
          <div>
            <small style={{ color: "#6b7280" }}>Company</small>
            <div style={{ fontWeight: 600, fontSize: 15 }}>
              {companyInfo?.company_name || "Your Company"}
            </div>
          </div>
          <div>
            <small style={{ color: "#6b7280" }}>Tenant ID</small>
            <div style={{ fontWeight: 600, fontSize: 14, fontFamily: "monospace" }}>
              {companyInfo?.tenant_id || user?.tenant_id || "--"}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
