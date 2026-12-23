import { useEffect, useId, useRef, useState } from "react";
import { MAX_SUBMISSION_BYTES, SUBMISSION_ACCEPT, validateSubmissionFile,
  validateSubmissionReceipt } from "./submissionValidation.js";
import "./StudentSubmission.css";

/**
 * US72 submission UI with authenticated adapters. It never claims a mock upload succeeded.
 * A parent should key this component by course, assignment and session.
 */
export default function StudentSubmission({ courseId, assignment, accessToken,
  getSubmission, submitSubmission }) {
  const limitId = useId();
  const assignmentId = assignment?.id;
  const ready = Boolean(courseId && assignmentId && accessToken &&
    typeof getSubmission === "function" && typeof submitSubmission === "function");
  const [file, setFile] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const [state, setState] = useState("loading");
  const [error, setError] = useState("");
  const [progress, setProgress] = useState(null);
  const [reload, setReload] = useState(0);
  const request = useRef(null);
  const busy = useRef(false);
  const field = useRef(null);

  useEffect(() => {
    request.current?.abort();
    busy.current = false;
    setFile(null);
    setReceipt(null);
    setError("");
    setProgress(null);
    if (field.current) field.current.value = "";
    if (!ready) {
      setState("unavailable");
      return;
    }
    const controller = new AbortController();
    request.current = controller;
    setState("loading");
    Promise.resolve().then(() => getSubmission({ courseId, assignmentId, accessToken,
      signal: controller.signal })).then(record => {
      if (controller.signal.aborted) return;
      if (record !== null) setReceipt(validateSubmissionReceipt(record, courseId, assignmentId));
      setState("ready");
    }).catch(e => {
      if (controller.signal.aborted) return;
      setError(e.message || "לא ניתן לטעון את ההגשה.");
      setState("load-error");
    });
    return () => { controller.abort(); request.current?.abort(); };
  }, [ready, courseId, assignmentId, accessToken, getSubmission, submitSubmission, reload]);

  function pick(event) {
    const next = event.target.files?.[0] ?? null;
    setFile(next);
    setError(validateSubmissionFile(next));
  }

  async function submit(event) {
    event.preventDefault();
    if (busy.current || state !== "ready" || receipt || !ready) return;
    const message = validateSubmissionFile(file);
    if (message) { setError(message); return; }
    const controller = new AbortController();
    request.current = controller;
    busy.current = true;
    setState("uploading");
    setProgress(null);
    setError("");
    try {
      const record = await submitSubmission({
        courseId, assignmentId, accessToken, file, signal: controller.signal,
        onProgress: n => {
          if (!controller.signal.aborted && Number.isFinite(n))
            setProgress(Math.max(0, Math.min(100, Math.round(n))));
        },
      });
      if (controller.signal.aborted) return;
      const confirmed = validateSubmissionReceipt(record, courseId, assignmentId);
      setReceipt(confirmed);
      setFile(null);
      if (field.current) field.current.value = "";
      setState("ready");
    } catch (e) {
      if (controller.signal.aborted) return;
      // A timeout can follow a successful database write. Reload before retrying.
      setError(e.message || "לא התקבל אישור הגשה. יש לבדוק את מצב ההגשה לפני ניסיון נוסף.");
      setState("load-error");
    } finally {
      if (request.current === controller) {
        busy.current = false;
        setProgress(null);
      }
    }
  }

  return <section className="student-submission" aria-label="הגשת מטלה" dir="rtl">
    <h3>{assignment?.title || "הגשת מטלה"}</h3>
    {!accessToken && <p role="alert">יש להתחבר לפני הגשת מטלה.</p>}
    {accessToken && !ready && <p role="status">שירות ההגשות עדיין אינו זמין.</p>}
    {state === "loading" && ready && <p role="status">טוען את מצב ההגשה…</p>}
    {error && <p className="submission-error" role="alert">{error}</p>}
    {ready && state === "load-error" &&
      <button type="button" onClick={() => setReload(n => n + 1)}>בדיקת מצב ההגשה מחדש</button>}
    {receipt && <div className="submission-receipt" role="status">
      <strong>ההגשה נשמרה בהצלחה.</strong>
      {assignment.due_date && <span>{Date.parse(receipt.submitted_at) > Date.parse(assignment.due_date) ? "הוגש באיחור" : "הוגש בזמן"}</span>}
      <bdi>{receipt.original_filename}</bdi>
      <span>{(receipt.size_bytes / 1_000_000).toFixed(2)} MB</span>
      <span>תאריך הגשה: {new Date(receipt.submitted_at).toLocaleString("he-IL")}</span>
    </div>}
    {ready && !receipt && ["ready", "uploading"].includes(state) &&
      <form onSubmit={submit}>
        <label>קובץ פתרון
          <input ref={field} type="file" accept={SUBMISSION_ACCEPT}
            onChange={pick} disabled={state === "uploading"} required
            aria-describedby={limitId} />
        </label>
        <p id={limitId}>PDF, DOCX, PPTX, PNG או JPG · עד {MAX_SUBMISSION_BYTES / 1_000_000}MB</p>
        {file && <p><bdi>{file.name}</bdi> · {(file.size / 1_000_000).toFixed(2)} MB</p>}
        <button className="primary-button" type="submit"
          disabled={!file || Boolean(validateSubmissionFile(file)) || state === "uploading"}>
          {state === "uploading" ? "שומר את ההגשה…" : "הגשת מטלה"}
        </button>
        {state === "uploading" &&
          <div role="status"><progress max="100" value={progress ?? undefined}
            aria-label="התקדמות העלאה" /> {progress === null ? "מעלה…" : progress + "%"}</div>}
      </form>}
  </section>;
}
