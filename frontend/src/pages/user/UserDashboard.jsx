import { useEffect, useState } from "react";
import MainLayout from "../../components/layout/MainLayout";
import { useAuth } from "../../hooks/useAuth";
import { getUserDashboardApi } from "../../services/dashboardService";
import { extractErrorMessage } from "../../utils/helpers";

const NAV_ITEMS = [
  { label: "AI Chatbot", to: "/chatbot" },
  { label: "Ask Company AI", to: "/user/ask-company-ai" },
  { label: "Dashboard", to: "/user/dashboard" },
];

export default function UserDashboard() {
  const { user } = useAuth();
  const [serverMessage, setServerMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await getUserDashboardApi();
        if (active) {
          setServerMessage(res.message);
        }
      } catch (err) {
        if (active) {
          setError(extractErrorMessage(err, "Unable to load user dashboard."));
        }
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  return (
    <MainLayout
      title="User Dashboard"
      sidebarTitle="AI Assistant"
      navItems={NAV_ITEMS}
    >
      {error && <div className="alert alert-error">{error}</div>}
      {serverMessage && (
        <div className="alert alert-success">{serverMessage}</div>
      )}

      <div className="panel-card">
        <h3>Account Summary</h3>
        <p>
          <strong>Name:</strong> {user?.full_name}
        </p>
        <p>
          <strong>Email:</strong> {user?.email}
        </p>
        <p>
          <strong>Role:</strong> {user?.role}
        </p>
        <p>
          <strong>Tenant ID:</strong> {user?.tenant_id || "Personal"}
        </p>
      </div>
    </MainLayout>
  );
}
