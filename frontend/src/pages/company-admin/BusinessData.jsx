import { useCallback, useEffect, useState } from "react";
import {
  deleteMonthlyRecordApi,
  getBusinessDataApi,
  saveBusinessProfileApi,
  saveMonthlyRecordApi,
} from "../../services/knowledgeService";
import { extractErrorMessage } from "../../utils/helpers";

function formatMoney(value) {
  return `₹${Number(value || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export default function BusinessData() {
  const [companyName, setCompanyName] = useState("");
  const [summary, setSummary] = useState({
    total_sales: 0,
    total_expenses: 0,
    net_profit_loss: 0,
    outcome: "Break-even",
    profit_margin_percent: 0,
  });
  const [records, setRecords] = useState([]);
  const [profile, setProfile] = useState({
    business_name: "",
    industry: "",
    owner_name: "",
    contact_phone: "",
    contact_email: "",
    address: "",
    products_services: "",
    important_notes: "",
  });

  const [month, setMonth] = useState(() => {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  });
  const [sales, setSales] = useState("");
  const [expenses, setExpenses] = useState("");
  const [topProduct, setTopProduct] = useState("");
  const [recordNotes, setRecordNotes] = useState("");

  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingRecord, setSavingRecord] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getBusinessDataApi();
      setCompanyName(data?.company_name || "");
      if (data?.profile) setProfile(data.profile);
      if (data?.summary) setSummary(data.summary);
      setRecords(Array.isArray(data?.records) ? data.records : []);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load company business data."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSavingProfile(true);
    try {
      const res = await saveBusinessProfileApi(profile);
      setSuccess(res?.message || "Company business details saved!");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to save company details."));
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSaveRecord = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");

    const parsedSales = Number(sales);
    const parsedExpenses = Number(expenses);
    if (!month.trim() || !Number.isFinite(parsedSales) || !Number.isFinite(parsedExpenses)) {
      setError("Please enter valid month, sales, and expenses.");
      return;
    }

    setSavingRecord(true);
    try {
      const res = await saveMonthlyRecordApi({
        month: month.trim(),
        sales: parsedSales,
        expenses: parsedExpenses,
        top_product: topProduct.trim(),
        important_notes: recordNotes.trim(),
      });
      setSuccess(res?.message || "Monthly business record saved!");
      setSales("");
      setExpenses("");
      setTopProduct("");
      setRecordNotes("");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to save monthly record."));
    } finally {
      setSavingRecord(false);
    }
  };

  const handleDeleteRecord = async (id) => {
    setError("");
    setSuccess("");
    try {
      const res = await deleteMonthlyRecordApi(id);
      setSuccess(res?.message || "Record deleted.");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to delete record."));
    }
  };

  const previewSales = Number(sales || 0);
  const previewExpenses = Number(expenses || 0);
  const previewDiff = previewSales - previewExpenses;

  const cardStyle = {
    background: "#fff",
    border: "1px solid #e2e8f0",
    borderRadius: 14,
    padding: 22,
    boxShadow: "0 2px 10px rgba(15,23,42,0.04)",
  };

  const inputStyle = {
    width: "100%",
    padding: "10px 12px",
    border: "1px solid #cbd5e1",
    borderRadius: 8,
    fontSize: 14,
    marginTop: 5,
  };

  return (
    <div style={{ padding: 24, display: "grid", gap: 20 }}>
      <div>
        <h2 style={{ margin: "0 0 6px", color: "#0f172a" }}>
          {companyName ? `${companyName} — Business Details & Monthly P/L` : "Company Business Details & Monthly P/L"}
        </h2>
        <p style={{ margin: 0, color: "#64748b", fontSize: 14 }}>
          Yahan aap company ki details, har mahine ka sales, kharch (expenses), profit/loss aur important notes save kar sakte hain. Ye data automatically MongoDB &amp; AI RAG me sync hota hai.
        </p>
      </div>

      {success && <div className="alert alert-success" role="status">{success}</div>}
      {error && <div className="alert alert-error" role="alert">{error}</div>}

      {/* Summary KPIs */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 14 }}>
        <div style={cardStyle}>
          <small style={{ color: "#64748b" }}>Total Sales</small>
          <div style={{ fontSize: 22, fontWeight: 700, color: "#1d4ed8", marginTop: 4 }}>
            {loading ? "..." : formatMoney(summary.total_sales)}
          </div>
        </div>
        <div style={cardStyle}>
          <small style={{ color: "#64748b" }}>Total Expenses</small>
          <div style={{ fontSize: 22, fontWeight: 700, color: "#b45309", marginTop: 4 }}>
            {loading ? "..." : formatMoney(summary.total_expenses)}
          </div>
        </div>
        <div style={cardStyle}>
          <small style={{ color: "#64748b" }}>Net {summary.outcome}</small>
          <div
            style={{
              fontSize: 22,
              fontWeight: 700,
              color: summary.net_profit_loss >= 0 ? "#15803d" : "#b91c1c",
              marginTop: 4,
            }}
          >
            {loading ? "..." : formatMoney(summary.net_profit_loss)}
          </div>
        </div>
        <div style={cardStyle}>
          <small style={{ color: "#64748b" }}>Profit Margin</small>
          <div style={{ fontSize: 22, fontWeight: 700, color: "#0f172a", marginTop: 4 }}>
            {loading ? "..." : `${summary.profit_margin_percent ?? 0}%`}
          </div>
        </div>
      </div>

      {/* Forms Grid */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: 20 }}>
        {/* Company Business Details Form */}
        <form onSubmit={handleSaveProfile} style={cardStyle}>
          <h3 style={{ margin: "0 0 14px", color: "#0f172a" }}>Company Details &amp; Important Info</h3>

          <div style={{ display: "grid", gap: 12 }}>
            <div>
              <label style={{ fontSize: 13, fontWeight: 600 }}>Business / Company Name</label>
              <input
                type="text"
                style={inputStyle}
                value={profile.business_name}
                onChange={(e) => setProfile((p) => ({ ...p, business_name: e.target.value }))}
                placeholder="e.g. Hitachi Electronics India"
              />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <div>
                <label style={{ fontSize: 13, fontWeight: 600 }}>Industry / Business Type</label>
                <input
                  type="text"
                  style={inputStyle}
                  value={profile.industry}
                  onChange={(e) => setProfile((p) => ({ ...p, industry: e.target.value }))}
                  placeholder="e.g. Retail / Software"
                />
              </div>
              <div>
                <label style={{ fontSize: 13, fontWeight: 600 }}>Owner / Manager Name</label>
                <input
                  type="text"
                  style={inputStyle}
                  value={profile.owner_name}
                  onChange={(e) => setProfile((p) => ({ ...p, owner_name: e.target.value }))}
                  placeholder="Owner name"
                />
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <div>
                <label style={{ fontSize: 13, fontWeight: 600 }}>Contact Phone</label>
                <input
                  type="text"
                  style={inputStyle}
                  value={profile.contact_phone}
                  onChange={(e) => setProfile((p) => ({ ...p, contact_phone: e.target.value }))}
                  placeholder="+91 ..."
                />
              </div>
              <div>
                <label style={{ fontSize: 13, fontWeight: 600 }}>Contact Email</label>
                <input
                  type="email"
                  style={inputStyle}
                  value={profile.contact_email}
                  onChange={(e) => setProfile((p) => ({ ...p, contact_email: e.target.value }))}
                  placeholder="info@company.com"
                />
              </div>
            </div>

            <div>
              <label style={{ fontSize: 13, fontWeight: 600 }}>Business Address</label>
              <input
                type="text"
                style={inputStyle}
                value={profile.address}
                onChange={(e) => setProfile((p) => ({ ...p, address: e.target.value }))}
                placeholder="City, State"
              />
            </div>

            <div>
              <label style={{ fontSize: 13, fontWeight: 600 }}>Products &amp; Services</label>
              <textarea
                rows={2}
                style={inputStyle}
                value={profile.products_services}
                onChange={(e) => setProfile((p) => ({ ...p, products_services: e.target.value }))}
                placeholder="Main products, services, pricing..."
              />
            </div>

            <div>
              <label style={{ fontSize: 13, fontWeight: 600 }}>Important Company Notes / Policies</label>
              <textarea
                rows={3}
                style={inputStyle}
                value={profile.important_notes}
                onChange={(e) => setProfile((p) => ({ ...p, important_notes: e.target.value }))}
                placeholder="Working hours, return rules, targets, important business details..."
              />
            </div>

            <button
              type="submit"
              disabled={savingProfile}
              style={{
                padding: "11px 16px",
                borderRadius: 8,
                border: "none",
                background: "#2563eb",
                color: "#fff",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              {savingProfile ? "Saving..." : "Save Company Details & Sync AI"}
            </button>
          </div>
        </form>

        {/* Monthly Sales / Expense / Profit-Loss Form */}
        <form onSubmit={handleSaveRecord} style={cardStyle}>
          <h3 style={{ margin: "0 0 14px", color: "#0f172a" }}>Add Monthly Sales &amp; Profit/Loss</h3>

          <div style={{ display: "grid", gap: 12 }}>
            <div>
              <label style={{ fontSize: 13, fontWeight: 600 }}>Month</label>
              <input
                type="month"
                style={inputStyle}
                value={month}
                onChange={(e) => setMonth(e.target.value)}
                required
              />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <div>
                <label style={{ fontSize: 13, fontWeight: 600 }}>Monthly Sales (₹)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  style={inputStyle}
                  value={sales}
                  onChange={(e) => setSales(e.target.value)}
                  placeholder="e.g. 250000"
                  required
                />
              </div>
              <div>
                <label style={{ fontSize: 13, fontWeight: 600 }}>Monthly Expenses (₹)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  style={inputStyle}
                  value={expenses}
                  onChange={(e) => setExpenses(e.target.value)}
                  placeholder="e.g. 175000"
                  required
                />
              </div>
            </div>

            {(sales !== "" || expenses !== "") && (
              <div
                style={{
                  padding: "10px 12px",
                  borderRadius: 8,
                  background: previewDiff >= 0 ? "#dcfce7" : "#fee2e2",
                  color: previewDiff >= 0 ? "#166534" : "#b91c1c",
                  fontSize: 13,
                  fontWeight: 600,
                }}
              >
                Estimated {previewDiff >= 0 ? "Profit" : "Loss"}: {formatMoney(previewDiff)}
              </div>
            )}

            <div>
              <label style={{ fontSize: 13, fontWeight: 600 }}>Top Selling Product / Category</label>
              <input
                type="text"
                style={inputStyle}
                value={topProduct}
                onChange={(e) => setTopProduct(e.target.value)}
                placeholder="e.g. Smart AC / Annual Plans"
              />
            </div>

            <div>
              <label style={{ fontSize: 13, fontWeight: 600 }}>Important Highlights / Remarks</label>
              <textarea
                rows={3}
                style={inputStyle}
                value={recordNotes}
                onChange={(e) => setRecordNotes(e.target.value)}
                placeholder="Major expenses, pending dues, festival boost, loss reason..."
              />
            </div>

            <button
              type="submit"
              disabled={savingRecord}
              style={{
                padding: "11px 16px",
                borderRadius: 8,
                border: "none",
                background: "#0f766e",
                color: "#fff",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              {savingRecord ? "Saving..." : "+ Save Month Record & Sync AI"}
            </button>
          </div>
        </form>
      </div>

      {/* Monthly Records Table */}
      <div style={{ ...cardStyle, overflowX: "auto" }}>
        <h3 style={{ margin: "0 0 14px", color: "#0f172a" }}>
          Monthly Sales, Expenses &amp; Profit/Loss History ({records.length})
        </h3>
        {records.length === 0 ? (
          <p style={{ color: "#64748b", margin: 0 }}>
            Abhi tak koi monthly record add nahi hua hai. Upar se apna pehla mahina add karein.
          </p>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
            <thead>
              <tr style={{ borderBottom: "1px solid #e2e8f0", color: "#64748b", fontSize: 12 }}>
                <th style={{ padding: "10px 12px" }}>MONTH</th>
                <th style={{ padding: "10px 12px" }}>SALES</th>
                <th style={{ padding: "10px 12px" }}>EXPENSES</th>
                <th style={{ padding: "10px 12px" }}>PROFIT / LOSS</th>
                <th style={{ padding: "10px 12px" }}>TOP PRODUCT</th>
                <th style={{ padding: "10px 12px" }}>NOTES</th>
                <th style={{ padding: "10px 12px" }}>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {records.map((rec) => {
                const isProfit = rec.profit_loss >= 0;
                return (
                  <tr key={rec.id} style={{ borderBottom: "1px solid #f1f5f9", fontSize: 14 }}>
                    <td style={{ padding: 12, fontWeight: 600 }}>{rec.month}</td>
                    <td style={{ padding: 12 }}>{formatMoney(rec.sales)}</td>
                    <td style={{ padding: 12 }}>{formatMoney(rec.expenses)}</td>
                    <td style={{ padding: 12 }}>
                      <span
                        style={{
                          padding: "4px 10px",
                          borderRadius: 999,
                          background: isProfit ? "#dcfce7" : "#fee2e2",
                          color: isProfit ? "#15803d" : "#b91c1c",
                          fontWeight: 600,
                          fontSize: 12,
                        }}
                      >
                        {rec.outcome}: {formatMoney(rec.profit_loss)}
                      </span>
                    </td>
                    <td style={{ padding: 12 }}>{rec.top_product || "--"}</td>
                    <td style={{ padding: 12, color: "#475569" }}>{rec.important_notes || "--"}</td>
                    <td style={{ padding: 12 }}>
                      <button
                        type="button"
                        onClick={() => handleDeleteRecord(rec.id)}
                        style={{
                          padding: "6px 10px",
                          borderRadius: 6,
                          border: "1px solid #fecaca",
                          background: "#fef2f2",
                          color: "#b91c1c",
                          cursor: "pointer",
                          fontSize: 12,
                          fontWeight: 600,
                        }}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
