import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getStudentDashboardData } from "../services/studentDashboardService.js";
import "./StudentDashboard.css";

export default function StudentDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function loadDashboard() {
      try {
        const result = await getStudentDashboardData();
        if (isMounted) {
          setData(result);
        }
      } catch (err) {
        if (isMounted) {
          setError("אירעה שגיאה בטעינת לוח הבקרה.");
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    }

    loadDashboard();
    return () => {
      isMounted = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="page student-dashboard-page">
        <p>טוען נתוני לוח בקרה...</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="page student-dashboard-page">
        <p role="alert">{error || "לא נמצאו נתונים להצגה."}</p>
      </div>
    );
  }

  const { student, averageGrade, assignmentsProgress, upcomingAssignments } = data;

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

        <div style={{ display: "flex", gap: "12px", alignItems: "center" }}>
          <Link to="/courses/mine" className="text-link" aria-label="מעבר לקורסים שלי">
            <span>הקורסים שלי</span>
            <span>←</span>
          </Link>
          <Link to="/chat" className="primary-button" aria-label="מעבר לעוזר ה-AI שלי">
            <span>✦ ה־AI שלי</span>
            <span>←</span>
          </Link>
        </div>

      </header>

      {/* אזור 1 + 2: ממוצע ציונים והתקדמות בהגשת מטלות */}
      <section className="sd-stats-grid" aria-label="מדדי למידה">
        <article className="sd-card">
          <div className="sd-card-header">
            <h2>ממוצע ציונים</h2>
            <span>★</span>
          </div>
          <div className="sd-big-number">{averageGrade}</div>
          <p className="sd-subtitle">ממוצע משוקלל בכל הקורסים הפעילים</p>
          <div style={{ marginTop: "12px" }}>
            <Link
              to="/student-grades"
              className="text-link"
              aria-label="מעבר לניתוח ציונים אישי"
            >
              לניתוח הציונים המלא <span>←</span>
            </Link>
          </div>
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
                  <h3>{task.title}</h3>
                  <span className="sd-assignment-meta">
                    קורס: {task.courseName} | תאריך הגשה: {task.dueDate}
                  </span>
                </div>

                <div className="sd-assignment-actions">
                  <span className="sd-badge">{task.status}</span>
                  <Link
                    to={`/assignments/${task.id}`}
                    className="text-link"
                    aria-label={`מעבר למטלה ${task.title}`}
                  >
                    לעמוד המטלה <span>←</span>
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