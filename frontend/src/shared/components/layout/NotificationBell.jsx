import { useEffect, useRef, useState } from "react";
import "./NotificationBell.css";

function formatRelativeOrDate(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("he-IL", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function NotificationBell({
  notifications = [],
  unreadCount = 0,
  onMarkAsRead,
  onMarkAllAsRead,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    function handleClickOutside(event) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target)
      ) {
        setIsOpen(false);
      }
    }
    if (isOpen) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [isOpen]);

  return (
    <div className="notification-bell-wrapper" ref={containerRef} dir="rtl">
      <button
        type="button"
        className="notification-bell-button"
        aria-label="התראות"
        aria-expanded={isOpen}
        aria-haspopup="true"
        onClick={() => setIsOpen((prev) => !prev)}
      >
        <svg
          className="notification-bell-icon"
          viewBox="0 0 24 24"
          width="20"
          height="20"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>

        {unreadCount > 0 && (
          <span className="notification-badge" aria-label={`${unreadCount} התראות שלא נקראו`}>
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {isOpen && (
        <div className="notification-dropdown" role="menu">
          <div className="notification-dropdown-header">
            <span className="notification-dropdown-title">התראות</span>
            {unreadCount > 0 && onMarkAllAsRead && (
              <button
                type="button"
                className="notification-mark-all"
                onClick={onMarkAllAsRead}
              >
                סמן הכל כנקרא
              </button>
            )}
          </div>

          <div className="notification-dropdown-body">
            {notifications.length === 0 ? (
              <div className="notification-empty">אין התראות חדשות</div>
            ) : (
              <ul className="notification-list">
                {notifications.map((notification) => (
                  <li
                    key={notification.id}
                    className={
                      notification.isRead
                        ? "notification-item read"
                        : "notification-item unread"
                    }
                    onClick={() => {
                      if (onMarkAsRead) {
                        onMarkAsRead(notification);
                      }
                      setIsOpen(false);
                    }}
                  >
                    <div className="notification-item-header">
                      <strong className="notification-item-title">
                        {notification.title}
                      </strong>
                      {!notification.isRead && (
                        <span className="notification-unread-dot" aria-hidden="true" />
                      )}
                    </div>
                    <p className="notification-item-message">
                      {notification.message}
                    </p>
                    <span className="notification-item-time">
                      {formatRelativeOrDate(notification.createdAt)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}