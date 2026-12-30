import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getStudentDashboardData } from "../services/studentDashboardService.js";
import "./StudentDashboard.css";

export default function StudentDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [authExpired, setAuthExpired] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    setAuthExpired(false);
    try {
      const result = await getStudentDashboardData();
      setData(result);
    } catch (err) {
      if (err?.status === 401 || err?.status === 403) {
        setAuthExpired(true);
      } else {
        setError(err?.message || "אירעה שגיאה בטעינת לוח הבקרה.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) {
    return (
      <div className="page student-dashboard-page">
        <p>טוען נתוני לוח בקרה...</p>
      </div>
    );
  }

  if (authExpired) {
    return (
      <div className="page student-dashboard-page">
        <p role="alert">החיבור פג תוקף. יש להתחבר מחדש כדי לצפות בלוח הבקרה.</p>
        <Link to="/login" className="primary-button">התחברות</Link>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="page student-dashboard-page">
        <p role="alert">לא הצלחנו לטעון את נתוני לוח הבקרה.</p>
        <p>זהו כשל זמני בטעינה. נסו שוב בעוד מספר רגעים.</p>
        <button type="button" className="primary-button" onClick={loadDashboard}>
          נסה שוב
        </button>
      </div>
    );
  }

  const {
    student,
    averageGrade,
    assignmentsProgress,
    upcomingAssignments,
    assignmentStatuses = [],
    courseProgress = [],
  } = data;
  const assignmentStatusById = new Map(
    assignmentStatuses.map((status) => [status.assignmentId, status.status])
  );
  const statusLabels = {
    submitted: "הוגש",
    open: "פתוח",
    overdue: "באיחור",
  };

  return (
    <div className="page student-dashboard-page">
      {/* כותרת עליונה + מעבר ל-AI שלי (לפי הנחיית פייגא) */}
      <header className="sd-header">
        <div>
          <span className="eyebrow">
            <span className="eyebrow-dot" /> לוח בקרה לסטודנט
          </span>
          <h1>שלום, {student.fullName}</h1>
          <p className="sd-subtitle">
            רשום ל־{student.enrolledCourseIds.length} קורסים פעילים בסמסטר הנוכחי
          </p>
        </div>

        <Link to="/chat" className="primary-button" aria-label="מעבר לעוזר ה-AI שלי">
          <span>✦ ה־AI שלי</span>
          <span>←</span>
        </Link>
      </header>

      {/* אזור 1 + 2: ממוצע ציונים והתקדמות בהגשת מטלות */}
      <section className="sd-stats-grid" aria-label="מדדי למידה">
        <article className="sd-card">
          <div className="sd-card-header">
            <h2>ממוצע ציונים</h2>
            <span>★</span>
          </div>
          <div className="sd-big-number">
            {averageGrade === null ? "אין ציונים" : averageGrade}
          </div>
          <p className="sd-subtitle">ממוצע משוקלל בכל הקורסים הפעילים</p>
        </article>

        <article className="sd-card">
          <div className="sd-card-header">
            <h2>התקדמות בהגשת מטלות</h2>
            <span>{assignmentsProgress.percentage}%</span>
          </div>
          <div className="sd-big-number">
            {assignmentsProgress.submitted} / {assignmentsProgress.total}
          </div>
          <div
            className="sd-progress-bar-bg"
            role="progressbar"
            aria-valuenow={assignmentsProgress.percentage}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className="sd-progress-bar-fill"
              style={{ width: `${assignmentsProgress.percentage}%` }}
            />
          </div>
          <p className="sd-subtitle">מטלות שהוגשו מתוך כלל המטלות בסמסטר</p>
        </article>
      </section>

      <section className="sd-card" aria-label="הקורסים שלי">
        <div className="sd-card-header">
          <h2>הקורסים שלי</h2>
          <span className="sd-subtitle">{courseProgress.length} קורסים</span>
        </div>
        {courseProgress.length === 0 ? (
          <p className="sd-subtitle">עדיין לא משויכים לך קורסים.</p>
        ) : (
          <ul className="sd-courses-list">
            {courseProgress.map((course) => (
              <li key={course.courseId} className="sd-course-item">
                <strong>{course.courseName}</strong>
                {course.courseCode && <bdi> · {course.courseCode}</bdi>}
                <span className="sd-subtitle">
                  {course.submittedCount ?? 0} / {(course.submittedCount ?? 0) + (course.pendingCount ?? 0)}
                  {" · "}
                  {course.progressPercentage ?? 0}% הוגשו
                </span>
                <Link
                  to="/"
                  className="text-link"
                  aria-label={`צפייה בקורס ${course.courseName}`}
                >
                  צפייה בקורס
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* אזור 3 + 4: רשימת מטלות קרובות + מעבר לעמוד המטלה */}
      <section className="sd-card" aria-label="מטלות קרובות">
        <div className="sd-card-header">
          <h2>מטלות קרובות להגשה</h2>
          <span className="sd-subtitle">{upcomingAssignments.length} מטלות פתוחות</span>
        </div>

        {upcomingAssignments.length === 0 ? (
          <p className="sd-subtitle">אין מטלות קרובות להגשה כרגע.</p>
        ) : (
          <ul className="sd-assignments-list">
            {upcomingAssignments.map((task) => (
              <li key={task.id} className="sd-assignment-item">
                <div className="sd-assignment-info">
                  <h3>
                    {task.title}
                    <span className="sd-badge">
                      {statusLabels[assignmentStatusById.get(task.id) || task.statusCode]
                        || task.status}
                    </span>
                  </h3>
                  <span className="sd-assignment-meta">
                    קורס: {task.courseName} | תאריך הגשה: {task.dueDate}
                  </span>
                </div>

                <div className="sd-assignment-actions">
                  <Link
                    to="/"
                    className="text-link"
                    aria-label={`צפייה במטלה ${task.title}`}
                  >
                    צפייה במטלה
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}