import CourseTopics from "../components/CourseTopics.jsx";
import StudentMaterials from "../components/StudentMaterials.jsx";
import AssignmentsList from "../components/AssignmentsList.jsx";
import { useEffect, useState } from "react";
import { fetchMyCourses } from "../services/myCoursesService.js";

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
  const courses = currentResult?.courses;

  return (
    <section className="page">
      <h1>הקורסים שלי</h1>

      {!accessToken && <p>יש להתחבר כדי לצפות בקורסים שלך.</p>}
      {accessToken && !currentResult && <p role="status">טוען קורסים…</p>}
      {currentResult?.error && <p role="alert">{currentResult.error}</p>}
      {courses?.length === 0 && <p>עדיין לא שויכת לאף קורס.</p>}

      {courses?.length > 0 && (
        <ul>
          {courses.map((course) => (
            <li key={course.id}>
              <strong>{course.title} (<bdi>{course.course_code}</bdi>)</strong>
              <div>
                מרצה: {course.lecturer_name || (!course.lecturer_email && "פרטי המרצה אינם זמינים")}
                {course.lecturer_email && <bdi> {course.lecturer_email}</bdi>}
              </div>
              <CourseTopics courseId={course.id} accessToken={accessToken} />
              <StudentMaterials courseId={course.id} accessToken={accessToken} />
              <AssignmentsList
                courseId={course.id}
                accessToken={accessToken}
                canCreate={course?.role === "lecturer" || course?.is_lecturer === true}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
