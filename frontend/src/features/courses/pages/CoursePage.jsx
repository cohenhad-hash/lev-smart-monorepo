import { useEffect, useMemo, useState } from "react";
import { useLocation, useParams, useSearchParams } from "react-router-dom";
import CourseTopics from "../components/CourseTopics.jsx";
import StudentMaterials from "../components/StudentMaterials.jsx";
import AssignmentsList from "../components/AssignmentsList.jsx";
import { fetchMyCourses } from "../services/myCoursesService.js";

export default function CoursePage({ accessToken }) {
  const { courseId } = useParams();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const initialCourse = location?.state?.course || null;

  const [course, setCourse] = useState(initialCourse);
  const [loading, setLoading] = useState(!initialCourse && !!accessToken);
  const [error, setError] = useState("");

  // TODO: remove mock preview before final merge
  const roleFromQuery = (searchParams.get("role") || "lecturer").toLowerCase();
  const mockRole = roleFromQuery === "student" ? "student" : "lecturer";
  // מצב דמו מופעל אך ורק כאשר מזהה הקורס הוא "demo"
  const forcedMock = courseId === "demo";

  useEffect(() => {
    if (forcedMock) {
      setLoading(false);
      setError("");
      return;
    }
    if (!accessToken) {
      setCourse(null);
      setLoading(false);
      setError("הקורס לא נמצא או שאין לך הרשאה לצפות בו");
      return;
    }
    if (initialCourse && (initialCourse.id === courseId || initialCourse.course_id === courseId)) {
      setCourse(initialCourse);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    const { signal } = controller;
    let active = true;

    setLoading(true);
    setError("");
    fetchMyCourses(accessToken, { signal })
      .then((rows) => {
        if (!active) return;
        const found =
          rows?.find?.((c) => c.id === courseId || c.course_id === courseId) || null;
        if (!found) {
          setCourse(null);
          setError("הקורס לא נמצא או שאין לך הרשאה לצפות בו");
        } else {
          setCourse(found);
        }
      })
      .catch((err) => {
        if (active) setError(err?.message || "לא ניתן לטעון את פרטי הקורס.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [accessToken, courseId, forcedMock, initialCourse]);

  const isMock = forcedMock;

  const mockCourse = useMemo(
    () =>
      isMock
        ? {
            id: "demo",
            course_id: "demo",
            course_code: "CS-101",
            title: "אלגוריתמים",
            role: mockRole,
            lecturer_name: "ד״ר כהן",
            lecturer_email: "cohen@example.edu",
          }
        : null,
    [isMock, mockRole],
  );

  const canCreate = useMemo(() => {
    const c = isMock ? mockCourse : course;
    return c?.role === "lecturer" || c?.is_lecturer === true;
  }, [course, isMock, mockCourse]);

  // TODO: remove mock preview before final merge
  const mockAssignments = useMemo(
    () =>
      isMock
        ? [
            {
              id: "a1",
              title: "תרגיל 1: ניתוח סיבוכיות",
              description: "פתרו את השאלות 1–5, כולל הוכחות.",
              due_date: new Date(Date.now() + 1000 * 60 * 60 * 24 * 7).toISOString(),
              attachment_url: "https://example.com/sample.pdf",
            },
            {
              id: "a2",
              title: "תרגיל 2: רקורסיה ומחסנים",
              description: "הגישו קובץ PDF אחד מסודר.",
              due_date: new Date(Date.now() + 1000 * 60 * 60 * 24 * 14).toISOString(),
              attachment_url: "https://example.com/sample.pdf",
            },
          ]
        : null,
    [isMock],
  );

  const theCourse = isMock ? mockCourse : course;

  return (
    <section className="page" dir="rtl">
      {isMock && <p>מצב דמו</p>}
      {accessToken && loading && <p role="status">טוען פרטי קורס…</p>}
      {error && !isMock && <p role="alert">{error}</p>}

      {theCourse && (
        <>
          <h1>
            <bdi>{theCourse.title}</bdi>{" "}
            {theCourse.course_code && <> (<bdi>{theCourse.course_code}</bdi>)</>}
          </h1>
          <div style={{ marginBottom: 12 }}>
            מרצה:{" "}
            {theCourse.lecturer_name ||
              (!theCourse.lecturer_email && "פרטי המרצה אינם זמינים")}
            {theCourse.lecturer_email && (
              <span> (<bdi dir="ltr">{theCourse.lecturer_email}</bdi>)</span>
            )}
          </div>

          {!isMock && (
            <>
              <CourseTopics courseId={courseId} accessToken={accessToken} />
              <StudentMaterials courseId={courseId} accessToken={accessToken} />
            </>
          )}

          <AssignmentsList
            courseId={theCourse.id || courseId}
            accessToken={isMock ? undefined : accessToken}
            canCreate={!!canCreate}
            items={mockAssignments || undefined}
          />
        </>
      )}

      {!loading && !theCourse && !isMock && <p>הקורס לא נמצא או שאין לך הרשאה לצפות בו</p>}
    </section>
  );
}
