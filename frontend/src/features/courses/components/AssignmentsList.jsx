import { useEffect, useState } from "react";
import { getAssignments } from "../services/assignmentsService.js";
import AssignmentCreateModal from "./AssignmentCreateModal.jsx";
import AssignmentSubmitModal from "./AssignmentSubmitModal.jsx";
import "./Assignments.css";

function formatDue(iso) {
  try {
    const dt = new Date(iso);
    return dt.toLocaleString("he-IL", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso || "";
  }
}

/**
 * Assignments list for a course.
 * Props:
 * - courseId: string
 * - accessToken: string
 * - canCreate: boolean (lecturer only)
 * - items?: array (optional, when provided list is rendered without API calls)
 */
export default function AssignmentsList({ courseId, accessToken, canCreate = false, items = null }) {
  const [rows, setRows] = useState(items);
  const [error, setError] = useState("");
  const [openCreate, setOpenCreate] = useState(false);
  const [refreshIndex, setRefreshIndex] = useState(0);
  const [submitAssignment, setSubmitAssignment] = useState(null);

  // Sync external items (mock mode)
  useEffect(() => {
    if (items) {
      setRows(items);
      setError("");
    }
  }, [items]);

  // Fetch from API only when no external items were provided
  useEffect(() => {
    if (items) return;
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      setError("");
      try {
        const list = await getAssignments(courseId, { accessToken, signal });
        if (!signal.aborted) setRows(list);
      } catch (err) {
        if (!signal.aborted) {
          setRows(null);
          setError(err?.message || "טעינת המטלות נכשלה.");
        }
      }
    }
    load();
    return () => controller.abort();
  }, [courseId, accessToken, refreshIndex, items]);

  function onCreated() {
    // ריענון כדי לשמור על סדר כפי שהשרת מחזיר
    setRefreshIndex((x) => x + 1);
  }

  return (
    <section className="assignments-section" data-course-id={courseId} dir="rtl" aria-label="מטלות הקורס">
      <div className="assignments-header">
        <h2>מטלות הקורס</h2>
        {canCreate && rows && (
          <button type="button" onClick={() => setOpenCreate(true)}>הוסף מטלה חדשה</button>
        )}
      </div>

      {error ? (
        <p role="alert">
          {error}{" "}
          <button type="button" onClick={() => setRefreshIndex((x) => x + 1)}>
            ניסיון נוסף
          </button>
        </p>
      ) : !rows ? (
        <p role="status">טוען מטלות…</p>
      ) : rows.length === 0 ? (
        <p>עדיין אין מטלות בקורס.</p>
      ) : (
        <ul className="assignments-list" aria-live="polite">
          {rows.map((a) => (
            <li key={a.id} className="assignment-item">
              <h3><bdi>{a.title}</bdi></h3>
              {a.description && <p className="assignment-meta"><bdi>{a.description}</bdi></p>}
              <p className="assignment-meta">מועד הגשה: {formatDue(a.due_date || a.dueDate)}</p>
              <p className="assignment-actions">
                {a.attachment_url && (
                  <a href={a.attachment_url} target="_blank" rel="noopener noreferrer">הצגת קובץ</a>
                )}
                {!canCreate && (
                  <>
                    {" "}
                    <button type="button" onClick={() => setSubmitAssignment(a)}>
                      הגש מטלה
                    </button>
                  </>
                )}
              </p>
            </li>
          ))}
        </ul>
      )}

      {openCreate && (
        <AssignmentCreateModal
          open={openCreate}
          onClose={() => setOpenCreate(false)}
          onCreated={onCreated}
          courseId={courseId}
          accessToken={accessToken}
        />
      )}

      {submitAssignment && (
        <AssignmentSubmitModal
          open={!!submitAssignment}
          onClose={() => setSubmitAssignment(null)}
          onSubmitted={() => setSubmitAssignment(null)}
          assignment={submitAssignment}
        />
      )}
    </section>
  );
}
