import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { unwrapApiResponse } from "../../services/api";

import {
  getDashboardStatsApi,
  getDashboardActivityApi,
  getDashboardUsageApi,
  getDashboardCompaniesApi,
} from "../../services/dashboardService";

import "./SuperAdminDashboard.css";

// --------------------------------
// HELPER FUNCTIONS
// --------------------------------

function getList(data, keys = []) {
  if (Array.isArray(data)) return data;

  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key];
  }

  return [];
}

function formatNumber(value) {
  if (value === undefined || value === null) return "--";
  return Number(value).toLocaleString("en-IN");
}

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => item?.msg)
      .filter(Boolean);

    if (messages.length > 0) return messages.join("; ");
  }

  return (
    error?.response?.data?.message ||
    error?.message ||
    "Unable to load data"
  );
}

// --------------------------------
// STAT CARD
// --------------------------------

function StatCard({ icon, title, value, color, growth }) {
  return (
    <div className={`stat-card stat-${color}`}>
      <div className="stat-icon">{icon}</div>

      <div className="stat-info">
        <p>{title}</p>
        <h2>{formatNumber(value)}</h2>

        <span className="growth">
          {growth || ""}
        </span>
      </div>

      <div className="stat-wave"></div>
    </div>
  );
}

// --------------------------------
// USAGE CHART
// --------------------------------

function UsageChart({ data }) {
  const values = data
    .map((item) =>
      Number(item.value ?? item.conversations ?? item.count)
    )
    .filter(Number.isFinite);

  if (values.length < 2) {
    return (
      <div className="chart-empty">
        <span>📊</span>
        <p>
          Usage analytics will appear here when API data is available.
        </p>
      </div>
    );
  }

  const max = Math.max(...values, 1) * 1.15;

  const points = values
    .map((value, index) => {
      const x = 30 + (index * 760) / (values.length - 1);
      const y = 175 - (value / max) * 150;

      return `${x},${y}`;
    })
    .join(" ");

  const areaPoints = `30,180 ${points} 790,180`;

  return (
    <svg
      className="usage-svg"
      viewBox="0 0 820 220"
      preserveAspectRatio="none"
    >
      {[25, 65, 105, 145, 180].map((y) => (
        <line
          key={y}
          x1="30"
          y1={y}
          x2="800"
          y2={y}
          stroke="#e7edf8"
          strokeDasharray="4 4"
        />
      ))}

      <polygon
        points={areaPoints}
        fill="url(#chartGradient)"
      />

      <polyline
        points={points}
        fill="none"
        stroke="#2463eb"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {values.map((value, index) => {
        const x = 30 + (index * 760) / (values.length - 1);
        const y = 175 - (value / max) * 150;

        return (
          <circle
            key={index}
            cx={x}
            cy={y}
            r="4"
            fill="#2463eb"
            stroke="white"
            strokeWidth="2"
          />
        );
      })}

      <defs>
        <linearGradient
          id="chartGradient"
          x1="0"
          y1="0"
          x2="0"
          y2="1"
        >
          <stop offset="0%" stopColor="#2563eb" stopOpacity=".28" />
          <stop offset="100%" stopColor="#2563eb" stopOpacity=".02" />
        </linearGradient>
      </defs>
    </svg>
  );
}

// --------------------------------
// MAIN SUPER ADMIN DASHBOARD
// --------------------------------

export default function SuperAdminDashboard() {
  const navigate = useNavigate();

  const [stats, setStats] = useState({});
  const [activities, setActivities] = useState([]);
  const [usage, setUsage] = useState([]);
  const [companies, setCompanies] = useState([]);

  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState([]);

  const [period, setPeriod] = useState("30D");
  const [search, setSearch] = useState("");

  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteForm, setInviteForm] = useState({
    email: "",
    companyId: "",
    message: "",
  });
  const [inviteSending, setInviteSending] = useState(false);
  const [inviteError, setInviteError] = useState("");
  const [inviteSuccess, setInviteSuccess] = useState("");

  // --------------------------------
  // LOAD DASHBOARD APIs
  // --------------------------------

  useEffect(() => {
    let active = true;

    async function loadDashboard() {
      setLoading(true);
      setErrors([]);

      const requests = [
        ["stats", getDashboardStatsApi],
        ["activity", getDashboardActivityApi],
        ["usage", getDashboardUsageApi],
        ["companies", getDashboardCompaniesApi],
      ];

      const results = await Promise.allSettled(
        requests.map(([, request]) => request())
      );

      if (!active) return;

      const newErrors = [];

      results.forEach((result, index) => {
        const name = requests[index][0];

        if (result.status === "rejected") {
          newErrors.push(
            `${name}: ${getErrorMessage(result.reason)}`
          );
          return;
        }

        const data = result.value;

        if (name === "stats") {
          setStats(data?.stats || data || {});
        }

        if (name === "activity") {
          setActivities(
            getList(data, ["activities", "items", "results"])
          );
        }

        if (name === "usage") {
          setUsage(
            getList(data, ["usage", "items", "results", "data"])
          );
        }

        if (name === "companies") {
          setCompanies(
            getList(data, ["companies", "items", "results"])
          );
        }
      });

      setErrors(newErrors);
      setLoading(false);
    }

    loadDashboard();

    return () => {
      active = false;
    };
  }, [period]);

  // --------------------------------
  // DASHBOARD STATISTICS
  // --------------------------------

  const cards = [
    {
      title: "Total Companies",
      value: stats.total_companies,
      icon: "🏢",
      color: "blue",
      growth: stats.companies_growth,
    },
    {
      title: "Total Users",
      value: stats.total_users,
      icon: "👥",
      color: "purple",
      growth: stats.users_growth,
    },
    {
      title: "Company Admins",
      value: stats.total_admins,
      icon: "🛡️",
      color: "green",
      growth: stats.admins_growth,
    },
    {
      title: "AI Conversations",
      value: stats.total_conversations,
      icon: "💬",
      color: "orange",
      growth: stats.conversations_growth,
    },
  ];

  // --------------------------------
  // COMPANY SEARCH
  // --------------------------------

  const filteredCompanies = companies.filter((company) =>
    `${company.company_name || company.name || ""} ${company.tenant_id || ""}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  const totalUsage = Number(stats.total_conversations) || 0;

  // --------------------------------
  // ADD COMPANY NAVIGATION
  // --------------------------------

  const handleAddCompany = () => {
    navigate("/super-admin/companies/add");
  };

  const handleViewCompanies = () => {
    navigate("/super-admin/companies");
  };

  const handleOpenInvite = () => {
    setInviteError("");
    setInviteSuccess("");
    setInviteOpen(true);
  };

  const handleCloseInvite = () => {
    if (inviteSending) return;

    setInviteOpen(false);
    setInviteError("");
    setInviteSuccess("");
    setInviteForm({ email: "", companyId: "", message: "" });
  };

  const handleInviteSubmit = async (event) => {
    event.preventDefault();
    setInviteError("");
    setInviteSuccess("");
    setInviteSending(true);

    try {
      const response = await api.post("/super-admin/invitations", {
        email: inviteForm.email.trim(),
        tenant_id: inviteForm.companyId,
        message: inviteForm.message.trim(),
      });

      const result = unwrapApiResponse(response);

      if (!result.success) {
        throw new Error(result.message || "Unable to send invitation.");
      }

      setInviteSuccess(
        result.message || "Invitation sent successfully."
      );
    } catch (error) {
      setInviteError(getErrorMessage(error));
    } finally {
      setInviteSending(false);
    }
  };

  return (
    <div className="nexa-dashboard">

      {/* TOP HEADER */}

      <div className="nexa-topbar">

        <div className="nexa-search">
          <span>⌕</span>

          <input
            placeholder="Search companies, users..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className="nexa-top-profile">

          <button className="notification">
            ♧<sup>3</sup>
          </button>

          <div className="avatar">SA</div>

          <strong>Super Admin</strong>

          <span>⌄</span>
        </div>

      </div>

      {/* PAGE TITLE AND ACTIONS */}

      <div className="nexa-title-row">

        <div>
          <h1>Super Admin Dashboard</h1>

          <p>
            Manage your platform, monitor usage and grow your AI chatbot ecosystem.
          </p>
        </div>

        <div className="nexa-header-actions">

          <button
            className="add-company-btn"
            onClick={handleAddCompany}
          >
            <span>+</span>
            Add Company
          </button>

          <button
            type="button"
            className="invite-btn"
            onClick={handleOpenInvite}
            aria-label="Invite a user"
            title="Invite a user"
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 20 20"
              fill="none"
            >
              <path
                d="M8 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M2.5 16.8c.35-2.9 2.45-4.6 5.5-4.6 1.25 0 2.35.3 3.2.85"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M15.5 9.1v6.2m-3.1-3.1h6.2"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
              />
            </svg>
            <span>Invite</span>
          </button>

          <div className="period-select">
            <span>▣</span>

            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
            >
              <option value="7D">Last 7 Days</option>
              <option value="30D">Last 30 Days</option>
              <option value="90D">Last 90 Days</option>
              <option value="1Y">Last Year</option>
            </select>
          </div>

        </div>

      </div>

      {/* API ERRORS */}

      {errors.length > 0 && (
        <div className="nexa-api-error">
          <strong>
            Some dashboard data could not load.
          </strong>

          {errors.map((error) => (
            <p key={error}>{error}</p>
          ))}
        </div>
      )}

      {/* STAT CARDS */}

      <section className="nexa-stats-grid">

        {cards.map((card) => (
          <StatCard
            key={card.title}
            {...card}
            value={loading ? null : card.value}
          />
        ))}

      </section>

      {/* CHART AND ACTIVITY */}

      <section className="nexa-middle-grid">

        <div className="nexa-panel platform-panel">

          <div className="panel-heading">

            <div>
              <h2>▥ Platform Usage</h2>
              <p>AI conversations over time</p>
            </div>

            <div className="chart-period">

              {["7D", "30D", "90D", "1Y"].map((item) => (
                <button
                  key={item}
                  className={period === item ? "selected" : ""}
                  onClick={() => setPeriod(item)}
                >
                  {item}
                </button>
              ))}

            </div>

          </div>

          <div className="chart-container">

            <div className="chart-labels">
              <span>10K</span>
              <span>8K</span>
              <span>6K</span>
              <span>4K</span>
              <span>2K</span>
              <span>0</span>
            </div>

            <div className="chart-content">

              <UsageChart data={usage} />

              <div className="chart-bottom-labels">

                {usage.map((item, index) => (
                  <span key={index}>
                    {item.label || item.date || ""}
                  </span>
                ))}

              </div>

            </div>

          </div>

        </div>

        {/* RECENT ACTIVITY */}

        <div className="nexa-panel activity-panel">

          <div className="panel-heading">

            <h2>⚡ Recent Activity</h2>

            <button className="view-link">
              View All →
            </button>

          </div>

          {activities.length === 0 ? (

            <div className="empty-state">
              {loading
                ? "Loading activities..."
                : "No recent activity"}
            </div>

          ) : (

            activities.slice(0, 5).map((item, index) => (

              <div
                className="activity-row"
                key={item.id || index}
              >

                <div className="activity-icon">
                  {item.icon || "●"}
                </div>

                <div>

                  <strong>
                    {item.title || item.action || "Platform activity"}
                  </strong>

                  <p>
                    {item.description || item.message || ""}
                  </p>

                  <small>
                    {item.created_at || item.time || ""}
                  </small>

                </div>

              </div>

            ))

          )}

        </div>

      </section>

      {/* COMPANY TABLE AND USAGE SUMMARY */}

      <section className="nexa-bottom-grid">

        {/* COMPANIES TABLE */}

        <div className="nexa-panel companies-panel">

          <div className="panel-heading">

            <h2>▦ Companies Overview</h2>

            <button
              className="view-all-button"
              onClick={handleViewCompanies}
            >
              View All Companies →
            </button>

          </div>

          <div className="table-wrapper">

            <table>

              <thead>
                <tr>
                  <th>Company Name</th>
                  <th>Tenant ID</th>
                  <th>Total Users</th>
                  <th>Status</th>
                  <th>Created At</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>

                {filteredCompanies.map((company, index) => (

                  <tr
                    key={
                      company.id ||
                      company._id ||
                      company.tenant_id ||
                      index
                    }
                  >

                    <td>

                      <span className="company-avatar">
                        {(company.company_name || company.name || "C")[0]}
                      </span>

                      {company.company_name ||
                        company.name ||
                        "Unnamed Company"}

                    </td>

                    <td>
                      {company.tenant_id || "--"}
                    </td>

                    <td>
                      {formatNumber(
                        company.total_users ?? company.user_count
                      )}
                    </td>

                    <td>

                      <span
                        className={`status-badge ${
                          String(company.status).toLowerCase() === "active"
                            ? "active"
                            : "pending"
                        }`}
                      >
                        ● {company.status || "Unknown"}
                      </span>

                    </td>

                    <td>
                      {company.created_at
                        ? new Date(company.created_at).toLocaleDateString("en-IN")
                        : "--"}
                    </td>

                    <td>
                      <button
                        type="button"
                        onClick={handleViewCompanies}
                        title="Manage company plan & status"
                        style={{
                          background: "none",
                          border: "none",
                          cursor: "pointer",
                          fontSize: "16px",
                          padding: "4px 8px",
                        }}
                      >
                        ⋮
                      </button>
                    </td>

                  </tr>

                ))}

                {!loading && filteredCompanies.length === 0 && (

                  <tr>
                    <td colSpan="6" className="empty-table">
                      No companies found.
                    </td>
                  </tr>

                )}

              </tbody>

            </table>

          </div>

        </div>

        {/* USAGE SUMMARY */}

        <div className="nexa-panel summary-panel">

          <h2>Usage Summary</h2>

          <div className="usage-summary">

            <div className="donut-chart">

              <div className="donut-inner">

                <strong>
                  {totalUsage
                    ? formatNumber(totalUsage)
                    : "--"}
                </strong>

                <span>Total Conversations</span>

              </div>

            </div>

            <div className="summary-legend">

              <p>
                <i className="dot blue-dot"></i>
                Conversations
              </p>

              <p>
                <i className="dot purple-dot"></i>
                Active Users
              </p>

              <p>
                <i className="dot green-dot"></i>
                Other
              </p>

            </div>

          </div>

          <div className="growth-notice">

            <span>💡</span>

            <div>
              <strong>Your platform is growing!</strong>

              <p>
                Connect usage analytics to see platform growth.
              </p>
            </div>

          </div>

        </div>

      </section>

      {/* FOOTER */}

      <footer className="nexa-footer">
        NEXA AI © 2026 | Multi-Tenant Chatbot Platform
      </footer>

      {inviteOpen && (
        <div
          className="invite-modal-backdrop"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) handleCloseInvite();
          }}
        >
          <div
            className="invite-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="invite-modal-title"
            aria-describedby="invite-modal-description"
          >
            <div className="invite-modal-header">
              <div className="invite-modal-icon" aria-hidden="true">
                <svg viewBox="0 0 20 20" fill="none">
                  <path
                    d="M8 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <path
                    d="M2.5 16.8c.35-2.9 2.45-4.6 5.5-4.6 1.25 0 2.35.3 3.2.85"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <path
                    d="M15.5 9.1v6.2m-3.1-3.1h6.2"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                  />
                </svg>
              </div>

              <div className="invite-modal-heading">
                <h2 id="invite-modal-title">Invite a Company Admin</h2>
                <p id="invite-modal-description">
                  Select a company and send an invitation by email.
                </p>
              </div>

              <button
                type="button"
                className="invite-modal-close"
                onClick={handleCloseInvite}
                disabled={inviteSending}
                aria-label="Close invitation dialog"
              >
                ×
              </button>
            </div>

            <form onSubmit={handleInviteSubmit}>
              <div className="invite-modal-body">
                <div className="invite-field">
                  <label htmlFor="invite-email">Email address</label>
                  <input
                    id="invite-email"
                    className="invite-input"
                    type="email"
                    autoComplete="email"
                    placeholder="name@company.com"
                    value={inviteForm.email}
                    onChange={(event) =>
                      setInviteForm((current) => ({
                        ...current,
                        email: event.target.value,
                      }))
                    }
                    required
                  />
                </div>

                <div className="invite-field">
                  <label htmlFor="invite-company">Company</label>
                  <select
                    id="invite-company"
                    className="invite-input"
                    value={inviteForm.companyId}
                    onChange={(event) =>
                      setInviteForm((current) => ({
                        ...current,
                        companyId: event.target.value,
                      }))
                    }
                    required
                  >
                    <option value="">
                      {loading
                        ? "Loading companies..."
                        : companies.length > 0
                          ? "Select a company"
                          : "No companies available"}
                    </option>
                    {companies.map((company) => {
                      const companyId =
                        company._id ?? company.id ?? company.tenant_id;

                      if (companyId === undefined || companyId === null) {
                        return null;
                      }

                      return (
                        <option key={String(companyId)} value={String(companyId)}>
                          {company.company_name || company.name || "Unnamed Company"}
                          {company.tenant_id ? ` (${company.tenant_id})` : ""}
                        </option>
                      );
                    })}
                  </select>
                  {companies.length === 0 && !loading && (
                    <small className="invite-field-help">
                      Add a company first, then you can invite its admin.
                    </small>
                  )}
                </div>

                <div className="invite-field">
                  <label htmlFor="invite-role">Role</label>
                  <input
                    id="invite-role"
                    className="invite-input invite-role-input"
                    type="text"
                    value="Company Admin"
                    readOnly
                  />
                </div>

                <div className="invite-field">
                  <label htmlFor="invite-message">Message (optional)</label>
                  <textarea
                    id="invite-message"
                    className="invite-input invite-message-input"
                    rows="4"
                    maxLength="500"
                    placeholder="Write a short note explaining this invitation."
                    value={inviteForm.message}
                    onChange={(event) =>
                      setInviteForm((current) => ({
                        ...current,
                        message: event.target.value,
                      }))
                    }
                  />
                  <small className="invite-field-help">
                    The recipient will see this message in the invitation email.
                  </small>
                </div>

                {inviteError && (
                  <div className="invite-status invite-status-error" role="alert">
                    {inviteError}
                  </div>
                )}

                {inviteSuccess && (
                  <div className="invite-status invite-status-success" role="status">
                    {inviteSuccess}
                  </div>
                )}
              </div>

              <div className="invite-modal-footer">
                <button
                  type="button"
                  className="invite-cancel-btn"
                  onClick={handleCloseInvite}
                  disabled={inviteSending}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="invite-submit-btn"
                  disabled={inviteSending || loading || companies.length === 0}
                >
                  {inviteSending ? "Sending..." : "Send Invitation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}
