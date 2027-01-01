import { useEffect, useState } from "react";
import { requestTopics } from "../services/topicsService.js";
import "./CourseTopics.css";

export default function CourseTopics({ courseId, accessToken, editable = false }) {
  const [topics, setTopics] = useState(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let timer;
    async function refresh() {
      try {
        const rows = await requestTopics(courseId, accessToken, { signal });
        if (signal.aborted) return;
        setTopics(rows);
        setError("");
        if (!editable) timer = setTimeout(refresh, 3000);
      } catch (err) {
        if (!signal.aborted) {
          setTopics(null);
          setError(err.message);
        }
      }
    }
    refresh();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [courseId, accessToken, editable, retry]);

  async function save(event) {
    event.preventDefault();
    if (saving) return;
    if (!name.trim()) return setSaveError("יש להזין שם נושא.");
    setSaving(true);
    setSaveError("");
    try {
      const topic = await requestTopics(courseId, accessToken, { name });
      setTopics((rows) => [...rows, topic]);
      setName("");
      setOpen(false);
    } catch (err) {
      setSaveError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section data-course-id={courseId} className="course-topics" aria-label="נושאי הקורס" dir="rtl">
      <h2>נושאי הקורס</h2>
      {error ? (
        <p role="alert">{error} <button onClick={() => setRetry(retry + 1)}>ניסיון נוסף</button></p>
      ) : !topics && <p role="status">טוען נושאים…</p>}
      <div aria-live="polite">
        {topics?.length === 0 && <p>עדיין אין נושאים בקורס.</p>}
        {topics?.length > 0 && (
          <ul>
            {topics.map((topic) => (
              <li key={topic.id}><span aria-hidden="true">📁</span> <bdi>{topic.name}</bdi></li>
            ))}
          </ul>
        )}
      </div>
      {editable && topics && !open && (
        <button type="button" onClick={() => setOpen(true)}>הוסף נושא / תיקייה חדשה</button>
      )}
      {open && (
        <form onSubmit={save}>
          <label>שם הנושא <input autoFocus required maxLength={120} value={name}
            disabled={saving} onChange={(event) => setName(event.target.value)} /></label>
          <button disabled={saving}>{saving ? "שומר…" : "שמירה"}</button>
          <button type="button" disabled={saving}
            onClick={() => { setOpen(false); setName(""); setSaveError(""); }}>ביטול</button>
          {saveError && <p role="alert">{saveError}</p>}
        </form>
      )}
    </section>
  );
}
