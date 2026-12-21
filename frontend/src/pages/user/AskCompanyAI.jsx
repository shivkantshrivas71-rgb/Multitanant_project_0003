import { useState } from "react";
import MainLayout from "../../components/layout/MainLayout";
import { useAuth } from "../../hooks/useAuth";
import { knowledgeService } from "../../services/knowledgeService";
import { ROUTES } from "../../routes/routeConfig";
import { extractErrorMessage } from "../../utils/helpers";

export default function AskCompanyAI() {
  const { user } = useAuth();
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  const navItems =
    user?.role === "company_admin"
      ? [
          { label: "Dashboard", path: ROUTES.COMPANY_ADMIN_DASHBOARD, icon: "📊" },
          { label: "Company Details & P/L", path: ROUTES.COMPANY_ADMIN_BUSINESS_DATA, icon: "💼" },
          { label: "Knowledge Base (RAG)", path: ROUTES.COMPANY_ADMIN_KNOWLEDGE, icon: "🧠" },
          { label: "Ask Company AI", path: ROUTES.USER_ASK_COMPANY_AI, icon: "✨" },
          { label: "Users", path: ROUTES.COMPANY_ADMIN_USERS, icon: "👥" },
        ]
      : [
          { label: "AI Chatbot", path: ROUTES.CHATBOT, icon: "💬" },
          { label: "Ask Company AI", path: ROUTES.USER_ASK_COMPANY_AI, icon: "✨" },
          { label: "Dashboard", path: ROUTES.USER_DASHBOARD, icon: "📊" },
        ];

  const handleSend = async (e) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || loading) return;

    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setQuestion("");
    setLoading(true);

    try {
      const res = await knowledgeService.ask(q);
      setMessages((prev) => [
        ...prev,
        { role: "bot", text: res.answer, sources: res.sources || [] },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "bot", text: extractErrorMessage(err, "Kuch galat ho gaya") },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <MainLayout
      title="Ask Company AI (RAG)"
      sidebarTitle="NEXA AI"
      navItems={navItems}
    >
      <div
        style={{
          background: "#fff",
          border: "1px solid #e2e8f0",
          borderRadius: 14,
          padding: 20,
          display: "flex",
          flexDirection: "column",
          gap: 14,
          minHeight: 480,
        }}
      >
        <div>
          <h2 style={{ margin: "0 0 4px", color: "#0f172a" }}>Ask CompanyBrain</h2>
          <p style={{ margin: 0, fontSize: 13, color: "#64748b" }}>
            Company ke monthly sales, profit/loss, business details aur uploaded documents ke bare me sawaal poochhein.
          </p>
        </div>

        <div
          style={{
            flex: 1,
            background: "#f8fafc",
            border: "1px solid #e2e8f0",
            borderRadius: 10,
            padding: 16,
            display: "flex",
            flexDirection: "column",
            gap: 10,
            overflowY: "auto",
            minHeight: 300,
          }}
        >
          {messages.length === 0 && (
            <div style={{ color: "#64748b", fontSize: 14 }}>
              Example: &quot;Is mahine ka sales aur profit/loss kitna raha?&quot; ya &quot;Company ke products kya hain?&quot;
            </div>
          )}
          {messages.map((m, i) => (
            <div
              key={i}
              style={{
                alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                maxWidth: "80%",
                padding: "10px 14px",
                borderRadius: 10,
                background: m.role === "user" ? "#2563eb" : "#ffffff",
                color: m.role === "user" ? "#ffffff" : "#0f172a",
                border: m.role === "user" ? "none" : "1px solid #e2e8f0",
                whiteSpace: "pre-wrap",
              }}
            >
              <div>{m.text}</div>
              {m.sources?.length > 0 && (
                <div style={{ marginTop: 6, fontSize: 11, color: "#64748b" }}>
                  Sources: {[...new Set(m.sources.map((s) => s.title))].join(", ")}
                </div>
              )}
            </div>
          ))}
          {loading && <div style={{ color: "#64748b", fontSize: 13 }}>Soch raha hoon...</div>}
        </div>

        <form onSubmit={handleSend} style={{ display: "flex", gap: 10 }}>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Company ke bare me kuch bhi puchho..."
            style={{
              flex: 1,
              padding: "11px 14px",
              borderRadius: 8,
              border: "1px solid #cbd5e1",
              fontSize: 14,
            }}
          />
          <button
            type="submit"
            disabled={loading}
            style={{
              padding: "11px 20px",
              borderRadius: 8,
              border: "none",
              background: "#2563eb",
              color: "#fff",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            Send
          </button>
        </form>
      </div>
    </MainLayout>
  );
}
