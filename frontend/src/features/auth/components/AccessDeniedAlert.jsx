import { useState } from "react";
import "./AccessDeniedAlert.css";

export default function AccessDeniedAlert({
  message = "אין לך הרשאה לבצע פעולה זו.",
}) {
  const [isDismissed, setIsDismissed] = useState(false);

  if (isDismissed) return null;

  return (
    <div className="access-denied-alert" role="alert">
      <span>{message}</span>
      <button
        aria-label="סגירת הודעת הגישה שנדחתה"
        className="access-denied-alert-dismiss"
        onClick={() => setIsDismissed(true)}
        type="button"
      >
        ×
      </button>
    </div>
  );
}
