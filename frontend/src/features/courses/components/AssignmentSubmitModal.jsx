import { useState } from "react";
import "./Assignments.css";

/**
 * מודאל הגשה לסטודנטים.
 * שימו לב: במצב דמו ההגשה מקומית בלבד ואינה מעלה קבצים לשרת (אין קריאת API פעילה).
 * Props:
 * - open: boolean
 * - onClose: () => void
 * - onSubmitted?: () => void
 * - assignment: { id, title }
 */
export default function AssignmentSubmitModal({
  open,
  onClose,
  onSubmitted,
  assignment,
}) {
  const [file, setFile] = useState(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  if (!open) return null;

  function onPick(e) {
    const f = e.target.files?.[0] || null;
    setFile(f);
    setError("");
  }

  async function onSubmit(e) {
    e.preventDefault();
    if (submitting) return;
    if (!file) {
      setError("יש לבחור קובץ להגשה.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      // אישור מקומי בדמו בלבד
      await new Promise((r) => setTimeout(r, 600));
      setDone(true);
      onSubmitted?.();
    } catch (err) {
      setError(err?.message || "הגשת המטלה נכשלה.");
    } finally {
      setSubmitting(false);
    }
  }

  function close() {
    setFile(null);
    setComment("");
    setError("");
    setDone(false);
    onClose?.();
  }

  return (
    <div className="assignments-modal-backdrop" role="dialog" aria-modal="true" dir="rtl">
      <div className="assignments-modal">
        {!done ? (
          <>
            <h3>הגשת מטלה</h3>
            <p>
              מטלה: <strong><bdi>{assignment?.title}</bdi></strong>
            </p>
            <form onSubmit={onSubmit}>
              <label>
                קובץ להגשה
                <input type="file" disabled={submitting} onChange={onPick} />
              </label>
              <label>
                הערה (אופציונלי)
                <textarea
                  rows={3}
                  disabled={submitting}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="הערות או הבהרות למתרגל/ת"
                />
              </label>

              {error && <p className="error" role="alert">{error}</p>}

              <p style={{ fontSize: 12, color: "#666", marginTop: 8 }}>
                מצב דמו: ההגשה אינה נשלחת לשרת בשלב זה
              </p>

              <div className="actions">
                <button type="submit" disabled={submitting}>
                  {submitting ? "מגיש…" : "הגש"}
                </button>
                <button type="button" disabled={submitting} onClick={close}>
                  ביטול
                </button>
              </div>
            </form>
          </>
        ) : (
          <>
            <h3>ההגשה התקבלה</h3>
            <p>
              לצורך תצוגת דמו: כרגע אין נקודת קצה פעילה להגשות. ההצלחה מאושרת מקומית בלבד.
            </p>
            <div className="actions">
              <button type="button" onClick={close}>סגירה</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
