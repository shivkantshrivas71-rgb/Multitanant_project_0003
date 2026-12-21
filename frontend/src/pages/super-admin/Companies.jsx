import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  getCompaniesApi,
  inviteCompanyAdminApi,
  toggleCompanyStatusApi,
  updateCompanyPlanApi,
} from "../../services/companyService";
import { ROUTES } from "../../routes/routeConfig";
import "./Companies.css";

function extractErrorMessage(err) {
  const detail = err?.response?.data?.detail;
  const detailText = Array.isArray(detail)
    ? detail.map((item) => item.msg || item).join(", ")
    : detail;

  return (
    err?.response?.data?.message ||
    detailText ||
    err?.message ||
    "Operation failed."
  );
}

export default function Companies() {
  const navigate = useNavigate();

  const [companies, setCompanies] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [actionMenuId, setActionMenuId] = useState(null);
  const menuRef = useRef(null);

  const [inviteCompany, setInviteCompany] = useState(null);
  const [inviteFullName, setInviteFullName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteMessage, setInviteMessage] = useState("");
  const [inviting, setInviting] = useState(false);
  const [inviteError, setInviteError] = useState("");
  const [inviteResult, setInviteResult] = useState(null);

  const loadCompanies = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getCompaniesApi();
      const list = Array.isArray(data)
        ? data
        : Array.isArray(data?.companies)
          ? data.companies
          : [];
      setCompanies(list);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCompanies();
  }, [loadCompanies]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setActionMenuId(null);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleExtendPlan = async (companyId, planName) => {
    setError("");
    setNotice("");
    try {
      const res = await updateCompanyPlanApi(companyId, {
        plan_name: planName,
        extra_days: 30,
      });
      setNotice(res?.message || "Plan 30 din ke liye badha diya gaya!");
      setActionMenuId(null);
      await loadCompanies();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleChangePlan = async (companyId, newPlan) => {
    setError("");
    setNotice("");
    try {
      const res = await updateCompanyPlanApi(companyId, {
        plan_name: newPlan,
        extra_days: 30,
      });
      setNotice(res?.message || `Plan ${newPlan} par update ho gaya!`);
      setActionMenuId(null);
      await loadCompanies();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleToggleStatus = async (companyId) => {
    setError("");
    setNotice("");
    try {
      const res = await toggleCompanyStatusApi(companyId);
      setNotice(res?.message || "Company status update ho gaya!");
      setActionMenuId(null);
      await loadCompanies();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const openInviteModal = (company) => {
    setActionMenuId(null);
    setInviteCompany(company);
    setInviteFullName("");
    setInviteEmail("");
    setInviteMessage("");
    setInviteError("");
    setInviteResult(null);
  };

  const closeInviteModal = () => {
    setInviteCompany(null);
    setInviteError("");
    setInviteResult(null);
  };

  const handleSendInvite = async (event) => {
    event.preventDefault();
    if (!inviteCompany) return;

    setInviteError("");
    setInviteResult(null);
    setInviting(true);
    try {
      const res = await inviteCompanyAdminApi({
        tenant_id: inviteCompany.id || inviteCompany.tenant_id,
        email: inviteEmail,
        full_name: inviteFullName,
        message: inviteMessage,
      });
      setInviteResult(res);
    } catch (err) {
      setInviteError(extractErrorMessage(err));
    } finally {
      setInviting(false);
    }
  };

  const filteredCompanies = companies.filter((company) => {
    const query = search.trim().toLowerCase();
    if (!query) return true;
    const name = (company.company_name || company.name || "").toLowerCase();
    const tenant = (company.tenant_id || "").toLowerCase();
    const plan = (company.plan_name || "").toLowerCase();
    return name.includes(query) || tenant.includes(query) || plan.includes(query);
  });

  return (
    <div className="companies-page">
      <div className="companies-header">
        <div>
          <h1>Company Overview ({companies.length})</h1>
          <p>
            Registered tenants, active subscription plans, remaining days, and admin invitations.
          </p>
        </div>

        <div className="companies-actions">
          <input
            type="text"
            className="companies-search"
            placeholder="Search company, tenant ID, or plan..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />

          <button
            type="button"
            className="companies-refresh-btn"
            onClick={loadCompanies}
            disabled={loading}
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>

          <button
            type="button"
            className="companies-add-btn"
            onClick={() => navigate(ROUTES.SUPER_ADMIN_ADD_COMPANY)}
          >
            + Add Company
          </button>
        </div>
      </div>

      {notice && (
        <div className="co-banner-success" role="status">
          {notice}
        </div>
      )}

      {error && (
        <div className="companies-error" role="alert">
          {error}
        </div>
      )}

      <div className="companies-card">
        {loading ? (
          <div className="companies-empty">Loading companies...</div>
        ) : filteredCompanies.length === 0 ? (
          <div className="companies-empty">
            <p>
              {companies.length === 0
                ? "Koi company nahi mili. Pehli company banayein."
                : "Search ke hisaab se koi company nahi mili."}
            </p>
            {companies.length === 0 && (
              <button
                type="button"
                className="companies-add-btn"
                onClick={() => navigate(ROUTES.SUPER_ADMIN_ADD_COMPANY)}
              >
                + Add Your First Company
              </button>
            )}
          </div>
        ) : (
          <div className="companies-table-wrap">
            <table className="companies-table">
              <thead>
                <tr>
                  <th>Company &amp; Tenant</th>
                  <th>Current Plan</th>
                  <th>Plan Validity</th>
                  <th>Users</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredCompanies.map((comp, index) => {
                  const displayName =
                    comp.company_name || comp.name || "Unnamed Company";
                  const isActive =
                    String(comp.status || "active").toLowerCase() === "active";
                  const planName = comp.plan_name || "Free Trial";
                  const planClass =
                    planName === "Enterprise"
                      ? "enterprise"
                      : planName === "Pro"
                        ? "pro"
                        : "";
                  const daysLeft = Number(comp.days_left ?? 0);

                  return (
                    <tr key={comp.id || comp.tenant_id || index}>
                      <td>
                        <div className="company-name-cell">
                          <span className="company-badge-avatar">
                            {displayName[0] || "C"}
                          </span>
                          <div>
                            <div>{displayName}</div>
                            <span className="tenant-pill">
                              {comp.tenant_id || "--"}
                            </span>
                          </div>
                        </div>
                      </td>

                      <td>
                        <span className={`plan-badge ${planClass}`.trim()}>
                          {planName}
                        </span>
                      </td>

                      <td>
                        {comp.is_expired ? (
                          <span className="validity-expired">
                            Expired / No Active Plan
                          </span>
                        ) : (
                          <div className="validity-wrap">
                            <span className="validity-days">
                              {daysLeft} Din Baki
                            </span>
                            <div className="validity-track">
                              <div
                                className={`validity-fill ${
                                  daysLeft < 7 ? "low" : ""
                                }`.trim()}
                                style={{
                                  width: `${Math.min((daysLeft / 30) * 100, 100)}%`,
                                }}
                              />
                            </div>
                          </div>
                        )}
                      </td>

                      <td>{comp.total_users ?? 0}</td>

                      <td>
                        <span
                          className={`company-status-pill ${
                            isActive ? "active" : "inactive"
                          }`}
                        >
                          ● {String(comp.status || "active").toUpperCase()}
                        </span>
                      </td>

                      <td>
                        <div className="co-actions-cell">
                          <button
                            type="button"
                            className="company-invite-btn"
                            onClick={() => openInviteModal(comp)}
                          >
                            ✉ Invite Admin
                          </button>

                          <button
                            type="button"
                            className="co-menu-trigger"
                            aria-label="Company actions"
                            onClick={() =>
                              setActionMenuId(
                                actionMenuId === comp.id ? null : comp.id
                              )
                            }
                          >
                            ⋮
                          </button>

                          {actionMenuId === comp.id && (
                            <div ref={menuRef} className="co-dropdown-menu">
                              <button
                                type="button"
                                className="co-dropdown-item"
                                onClick={() =>
                                  handleExtendPlan(comp.id, planName)
                                }
                              >
                                ➕ +30 Days Extend Plan
                              </button>

                              {planName !== "Pro" && (
                                <button
                                  type="button"
                                  className="co-dropdown-item"
                                  onClick={() =>
                                    handleChangePlan(comp.id, "Pro")
                                  }
                                >
                                  ⚡ Upgrade to Pro
                                </button>
                              )}

                              {planName !== "Enterprise" && (
                                <button
                                  type="button"
                                  className="co-dropdown-item"
                                  onClick={() =>
                                    handleChangePlan(comp.id, "Enterprise")
                                  }
                                >
                                  🚀 Upgrade to Enterprise
                                </button>
                              )}

                              <button
                                type="button"
                                className={`co-dropdown-item ${
                                  isActive ? "danger" : "success"
                                }`}
                                onClick={() => handleToggleStatus(comp.id)}
                              >
                                {isActive
                                  ? "⛔ Suspend Company"
                                  : "✅ Activate Company"}
                              </button>
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {inviteCompany && (
        <div className="co-invite-modal-backdrop" role="dialog" aria-modal="true">
          <div className="co-invite-modal-card">
            <div className="co-invite-modal-header">
              <div>
                <h2>Invite Company Admin</h2>
                <p>
                  {inviteCompany.company_name || inviteCompany.name} (Tenant:{" "}
                  {inviteCompany.tenant_id})
                </p>
              </div>
              <button
                type="button"
                className="co-invite-modal-close"
                onClick={closeInviteModal}
                aria-label="Close"
              >
                ×
              </button>
            </div>

            {inviteError && (
              <div className="companies-error" role="alert">
                {inviteError}
              </div>
            )}

            {inviteResult && (
              <div className="co-invite-success-box" role="status">
                <strong>
                  {inviteResult.message || "Invitation sent successfully!"}
                </strong>
                {inviteResult.invite_link && (
                  <div style={{ marginTop: 8 }}>
                    <span>Invite Link: </span>
                    <a
                      href={inviteResult.invite_link}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {inviteResult.invite_link}
                    </a>
                  </div>
                )}
              </div>
            )}

            <form onSubmit={handleSendInvite}>
              <div className="co-invite-form-group">
                <label htmlFor="invite-admin-name">Full Name</label>
                <input
                  id="invite-admin-name"
                  type="text"
                  placeholder="Enter admin name"
                  value={inviteFullName}
                  onChange={(e) => setInviteFullName(e.target.value)}
                />
              </div>

              <div className="co-invite-form-group">
                <label htmlFor="invite-admin-email">Email Address</label>
                <input
                  id="invite-admin-email"
                  type="email"
                  placeholder="admin@company.com"
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  required
                />
              </div>

              <div className="co-invite-form-group">
                <label htmlFor="invite-admin-message">Message (Optional)</label>
                <textarea
                  id="invite-admin-message"
                  rows={3}
                  placeholder="Welcome to your Company Admin portal..."
                  value={inviteMessage}
                  onChange={(e) => setInviteMessage(e.target.value)}
                />
              </div>

              <div className="co-invite-modal-actions">
                <button
                  type="button"
                  className="companies-refresh-btn"
                  onClick={closeInviteModal}
                  disabled={inviting}
                >
                  Close
                </button>
                <button
                  type="submit"
                  className="companies-add-btn"
                  disabled={inviting}
                >
                  {inviting ? "Sending..." : "Send Invitation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
