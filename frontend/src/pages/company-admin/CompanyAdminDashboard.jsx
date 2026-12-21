import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { unwrapApiResponse } from "../../services/api";
import { useAuth } from "../../hooks/useAuth";
import "./CompanyAdminDashboard.css";

const QUICK_ACTIONS = [
  { icon: "💼", title: "Company Details & P/L", desc: "Add business info, monthly sales & profit/loss", to: "/company-admin/business-data", color: "blue" },
  { icon: "🧠", title: "Knowledge Base (RAG)", desc: "Upload company PDF/TXT/CSV/DOCX for AI", to: "/company-admin/knowledge", color: "purple" },
  { icon: "✨", title: "Ask Company AI", desc: "Query sales, profit/loss & docs with RAG", to: "/user/ask-company-ai", color: "green" },
  { icon: "➕", title: "Add New User", desc: "Invite a team member", to: "/company-admin/users/create", color: "orange" },
  { icon: "👥", title: "Manage Users", desc: "View all users", to: "/company-admin/users", color: "blue" },
  { icon: "🤖", title: "Configure Chatbot", desc: "Set up bot behaviour", to: "/company-admin/chatbot-settings", color: "purple" },
];

function formatNumber(value) {
  if (value === null || value === undefined) return "—";
  return Number(value).toLocaleString("en-IN");
}

export default function CompanyAdminDashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  const adminName = user?.full_name || user?.name || "Admin";
  const companyName =
    stats?.company_name ||
    user?.company_name ||
    user?.tenant_name ||
    user?.company?.name ||
    "Your Company";
  const firstLetter = adminName.charAt(0).toUpperCase();

  const hour = new Date().getHours();
  const greeting =
    hour < 12 ? "Good Morning" : hour < 17 ? "Good Afternoon" : "Good Evening";

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        // Backend me ye endpoint ho to real data dikhega, warna "—" dikhega
        const res = await api.get("/company-admin/dashboard/stats");
        const data = unwrapApiResponse(res);
        if (mounted) setStats(data);
      } catch {
        if (mounted) setStats(null);
      } finally {
        if (mounted) setLoading(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  const statCards = [
    { icon: "👥", label: "Total Users", value: stats?.total_users, color: "blue" },
    { icon: "🟢", label: "Active Users", value: stats?.active_users, color: "green" },
    { icon: "💬", label: "Total Conversations", value: stats?.total_conversations, color: "purple" },
    { icon: "⚡", label: "Messages This Month", value: stats?.messages_this_month, color: "orange" },
  ];

  const setupSteps = [
    { done: true, text: "Company account activated" },
    { done: Boolean(stats?.chatbot_configured), text: "Configure your chatbot" },
    { done: (stats?.total_users ?? 0) > 0, text: "Add your first user" },
    { done: (stats?.total_conversations ?? 0) > 0, text: "Start your first conversation" },
  ];
  const completed = setupSteps.filter((s) => s.done).length;
  const progress = Math.round((completed / setupSteps.length) * 100);

  return (
    <div className="cad">
      {/* Welcome banner */}
      <section className="cad-hero">
        <div className="cad-hero-left">
          <div className="cad-avatar">{firstLetter}</div>
          <div>
            <p className="cad-hero-greet">{greeting} 👋</p>
            <h1 className="cad-hero-title">{adminName}</h1>
            <p className="cad-hero-sub">
              <span className="cad-badge">Company Admin</span> {companyName}
            </p>
          </div>
        </div>
        <Link to="/company-admin/users/create" className="cad-hero-btn">
          + Add User
        </Link>
      </section>

      {/* Stats */}
      <section className="cad-stats">
        {statCards.map((card) => (
          <div key={card.label} className={`cad-stat cad-${card.color}`}>
            <div className="cad-stat-icon">{card.icon}</div>
            <div>
              <p className="cad-stat-label">{card.label}</p>
              <p className="cad-stat-value">
                {loading ? <span className="cad-skeleton" /> : formatNumber(card.value)}
              </p>
            </div>
          </div>
        ))}
      </section>

      <div className="cad-grid">
        {/* Quick actions */}
        <section className="cad-card">
          <h2 className="cad-card-title">Quick Actions</h2>
          <div className="cad-actions">
            {QUICK_ACTIONS.map((a) => (
              <Link key={a.title} to={a.to} className={`cad-action cad-${a.color}`}>
                <span className="cad-action-icon">{a.icon}</span>
                <span className="cad-action-title">{a.title}</span>
                <span className="cad-action-desc">{a.desc}</span>
              </Link>
            ))}
          </div>
        </section>

        {/* Setup progress */}
        <section className="cad-card">
          <div className="cad-card-head">
            <h2 className="cad-card-title">Setup Progress</h2>
            <span className="cad-progress-text">{progress}%</span>
          </div>
          <div className="cad-progress">
            <div style={{ width: `${progress}%` }} />
          </div>
          <ul className="cad-steps">
            {setupSteps.map((step) => (
              <li key={step.text} className={step.done ? "done" : ""}>
                <span className="cad-check">{step.done ? "✓" : ""}</span>
                {step.text}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}