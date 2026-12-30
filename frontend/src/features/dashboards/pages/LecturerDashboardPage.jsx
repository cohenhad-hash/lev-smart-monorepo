import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getLecturerDashboardData } from "../services/lecturerDashboardService.js";
import "./LecturerDashboard.css";

export default function LecturerDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [authExpired, setAuthExpired] = useState(false);
  const [serverUnavailable, setServerUnavailable] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    setAuthExpired(false);
    setServerUnavailable(false);
    try {
      setData(await getLecturerDashboardData());
    } catch (err) {
      if (err?.status === 401 || err?.status === 403) {
        setAuthExpired(true);
      } else if (err?.status === 503) {
        setServerUnavailable(true);
      } else {
        setError(err?.message || "אירעה שגיאה בטעינת לוח הבקרה למרצה.");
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
      <div className="ld-page">
        <div className="ld-state-box">טוען נתוני קורסים...</div>
      </div>
    );
  }

  if (authExpired) {
    return (
      <div className="ld-page">
        <div className="ld-state-box" role="alert">
          החיבור פג תוקף. יש להתחבר מחדש כדי לצפות בלוח הבקרה.
          <Link to="/login" className="ld-create-btn">התחברות</Link>
        </div>
      </div>
    );
  }

  if (serverUnavailable) {
    return (
      <div className="ld-page">
        <div className="ld-state-box" role="alert">
          שירות נתוני השרת אינו זמין כרגע.
          <button type="button" className="ld-create-btn" onClick={loadDashboard}>
            נסה שוב
          </button>
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="ld-page">
        <div className="ld-state-box">{error || "לא נמצאו נתונים להצגה."}</div>
      </div>
    );
  }

  return (
    <div className="ld-page">
      <header className="ld-header">
        <div className="ld-title-group">
          <span className="eyebrow">אזור מרצה</span>
          <h1>לוח בקרה למרצה</h1>
          <p className="ld-subtitle">שלום {data.lecturerName}, להלן סיכום הקורסים הפעילים שלך</p>
        </div>

        <Link to="/courses/create" className="ld-create-btn">
          <span>+</span>
          <span>יצירת קורס חדש</span>
        </Link>
      </header>

      <section>
        <div className="ld-section-header">
          <h2>הקורסים שלי ({data.courses.length}&#8206;)</h2>
        </div>

        {data.courses.length === 0 ? (
          <div className="ld-state-box">אין קורסים להצגה כרגע.</div>
        ) : (
        <div className="ld-courses-grid">
          {data.courses.map((course) => (
            <article className="ld-course-card" key={course.id}>
              <div>
                <div className="ld-course-top">
                  <span className="ld-course-code">{course.code}</span>
                  <span className="ld-course-semester">{course.semester}</span>
                </div>
                <h3 className="ld-course-title">{course.title}</h3>
              </div>

              <div className="ld-metrics">
                <div>
                  <span className="ld-metric-value">{course.studentsCount}</span>
                  <span className="ld-metric-label">סטודנטים</span>
                </div>
                <div>
                  <span className="ld-metric-value">{course.averageGrade}</span>
                  <span className="ld-metric-label">ממוצע ציונים</span>
                </div>
                <div>
                  <span className="ld-metric-value">{course.submissionRate}%</span>
                  <span className="ld-metric-label">הגשת מטלות</span>
                </div>
              </div>

              <div className="ld-progress-wrap">
                <div className="ld-progress-track">
                  <div
                    className="ld-progress-fill"
                    style={{ width: `${course.submissionRate}%` }}
                  />
                </div>
              </div>

              <Link to={`/courses/${course.id}`} className="ld-details-link">
                <span>מעבר לפרטי הקורס</span>
                <span>←</span>
              </Link>
            </article>
          ))}
        </div>
        )}
      </section>
    </div>
  );
}