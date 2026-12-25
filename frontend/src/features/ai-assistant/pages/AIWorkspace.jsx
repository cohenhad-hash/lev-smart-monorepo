import { useEffect, useMemo, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

const STORAGE_KEY = "lev-smart-ai-chats";

function readChats() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export default function AIWorkspace() {
  const [chats, setChats] = useState(readChats);
  const [activeChatId, setActiveChatId] = useState(() => readChats()[0]?.id || null);
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(chats));
  }, [chats]);

  const activeChat = useMemo(
    () => chats.find((chat) => chat.id === activeChatId) || null,
    [chats, activeChatId]
  );

  function createChat() {
    const chat = { id: globalThis.crypto?.randomUUID?.() || `chat-${Date.now()}`, title: "שיחה חדשה", updatedAt: Date.now(), messages: [] };
    setChats((current) => [chat, ...current]);
    setActiveChatId(chat.id);
    navigate("/ai/chat");
  }

  function updateMessages(messages) {
    if (!activeChatId) return;
    setChats((current) => current.map((chat) => {
      if (chat.id !== activeChatId) return chat;
      const firstUserMessage = messages.find((message) => message.role === "user")?.content || "";
      return {
        ...chat,
        messages,
        title: chat.title === "שיחה חדשה" && firstUserMessage
          ? (firstUserMessage.length >  30 ? `${firstUserMessage.slice(0, 30)}…` : firstUserMessage)
          : chat.title,
        updatedAt: Date.now(),
      };
    }).sort((a, b) => b.updatedAt - a.updatedAt));
  }

  function selectChat(chatId) {
    setActiveChatId(chatId);
    navigate("/ai/chat");
  }

  function deleteChat(event, chatId) {
    event.preventDefault();
    event.stopPropagation();
    setChats((current) => current.filter((chat) => chat.id !== chatId));
    if (activeChatId === chatId) {
      const next = chats.find((chat) => chat.id !== chatId);
      setActiveChatId(next?.id || null);
    }
  }

  const isChat = location.pathname.endsWith("/chat");
  const isExplain = location.pathname.endsWith("/explain");
  const isPreEvaluate = location.pathname.endsWith("/pre-evaluate");
  const isFeedback = location.pathname.includes("/feedback/");
  const sectionTitle = isChat
    ? "עוזר הלמידה שלך"
    : isExplain
      ? "הסבר משוב"
      : isPreEvaluate
        ? "הערכה מקדימה"
        : isFeedback
          ? "משוב מחולק"
          : "הערכת עבודות";

  return (
    <div className="ai-workspace" dir="ltr">
      <aside className="ai-sidebar" dir="rtl">
        <div className="ai-sidebar-brand">
          <span className="ai-sidebar-logo">✦</span>
          <div><strong>AI Study Assistant</strong><small>סביבת הלמידה החכמה שלך</small></div>
        </div>

        <button className="ai-new-chat-button" type="button" onClick={createChat}>＋ שיחה חדשה</button>

        <nav className="ai-sidebar-nav" aria-label="כלי עוזר ה-AI">
          <NavLink to="/ai/chat" className={({ isActive }) => `ai-sidebar-link ${isActive ? "active" : ""}`}>
            <span>◌</span> צ׳אט
          </NavLink>
          <NavLink to="/ai/evaluate" className={({ isActive }) => `ai-sidebar-link ${isActive ? "active" : ""}`}>
            <span>▤</span> הערכת עבודות
          </NavLink>
          <NavLink to="/ai/explain" className={({ isActive }) => `ai-sidebar-link ${isActive ? "active" : ""}`}>
            <span>✦</span> הסבר משוב
          </NavLink>
          <NavLink to="/ai/pre-evaluate" className={({ isActive }) => `ai-sidebar-link ${isActive ? "active" : ""}`}>
            <span>✎</span> הערכה מקדימה
          </NavLink>
          <NavLink to="/ai/feedback/demo" className={({ isActive }) => `ai-sidebar-link ${isActive ? "active" : ""}`}>
            <span>☰</span> משוב מחולק
          </NavLink>
        </nav>

        <div className="ai-history">
          <div className="ai-sidebar-section-title">היסטוריית שיחות</div>
          {chats.length === 0 ? (
            <p className="ai-history-empty">השיחות החדשות יופיעו כאן.</p>
          ) : (
            <div className="ai-history-list">
              {chats.map((chat) => (
                <button type="button" key={chat.id} onClick={() => selectChat(chat.id)}
                  className={`ai-history-item ${isChat && activeChatId === chat.id ? "active" : ""}`}>
                  <span className="ai-history-chat-icon">◌</span>
                  <span className="ai-history-title">{chat.title}</span>
                  <span className="ai-history-delete" role="button" tabIndex={0} aria-label="מחיקת שיחה"
                    onClick={(event) => deleteChat(event, chat.id)}
                    onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") deleteChat(event, chat.id); }}>×</span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="ai-sidebar-bottom">
          <span className="ai-sidebar-bottom-icon">⌂</span>
          <NavLink to="/">חזרה לדף הבית</NavLink>
        </div>
      </aside>

      <section className="ai-workspace-main" dir="rtl">
        <div className="ai-workspace-topline">
          <div><span className="ai-workspace-kicker">LEV SMART</span><strong>{sectionTitle}</strong></div>
          <span className="ai-workspace-status"><i /> AI זמין</span>
        </div>
        <div className="ai-workspace-content">
          <Outlet context={{ chats, activeChat, activeChatId, setActiveChatId, updateMessages, createChat }} />
        </div>
      </section>
    </div>
  );
}
