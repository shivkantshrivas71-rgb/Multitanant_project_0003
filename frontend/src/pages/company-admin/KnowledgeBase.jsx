import { useEffect, useState } from "react";
import { knowledgeService } from "../../services/knowledgeService";
import { extractErrorMessage } from "../../utils/helpers";

// Admin hamesha access rakhta hai; company users/employees/managers ke liye checkboxes
const ROLE_OPTIONS = ["user", "employee", "manager"];

export default function KnowledgeBase() {
  const [docs, setDocs] = useState([]);
  const [title, setTitle] = useState("");
  const [file, setFile] = useState(null);
  const [roles, setRoles] = useState(["user", "employee"]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const list = await knowledgeService.list();
      setDocs(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(extractErrorMessage(err, "Documents load nahi ho sake."));
    }
  };

  useEffect(() => {
    load();
  }, []);

  // Jab tak koi doc "processing" hai, list auto-refresh karo
  useEffect(() => {
    if (!docs.some((d) => d.status === "processing")) return;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [docs]);

  const toggleRole = (role) =>
    setRoles((prev) =>
      prev.includes(role) ? prev.filter((r) => r !== role) : [...prev, role]
    );

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file || !title.trim()) {
      setError("Title aur file dono select karein.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("title", title.trim());
    formData.append("allowed_roles", roles.join(",") || "user");

    try {
      setLoading(true);
      setError("");
      await knowledgeService.upload(formData);
      setTitle("");
      setFile(null);
      await load();
    } catch (err) {
      setError(extractErrorMessage(err, "Upload fail hua"));
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Ye document delete karna hai?")) return;
    try {
      await knowledgeService.remove(id);
      await load();
    } catch (err) {
      setError(extractErrorMessage(err, "Delete fail hua"));
    }
  };

  const cardStyle = {
    background: "#fff",
    border: "1px solid #e2e8f0",
    borderRadius: 14,
    padding: 22,
    boxShadow: "0 2px 10px rgba(15,23,42,0.04)",
  };

  return (
    <div style={{ padding: 24, display: "grid", gap: 20 }}>
      <div>
        <h2 style={{ margin: "0 0 6px", color: "#0f172a" }}>
          CompanyBrain — Knowledge Base (MongoDB RAG)
        </h2>
        <p style={{ margin: 0, color: "#64748b", fontSize: 14 }}>
          Company ke PDF, DOCX, TXT, MD, CSV ya JSON documents upload karein. Chunks aur embeddings MongoDB me save honge.
        </p>
      </div>

      <form onSubmit={handleUpload} style={cardStyle}>
        <div style={{ display: "grid", gap: 12 }}>
          <input
            type="text"
            placeholder="Document title (e.g. Sales Report Dec 2026)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            style={{ padding: "10px 12px", border: "1px solid #cbd5e1", borderRadius: 8 }}
          />

          <input
            type="file"
            accept=".pdf,.docx,.txt,.md,.csv,.json"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />

          <div style={{ display: "flex", gap: 16, flexWrap: "wrap", alignItems: "center", fontSize: 14 }}>
            <span style={{ fontWeight: 600 }}>Kaun dekh sakta hai:</span>
            <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <input type="checkbox" checked disabled /> Company Admin (hamesha)
            </label>
            {ROLE_OPTIONS.map((role) => (
              <label key={role} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <input
                  type="checkbox"
                  checked={roles.includes(role)}
                  onChange={() => toggleRole(role)}
                />
                {role}
              </label>
            ))}
          </div>

          {error && <div className="alert alert-error">{error}</div>}

          <div>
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
              {loading ? "Uploading & Indexing..." : "Upload to Knowledge Base"}
            </button>
          </div>
        </div>
      </form>

      <div style={{ ...cardStyle, overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
          <thead>
            <tr style={{ borderBottom: "1px solid #e2e8f0", color: "#64748b", fontSize: 12 }}>
              <th style={{ padding: "10px 12px" }}>TITLE</th>
              <th style={{ padding: "10px 12px" }}>FILE</th>
              <th style={{ padding: "10px 12px" }}>ACCESS</th>
              <th style={{ padding: "10px 12px" }}>CHUNKS</th>
              <th style={{ padding: "10px 12px" }}>STATUS</th>
              <th style={{ padding: "10px 12px" }}>ACTION</th>
            </tr>
          </thead>
          <tbody>
            {docs.map((doc) => (
              <tr key={doc.id} style={{ borderBottom: "1px solid #f1f5f9", fontSize: 14 }}>
                <td style={{ padding: 12, fontWeight: 600 }}>{doc.title}</td>
                <td style={{ padding: 12 }}>{doc.file_name}</td>
                <td style={{ padding: 12 }}>{(doc.allowed_roles || []).join(", ")}</td>
                <td style={{ padding: 12 }}>{doc.chunk_count ?? 0}</td>
                <td style={{ padding: 12 }}>
                  <span
                    style={{
                      padding: "4px 10px",
                      borderRadius: 999,
                      fontSize: 12,
                      fontWeight: 600,
                      background:
                        doc.status === "ready"
                          ? "#dcfce7"
                          : doc.status === "failed"
                            ? "#fee2e2"
                            : "#fef3c7",
                      color:
                        doc.status === "ready"
                          ? "#15803d"
                          : doc.status === "failed"
                            ? "#b91c1c"
                            : "#b45309",
                    }}
                  >
                    {doc.status}
                  </span>
                  {doc.error_message && (
                    <div style={{ fontSize: 11, color: "#b91c1c", marginTop: 4 }}>
                      {doc.error_message}
                    </div>
                  )}
                </td>
                <td style={{ padding: 12 }}>
                  <button
                    type="button"
                    onClick={() => handleDelete(doc.id)}
                    style={{
                      padding: "6px 12px",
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
            ))}
            {docs.length === 0 && (
              <tr>
                <td colSpan="6" style={{ padding: 24, textAlign: "center", color: "#64748b" }}>
                  Koi document nahi hai
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
