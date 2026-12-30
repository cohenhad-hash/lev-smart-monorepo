import { useEffect, useRef, useState } from "react";
import MessageBubble from "./MessageBubble.jsx";
import {
  createOrResumeSubmissionChat,
  sendSubmissionChatMessage,
} from "../services/submissionChatService.js";
import "./SubmissionChatDrawer.css";

const SUGGESTED_QUESTIONS = [
  "למה ירדו לי נקודות ואיפה הטעות המרכזית בעבודה שלי?",
  "מה כדאי לי לתקן לפני שאני מעלה גרסה מתוקנת?",
  "תסביר לי בפשטות את ההערה המרכזית במשוב",
];

function formatScore(value) {
  return Number.isInteger(value) ? value : Number(value).toFixed(1);
}

export default function SubmissionChatDrawer({
  viewState,
  onMinimize,
  onExpand,
  onClose,
  submissionId,
  submissionFilename,
  assignmentDescription,
  criteria,
  evaluation,
  revisionNumber,
  chatId,
  onChatIdChange,
  messages,
  onMessagesChange,
}) {
  const [input, setInput] = useState("");
  const [isInitializing, setIsInitializing] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");
  const [lastFailedMessage, setLastFailedMessage] = useState("");
  const syncedRevisionRef = useRef(0);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const isOpen = viewState === "open";
  const isMinimized = viewState === "minimized";

  async function ensureChatInitialized() {
    if (!submissionId || !evaluation) return null;
    if (chatId && syncedRevisionRef.current === revisionNumber) {
      return chatId;
    }

    setIsInitializing(true);
    setError("");
    try {
      const payloadCriteria = criteria.map(({ name, description, max_score }) => ({
        name: name.trim(),
        description: description.trim(),
        max_score: Number(max_score),
      }));
      const chat = await createOrResumeSubmissionChat({
        submissionId,
        context: {
          submission_filename: submissionFilename || null,
          assignment_description: assignmentDescription.trim(),
          criteria: payloadCriteria,
          evaluation,
        },
      });
      syncedRevisionRef.current = revisionNumber;
      onChatIdChange(chat.chat_id);
      if (Array.isArray(chat.messages) && chat.messages.length > 0 && messages.length === 0) {
        onMessagesChange(chat.messages);
      }
      return chat.chat_id;
    } catch (initError) {
      setError(initError?.message || "לא הצלחנו לפתוח צ'אט על העבודה כרגע.");
      return null;
    } finally {
      setIsInitializing(false);
    }
  }

  useEffect(() => {
    if (isOpen) {
      ensureChatInitialized();
      requestAnimationFrame(() => inputRef.current?.focus());
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, revisionNumber, submissionId]);

  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [isOpen, messages, isSending]);

  async function submitMessage(textToSend) {
    const cleaned = textToSend.trim();
    if (!cleaned || isSending || isInitializing) return;

    setError("");
    setLastFailedMessage("");

    const activeChatId = await ensureChatInitialized();
    if (!activeChatId) {
      setLastFailedMessage(cleaned);
      return;
    }

    const optimisticUserMsg = {
      id: `temp-user-${Date.now()}`,
      role: "user",
      content: cleaned,
      created_at: new Date().toISOString(),
    };
    const previousMessages = messages;
    onMessagesChange([...previousMessages, optimisticUserMsg]);
    setInput("");
    setIsSending(true);

    try {
      const response = await sendSubmissionChatMessage({
        chatId: activeChatId,
        message: cleaned,
      });
      onMessagesChange([
        ...previousMessages,
        response.user_message,
        response.assistant_message,
      ]);
    } catch (sendError) {
      onMessagesChange(previousMessages);
      setInput(cleaned);
      setLastFailedMessage(cleaned);
      setError(sendError?.message || "לא הצלחנו לקבל תשובה מה־AI כרגע. נסו שוב.");
    } finally {
      setIsSending(false);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }

  function handleFormSubmit(event) {
    event.preventDefault();
    submitMessage(input);
  }

  if (viewState === "closed") {
    return null;
  }

  if (isMinimized) {
    return (
      <button
        type="button"
        className="submission-chat-minimized"
        onClick={onExpand}
        aria-label="הרחבת צ'אט על העבודה"
      >
        <span aria-hidden="true">✦</span>
        <span>צ׳אט על העבודה</span>
        {messages.length > 0 && (
          <span className="submission-chat-count">{messages.length}</span>
        )}
      </button>
    );
  }

  return (
    <aside
      className="submission-chat-drawer"
      role="dialog"
      aria-label="צ'אט על העבודה שהוגשה"
    >
      <header className="submission-chat-header">
        <div className="submission-chat-title">
          <span className="submission-chat-avatar" aria-hidden="true">✦</span>
          <div>
            <strong>צ׳אט על העבודה שלי</strong>
            <span>
              {submissionFilename ? (
                <bdi dir="ltr">{submissionFilename}</bdi>
              ) : (
                "שאלות ממוקדות על העבודה והמשוב"
              )}
            </span>
          </div>
        </div>
        <div className="submission-chat-controls">
          <button
            type="button"
            className="submission-chat-icon-btn"
            onClick={onMinimize}
            title="מזעור הצ'אט"
            aria-label="מזעור הצ'אט"
          >
            –
          </button>
          <button
            type="button"
            className="submission-chat-icon-btn"
            onClick={onClose}
            title="סגירת הצ'אט"
            aria-label="סגירת הצ'אט"
          >
            ×
          </button>
        </div>
      </header>

      <div className="submission-chat-context-bar">
        <span className="submission-chat-context-pill">
          {isInitializing ? "טוענים הקשר..." : "הקשר העבודה טעון"}
        </span>
        <span>
          ציון נוכחי:{" "}
          <strong>
            {formatScore(evaluation.total_score)} / {formatScore(evaluation.max_score)}
          </strong>
        </span>
      </div>

      <div className="submission-chat-messages" aria-live="polite">
        {messages.length === 0 ? (
          <div className="submission-chat-empty">
            <h3>יש לך שאלה על העבודה או המשוב?</h3>
            <p>
              ההקשר המלא של המטלה, העבודה והמשוב כבר טעון. אפשר לשאול כל שאלה
              בלי להסביר מחדש.
            </p>
            <div className="submission-chat-suggestions">
              {SUGGESTED_QUESTIONS.map((question) => (
                <button
                  key={question}
                  type="button"
                  className="submission-chat-chip"
                  onClick={() => submitMessage(question)}
                  disabled={isSending || isInitializing}
                >
                  <span>{question}</span>
                  <span aria-hidden="true">←</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="message-list">
            {messages.map((msg, index) => (
              <MessageBubble
                key={msg.id || `${msg.role}-${index}`}
                role={msg.role}
                content={msg.content}
              />
            ))}
          </div>
        )}

        {isSending && (
          <div className="typing-indicator">
            <span className="typing-avatar">✦</span>
            <span>LEV AI בודק את העבודה שלך</span>
            <i />
            <i />
            <i />
          </div>
        )}

        {error && (
          <div className="submission-chat-error" role="alert">
            <span>{error}</span>
            <button
              type="button"
              className="submission-chat-retry"
              onClick={() =>
                lastFailedMessage
                  ? submitMessage(lastFailedMessage)
                  : ensureChatInitialized()
              }
              disabled={isSending || isInitializing}
            >
              נסי שוב
            </button>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form className="submission-chat-composer" onSubmit={handleFormSubmit}>
        <label className="sr-only" htmlFor="submission-chat-input">
          כתיבת שאלה על העבודה
        </label>
        <textarea
          id="submission-chat-input"
          ref={inputRef}
          className="submission-chat-textarea"
          dir="auto"
          rows={2}
          maxLength={4000}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              submitMessage(input);
            }
          }}
          placeholder="שאלי שאלה על העבודה, הציון או המשוב..."
          disabled={isSending || isInitializing}
        />
        <div className="submission-chat-composer-bar">
          <span className="submission-chat-note">
            הצ׳אט מיועד להבנת המשוב בלבד ואינו משנה את הציון.
          </span>
          <button
            type="submit"
            className="submission-chat-send"
            disabled={!input.trim() || isSending || isInitializing}
          >
            {isSending ? "שולח..." : "שליחה ↑"}
          </button>
        </div>
      </form>
    </aside>
  );
}
