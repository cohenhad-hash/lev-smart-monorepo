import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import StudentSubmission from "./StudentSubmission.jsx";
import { createSubmissionApi } from "./submissionApi.js";

const API = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const submissionApi = createSubmissionApi({baseUrl: API});

export default function StudentAssignmentsPage({accessToken}) {
  const {courseId} = useParams();
  const [result, setResult] = useState(null);
  useEffect(() => {
    setResult(null);
    if (!accessToken || !courseId) return;
    const controller = new AbortController();
    fetch(`${API}/api/courses/${encodeURIComponent(courseId)}/assignments`, {
      headers: {Authorization: `Bearer ${accessToken}`},
      cache: "no-store", signal: controller.signal, redirect: "error",
    }).then(async response => {
      if (!response.ok) throw new Error("לא ניתן לטעון את המטלות לקורס.");
      const rows = await response.json();
      if (!Array.isArray(rows) || rows.some(row => typeof row.id !== "string" ||
          row.course_id !== courseId || typeof row.title !== "string" ||
          !Number.isFinite(Date.parse(row.due_date)))) {
        throw new Error("התקבלה רשימת מטלות לא תקינה.");
      }
      if (!controller.signal.aborted) setResult({courseId, accessToken, rows});
    }).catch(error => {
      if (!controller.signal.aborted) setResult({courseId, accessToken, error: error.message});
    });
    return () => controller.abort();
  }, [courseId, accessToken]);
  const current = result?.courseId === courseId && result?.accessToken === accessToken ? result : null;
  return <main className="page" dir="rtl">
    <Link to="/courses/mine">חזרה לקורסים שלי</Link>
    <h1>מטלות הקורס</h1>
    {!accessToken && <p role="alert">יש להתחבר כדי לצפות במטלות.</p>}
    {accessToken && !current && <p role="status">טוען מטלות…</p>}
    {current?.error && <p role="alert">{current.error}</p>}
    {current?.rows?.length === 0 && <p>אין מטלות בקורס.</p>}
    {current?.rows?.map(assignment => <article key={assignment.id}>
      {assignment.description && <p>{assignment.description}</p>}
      <p>מועד אחרון: {new Date(assignment.due_date).toLocaleString("he-IL")}</p>
      <StudentSubmission key={`${courseId}:${assignment.id}:${accessToken}`}
        courseId={courseId} assignment={assignment} accessToken={accessToken} {...submissionApi} />
    </article>)}
  </main>;
}
