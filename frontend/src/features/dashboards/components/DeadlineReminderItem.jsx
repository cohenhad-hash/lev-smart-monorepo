import React from "react";
import { useNavigate } from "react-router-dom";

export default function DeadlineReminderItem({ notification, onMarkRead }) {
  const navigate = useNavigate();

  const handleClick = () => {
    if (onMarkRead) onMarkRead(notification.notification_id);
    navigate(`/assignments/${notification.related_entity_id}`);
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      dir="rtl"
      className={`w-full text-right p-3 rounded-lg border transition-colors ${
        notification.is_read
          ? "bg-white border-gray-200"
          : "bg-red-50 border-red-300"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-red-700">
          ⏰ {notification.title}
        </span>
        {!notification.is_read && (
          <span className="h-2 w-2 rounded-full bg-red-600 shrink-0" />
        )}
      </div>
      <p className="text-xs text-gray-700 mt-1">{notification.message}</p>
    </button>
  );
}
