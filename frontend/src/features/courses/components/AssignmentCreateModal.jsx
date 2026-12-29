import { useMemo, useState } from "react";
import { createAssignment } from "../services/assignmentsService.js";
import "./Assignments.css";

const MAX_SIZE = 25 * 1024 * 1024;
const ALLOWED_EXTS = [".pdf", ".docx", ".pptx", ".png", ".jpg", ".jpeg"];

function toUtcIso(localValue) {
  // localValue: "YYYY-MM-DDTHH:mm"
  if (!localValue) return "";
  const dt = new Date(localValue);
  return dt.toISOString(); // ISO 8601 UTC
}

function fileExt(name) {
  const idx = String(name || "").lastIndexOf(".");
  return idx >= 0 ? name.slice(idx).toLowerCase() : "";
}

export default function AssignmentCreateModal({
  open,
  onClose,
  onCreated,
  courseId,
  accessToken,
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [dueLocal, setDueLocal] = useState("");
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const accept = useMemo(() => ALLOWED_EXTS.join(","), []);

  if (!open) return null;

  function onPickFile(event) {
    const f = event.target.files?.[0];
    if (!f) {
      setFile(null);
      return;
    }
    const ext = fileExt(f.name);
    if (!ALLOWED_EXTS.includes(ext)) {
      setError("סוג הקובץ אינו נתמך. קבצים מותרים: PDF, DOCX, PPTX, PNG, JPG.");
      event.target.value = "";
      setFile(null);
      return;
    }
    if (f.size > MAX_SIZE) {
      setError("הקובץ גדול מדי. הגודל המרבי הוא 25 MiB.");
      event.target.value = "";
      setFile(null);
      return;
    }
    setError("");
    setFile(f);
  }

  async function onSubmit(e) {
    e.preventDefault();
    if (submitting) return;

    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setError("יש להזין כותרת למטלה.");
      return;
    }
    if (!dueLocal) {
      setError("יש לבחור מועד הגשה.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      const dueDate = toUtcIso(dueLocal);
      const created = await createAssignment(courseId, {
        title: trimmedTitle,
        description: description || undefined,
        dueDate,
        file: file || undefined,
        accessToken,
      });
      onCreated?.(created);
      onClose?.();
      // ניקוי טופס
      setTitle("");
      setDescription("");
      setDueLocal("");
      setFile(null);
    } catch (err) {
      setError(err?.message || "שמירת המטלה נכשלה.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="assignments-modal-backdrop" role="dialog" aria-modal="true" dir="rtl">
      <div className="assignments-modal">
        <h3>מטלה חדשה</h3>
        <form onSubmit={onSubmit}>
          <label>
            כותרת המטלה
            <input
              type="text"
              required
              disabled={submitting}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="לדוגמה: מטלת בית 1"
            />
          </label>

          <label>
            תיאור (אופציונלי)
            <textarea
              rows={4}
              disabled={submitting}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="הנחיות, משקל, קישורים ועוד…"
            />
          </label>

          <label>
            מועד הגשה
            <input
              type="datetime-local"
              required
              disabled={submitting}
              value={dueLocal}
              onChange={(e) => setDueLocal(e.target.value)}
            />
          </label>

          <label>
            קובץ מצורף (אופציונלי)
            <input
              type="file"
              accept={accept}
              disabled={submitting}
              onChange={onPickFile}
            />
            <span className="hint">מגבלת גודל: 25MB. סוגים מותרים: PDF, DOCX, PPTX, PNG, JPG/JPEG.</span>
          </label>

          {error && <p className="error" role="alert">{error}</p>}

          <div className="actions">
            <button type="submit" disabled={submitting}>
              {submitting ? "שומר…" : "שמירה"}
            </button>
            <button type="button" disabled={submitting} onClick={() => onClose?.()}>
              ביטול
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
