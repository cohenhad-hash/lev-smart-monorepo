import { useEffect, useState } from "react";
import { enrollStudent, teachingCourses } from "../services/enrollmentService.js";
import "./CourseForm.css";

export default function StudentPicker({ accessToken }) {
  return (
    <section className="page">
      <h1>הוספת סטודנטים לקורס</h1>
      {accessToken
        ? <EnrollmentForm key={accessToken} token={accessToken} />
        : <p>יש להתחבר כמרצה כדי להוסיף סטודנטים.</p>}
    </section>
  );
}

function EnrollmentForm({ token }) {
  const [courses, setCourses] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    teachingCourses(token, controller.signal)
      .then(setCourses)
      .catch((err) => {
        if (!controller.signal.aborted) setError(err.message);
      });
    return () => controller.abort();
  }, [token]);

  function clearFeedback() {
    setMessage("");
    setError("");
  }

  async function submit(event) {
    event.preventDefault();
    if (saving) return;
    const { course, email } = event.currentTarget.elements;
    const address = email.value.trim();
    clearFeedback();
    setSaving(true);
    try {
      await enrollStudent(token, course.value, address);
      setMessage(`${address} נרשם בהצלחה לקורס.`);
      email.value = "";
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (!courses) return error ? <p role="alert">{error}</p> : <p role="status">טוען קורסים…</p>;
  if (!courses.length) return <p>אין קורסים המשויכים אליך להוראה.</p>;

  return (
    <form className="form-panel course-form" onSubmit={submit} onChange={clearFeedback}>
      <div className="form-group">
        <label htmlFor="course">קורס</label>
        <select id="course" name="course" required disabled={saving} defaultValue="">
          <option value="">בחרו קורס</option>
          {courses.map((item) => (
            <option key={item.id} value={item.id}>{item.title} ({item.course_code})</option>
          ))}
        </select>
      </div>
      <div className="form-group">
        <label htmlFor="email">דוא״ל של הסטודנט</label>
        <input id="email" name="email" type="email" dir="ltr" required maxLength={254} disabled={saving} />
      </div>
      {error && <p role="alert" className="error-banner">{error}</p>}
      {message && <p role="status">{message}</p>}
      <button type="submit" className="primary-button" disabled={saving}>
        {saving ? "מוסיף…" : "הוספה לקורס"}
      </button>
    </form>
  );
}
