import { useEffect, useState } from "react";
import { fetchMyCourses } from "../services/myCoursesService.js";

const demoCourses = [
  { id: "demo-1", course_code: "CS101", title: "מבוא להנדסת תוכנה" },
  { id: "demo-2", course_code: "CS102", title: "מבני נתונים" },
];

export default function MyCoursesPage({ accessToken }) {
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (!accessToken) return;

    const controller = new AbortController();

    fetchMyCourses(accessToken, { signal: controller.signal })
      .then((courses) => {
        if (!controller.signal.aborted) {
          setResult({ accessToken, courses });
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setResult({ accessToken, error: error.message });
        }
      });

    return () => controller.abort();
  }, [accessToken]);

  const currentResult = result?.accessToken === accessToken ? result : null;
  const courses = accessToken ? currentResult?.courses : demoCourses;

  return (
    <section className="page">
      <h1>הקורסים שלי</h1>

      {!accessToken && <p>תצוגת דוגמה</p>}
      {accessToken && !currentResult && <p role="status">טוען קורסים…</p>}
      {currentResult?.error && <p role="alert">{currentResult.error}</p>}
      {courses?.length === 0 && <p>עדיין לא שויכת לאף קורס.</p>}

      {courses?.length > 0 && (
        <ul>
          {courses.map((course) => (
            <li key={course.id}>
              {course.title} (<bdi>{course.course_code}</bdi>)
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}