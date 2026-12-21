
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createCompanyApi } from "../../services/companyService";

import "./AddCompany.css";

function AddCompany() {
  const navigate = useNavigate();

  const [companyName, setCompanyName] = useState("");
  const [tenantId, setTenantId] = useState("");
  const [status, setStatus] = useState("active");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();

    setError("");
    setSuccess("");

    if (!companyName.trim() || !tenantId.trim()) {
      setError("Please enter company name and tenant ID.");
      return;
    }

    const companyData = {
      company_name: companyName.trim(),
      tenant_id: tenantId.trim().toLowerCase(),
      status,
    };

    try {
      setLoading(true);

      const response = await createCompanyApi(companyData);

      setSuccess(
        response.data?.message || "Company created successfully!"
      );

      setCompanyName("");
      setTenantId("");
      setStatus("active");

      setTimeout(() => {
        navigate("/super-admin/companies");
      }, 900);

    } catch (err) {
      const apiDetail = err.response?.data?.detail;
      const detailMessage = Array.isArray(apiDetail)
        ? apiDetail.map((item) => item.msg || item).join(", ")
        : apiDetail;

      setError(
        err.response?.data?.message ||
        detailMessage ||
        err.message ||
        "Unable to create company. Please try again."
      );

    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="add-company-page">

      <div className="add-company-header">
        <div>
          <h1>Add New Company</h1>
          <p>Create a new company in your platform.</p>
        </div>

        <button
          type="button"
          className="back-btn"
          onClick={() => navigate("/super-admin/companies")}
        >
          ← Back to Companies
        </button>
      </div>

      <div className="add-company-card">

        <h2>Company Information</h2>

        <p>Enter your company details below.</p>

        {/* SUCCESS MESSAGE */}

        {success && (
          <div className="form-success" role="status">
            {success}
          </div>
        )}

        {/* ERROR MESSAGE */}

        {error && (
          <div className="form-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>

          <div className="form-group">
            <label htmlFor="company-name-input">Company Name</label>

            <input
              id="company-name-input"
              type="text"
              placeholder="Enter company name (e.g. Acme Pvt Ltd)"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              required
              minLength={2}
            />
          </div>

          <div className="form-group">
            <label htmlFor="tenant-id-input">Tenant ID</label>

            <input
              id="tenant-id-input"
              type="text"
              placeholder="Enter unique tenant ID (e.g. acme_corp)"
              value={tenantId}
              onChange={(e) => setTenantId(e.target.value)}
              required
              minLength={3}
            />
            <small>Lowercase identifier stored in MongoDB (minimum 3 characters).</small>
          </div>

          <div className="form-group">
            <label htmlFor="company-status-select">Status</label>

            <select
              id="company-status-select"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>

          <div className="form-actions">

            <button
              type="button"
              className="cancel-btn"
              onClick={() => navigate("/super-admin/dashboard")}
              disabled={loading}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="submit-company-btn"
              disabled={loading}
            >
              {loading ? "Creating..." : "+ Create Company"}
            </button>

          </div>

        </form>

      </div>
    </div>
  );
}

export default AddCompany;
