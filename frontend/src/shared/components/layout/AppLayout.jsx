import { useCallback, useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import NotificationBell from "./NotificationBell";
import {
  fetchNotifications,
  markAllNotificationsAsRead,
  markNotificationAsRead,
} from "./notificationsApi";

export default function AppLayout({ children, accessToken }) {
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = useCallback(async () => {
    if (!accessToken) {
      setNotifications([]);
      setUnreadCount(0);
      return;
    }
    try {
      const data = await fetchNotifications(accessToken);
      setNotifications(data.notifications ?? []);
      setUnreadCount(data.unreadCount ?? 0);
    } catch {
      // שגיאת רשת לא תפיל את ה-UI של האתר
    }
  }, [accessToken]);

  useEffect(() => {
    loadNotifications();
    if (!accessToken) return;

    const intervalId = setInterval(loadNotifications, 30000);
    return () => clearInterval(intervalId);
  }, [loadNotifications, accessToken]);

  const handleMarkAsRead = async (notification) => {
    if (!notification.isRead) {
      setNotifications((prev) =>
        prev.map((item) =>
          item.id === notification.id ? { ...item, isRead: true } : item
        )
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));

      if (accessToken) {
        try {
          await markNotificationAsRead(notification.id, accessToken);
        } catch {
          loadNotifications();
        }
      }
    }

    if (notification.type === "new_grade") {
      navigate("/student-grades", {
        state: {
          assignmentId: notification.relatedAssignmentId,
          courseId: notification.relatedCourseId,
        },
      });
    }
  };

  const handleMarkAllAsRead = async () => {
    setNotifications((prev) => prev.map((item) => ({ ...item, isRead: true })));
    setUnreadCount(0);

    if (accessToken) {
      try {
        await markAllNotificationsAsRead(accessToken);
      } catch {
        loadNotifications();
      }
    }
  };

  return (
    <div className="app-shell" dir="rtl">
      <header className="topbar">
        <NavLink to="/" className="brand" aria-label="LEV Smart - Home">
          <span className="brand-mark">ל</span><span>LEV <strong>Smart</strong></span>
        </NavLink>
        <nav className="main-nav" aria-label="Main navigation">
          <NavLink to="/" end className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
            <span className="nav-icon">⌂</span><span>דף הבית</span>
          </NavLink>
          <NavLink to="/ai/chat" className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
            <span className="nav-icon">✦</span><span>עוזר AI</span>
          </NavLink>
          <NavLink to="/courses/create" className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
            <span className="nav-icon">▤</span><span>קורס חדש</span>
          </NavLink>
        </nav>
        <div className="topbar-actions" style={{ display: "flex", alignItems: "center", gap: "12px" }}>
          <NotificationBell
            notifications={notifications}
            unreadCount={unreadCount}
            onMarkAsRead={handleMarkAsRead}
            onMarkAllAsRead={handleMarkAllAsRead}
          />
          <div className="topbar-note">סביבת למידה חכמה</div>
        </div>
      </header>
      <main className="main-content">{children}</main>
      <footer className="footer"><span>LEV Smart</span><span>לומדים חכם יותר</span></footer>
    </div>
  );
}