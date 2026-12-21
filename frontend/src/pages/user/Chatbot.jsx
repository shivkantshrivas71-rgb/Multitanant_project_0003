import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "../../hooks/useAuth";
import {
  deleteConversationApi,
  getConversationMessagesApi,
  getConversationsApi,
  sendChatMessageApi,
} from "../../services/aiChatService";
import { extractErrorMessage } from "../../utils/helpers";
import "./Chatbot.css";

const SUGGESTIONS = [
  { icon: "💡", text: "Explain artificial intelligence in simple words" },
  { icon: "✍️", text: "Write a professional leave application email" },
  { icon: "📊", text: "Help me plan my monthly budget" },
  { icon: "🐍", text: "Python me list aur tuple me kya fark hai?" },
];

// **bold** aur `code` ko render karo (bina dangerouslySetInnerHTML ke, safe)
function renderInline(text, keyPrefix) {
  const parts = text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g);
  return parts.map((part, i) => {
    const key = `${keyPrefix}-${i}`;
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) {
      return <strong key={key}>{part.slice(2, -2)}</strong>;
    }
    if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) {
      return <code key={key} className="cb-inline-code">{part.slice(1, -1)}</code>;
    }
    return <span key={key}>{part}</span>;
  });
}

// Gemini ka markdown reply (headings, bullets, code blocks) saaf dikhane ke liye
function MessageContent({ text }) {
  const segments = String(text || "").split("```");
  return segments.map((segment, index) => {
    if (index % 2 === 1) {
      const code = segment.replace(/^[\w+-]*\n/, "").replace(/\n$/, "");
      return (
        <pre key={index} className="cb-code">
          <code>{code}</code>
        </pre>
      );
    }
    const lines = segment.split("\n");
    return (
      <div key={index} className="cb-text">
        {lines.map((line, li) => {
          const key = `${index}-${li}`;
          const heading = line.match(/^\s*#{1,6}\s+(.*)$/);
          const bullet = line.match(/^(\s*)[*-]\s+(.*)$/);
          const numbered = line.match(/^(\s*)(\d+)\.\s+(.*)$/);
          if (heading) {
            return <p key={key} className="cb-heading">{renderInline(heading[1], key)}</p>;
          }
          if (bullet) {
            return (
              <p key={key} className="cb-bullet" style={{ paddingLeft: 16 + bullet[1].length * 6 }}>
                <span className="cb-bullet-dot">•</span>
                {renderInline(bullet[2], key)}
              </p>
            );
          }
          if (numbered) {
            return (
              <p key={key} className="cb-bullet" style={{ paddingLeft: 16 + numbered[1].length * 6 }}>
                <span className="cb-bullet-dot">{numbered[2]}.</span>
                {renderInline(numbered[3], key)}
              </p>
            );
          }
          if (!line.trim()) return <div key={key} className="cb-gap" />;
          return <p key={key}>{renderInline(line, key)}</p>;
        })}
      </div>
    );
  });
}

function formatTime(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function formatDate(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  const today = new Date();
  const diffDays = Math.floor((today.setHours(0, 0, 0, 0) - new Date(iso).setHours(0, 0, 0, 0)) / 86400000);
  if (diffDays === 0) return formatTime(iso);
  if (diffDays === 1) return "Yesterday";
  if (diffDays < 7) return `${diffDays} days ago`;
  return date.toLocaleDateString([], { day: "numeric", month: "short" });
}

export default function Chatbot() {
  const { user, logout } = useAuth();

  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [error, setError] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [copiedId, setCopiedId] = useState(null);

  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  const userName = user?.full_name || user?.name || "User";
  const initial = userName.charAt(0).toUpperCase();
  const activeConversation = conversations.find((c) => c.id === activeId);

  const loadConversations = useCallback(async () => {
    try {
      const data = await getConversationsApi();
      setConversations(data?.conversations || []);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load chat history."));
    } finally {
      setIsLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  // Naya message aane par neeche scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  // Textarea apne aap badi ho
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  const openConversation = async (id) => {
    setSidebarOpen(false);
    if (id === activeId || isSending) return;
    setActiveId(id);
    setMessages([]);
    setError("");
    setIsLoadingMessages(true);
    try {
      const data = await getConversationMessagesApi(id);
      setMessages(data?.messages || []);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load this conversation."));
    } finally {
      setIsLoadingMessages(false);
    }
  };

  const startNewChat = () => {
    if (isSending) return;
    setActiveId(null);
    setMessages([]);
    setError("");
    setInput("");
    setSidebarOpen(false);
    textareaRef.current?.focus();
  };

  const sendMessage = async (rawText) => {
    const text = (rawText ?? input).trim();
    if (!text || isSending) return;

    setError("");
    const tempId = `temp-${Date.now()}`;
    const tempMessage = { id: tempId, role: "user", content: text, created_at: new Date().toISOString() };
    setMessages((prev) => [...prev, tempMessage]);
    setInput("");
    setIsSending(true);

    try {
      const data = await sendChatMessageApi({
        message: text,
        conversation_id: activeId || undefined,
      });

      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempId),
        data?.user_message || tempMessage,
        data?.reply,
      ].filter(Boolean));

      if (!activeId && data?.conversation_id) setActiveId(data.conversation_id);

      setConversations((prev) => {
        const existing = prev.find((c) => c.id === data?.conversation_id);
        const others = prev.filter((c) => c.id !== data?.conversation_id);
        return [
          {
            ...(existing || {}),
            id: data?.conversation_id,
            title: existing?.title || data?.conversation_title || text,
            last_message: data?.reply?.content?.slice(0, 120) || "",
            updated_at: data?.reply?.created_at || new Date().toISOString(),
          },
          ...others,
        ];
      });
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setInput(text);
      setError(extractErrorMessage(err, "AI could not reply. Please try again."));
    } finally {
      setIsSending(false);
      textareaRef.current?.focus();
    }
  };

  const removeConversation = async (event, id) => {
    event.stopPropagation();
    if (!window.confirm("Delete this conversation?")) return;
    try {
      await deleteConversationApi(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (id === activeId) {
        setActiveId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Could not delete conversation."));
    }
  };

  const copyMessage = async (message) => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopiedId(message.id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      /* clipboard blocked */
    }
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="cb">
      {/* SIDEBAR */}
      <aside className={`cb-sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="cb-brand">
          <span className="cb-logo">✦</span>
          NEXA AI
        </div>

        <button type="button" className="cb-new" onClick={startNewChat} disabled={isSending}>
          <span>＋</span> New Chat
        </button>

        <p className="cb-section">Recent Chats</p>

        <div className="cb-list">
          {isLoadingList ? (
            [1, 2, 3].map((n) => <div key={n} className="cb-item-skeleton" />)
          ) : conversations.length === 0 ? (
            <p className="cb-empty-list">No chats yet. Start a new conversation!</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                role="button"
                tabIndex={0}
                className={`cb-item ${c.id === activeId ? "active" : ""}`}
                onClick={() => openConversation(c.id)}
                onKeyDown={(e) => e.key === "Enter" && openConversation(c.id)}
              >
                <span className="cb-item-icon">💬</span>
                <span className="cb-item-body">
                  <span className="cb-item-title">{c.title}</span>
                  <span className="cb-item-time">{formatDate(c.updated_at)}</span>
                </span>
                <button
                  type="button"
                  className="cb-item-delete"
                  onClick={(e) => removeConversation(e, c.id)}
                  title="Delete conversation"
                >
                  🗑
                </button>
              </div>
            ))
          )}
        </div>

        <div className="cb-user">
          <div className="cb-user-avatar">{initial}</div>
          <div className="cb-user-info">
            <span>{userName}</span>
            <small>{user?.email}</small>
          </div>
          <button type="button" className="cb-logout" onClick={logout} title="Logout">
            ⏻
          </button>
        </div>
      </aside>

      {sidebarOpen && <div className="cb-overlay" onClick={() => setSidebarOpen(false)} />}

      {/* MAIN CHAT */}
      <main className="cb-main">
        <header className="cb-header">
          <button type="button" className="cb-menu" onClick={() => setSidebarOpen(true)}>☰</button>
          <div className="cb-header-info">
            <h1>{activeConversation?.title || "New Chat"}</h1>
            <p><span className="cb-dot" /> AI Assistant · Online</p>
          </div>
        </header>

        <section className="cb-messages">
          {isLoadingMessages ? (
            <div className="cb-center"><div className="cb-spinner" /></div>
          ) : messages.length === 0 && !isSending ? (
            <div className="cb-welcome">
              <div className="cb-welcome-logo">✦</div>
              <h2>Hello, {userName.split(" ")[0]} 👋</h2>
              <p>How can I help you today?</p>
              <div className="cb-suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s.text} type="button" className="cb-suggestion" onClick={() => sendMessage(s.text)}>
                    <span className="cb-suggestion-icon">{s.icon}</span>
                    {s.text}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="cb-thread">
              {messages.map((m) => (
                <div key={m.id} className={`cb-msg ${m.role === "user" ? "user" : "bot"}`}>
                  <div className="cb-msg-avatar">{m.role === "user" ? initial : "✦"}</div>
                  <div className="cb-bubble">
                    {m.role === "user" ? (
                      <p className="cb-plain">{m.content}</p>
                    ) : (
                      <MessageContent text={m.content} />
                    )}
                    <div className="cb-meta">
                      <span>{formatTime(m.created_at)}</span>
                      {m.role !== "user" && (
                        <button type="button" className="cb-copy" onClick={() => copyMessage(m)}>
                          {copiedId === m.id ? "✓ Copied" : "Copy"}
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}

              {isSending && (
                <div className="cb-msg bot">
                  <div className="cb-msg-avatar">✦</div>
                  <div className="cb-bubble cb-typing">
                    <span /><span /><span />
                  </div>
                </div>
              )}
            </div>
          )}
          <div ref={bottomRef} />
        </section>

        {error && (
          <div className="cb-error" role="alert">
            <span>⚠️ {error}</span>
            <button type="button" onClick={() => setError("")}>✕</button>
          </div>
        )}

        <form
          className="cb-input"
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
        >
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type your message... (Shift + Enter for new line)"
            maxLength={4000}
            disabled={isSending}
          />
          <button type="submit" className="cb-send" disabled={!input.trim() || isSending} title="Send">
            {isSending ? <span className="cb-send-spinner" /> : "➤"}
          </button>
        </form>
        <p className="cb-disclaimer">AI can make mistakes. Please verify important information.</p>
      </main>
    </div>
  );
}