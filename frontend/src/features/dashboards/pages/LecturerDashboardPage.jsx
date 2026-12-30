import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getCourseAnalytics,
  getLecturerDashboardData,
} from "../services/lecturerDashboardService.js";
import "./LecturerDashboard.css";

export default function LecturerDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [authExpired, setAuthExpired] = useState(false);
  const [serverUnavailable, setServerUnavailable] = useState(false);
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [selectedAssignmentId, setSelectedAssignmentId] = useState("");
  const [analytics, setAnalytics] = useState(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [analyticsError, setAnalyticsError] = useState("");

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

  useEffect(() => {
    if (!data?.courses?.length) {
      setSelectedCourseId("");
      setSelectedAssignmentId("");
      setAnalytics(null);
      return;
    }
    setSelectedCourseId((current) =>
      data.courses.some((course) => course.id === current)
        ? current
        : data.courses[0].id
    );
  }, [data]);

  useEffect(() => {
    if (!selectedCourseId) return;
    let active = true;

    async function loadAnalytics() {
      setAnalyticsLoading(true);
      setAnalyticsError("");
      try {
        const result = await getCourseAnalytics(
          selectedCourseId,
          selectedAssignmentId || undefined
        );
        if (active) setAnalytics(result);
      } catch (err) {
        if (active) {
          setAnalytics(null);
          setAnalyticsError(err?.message || "לא ניתן לטעון נתוני ניתוח.");
          if (err?.status === 401 || err?.status === 403) setAuthExpired(true);
          if (err?.status === 503) setServerUnavailable(true);
        }
      } finally {
        if (active) setAnalyticsLoading(false);
      }
    }

    loadAnalytics();
    return () => {
      active = false;
    };
  }, [selectedCourseId, selectedAssignmentId]);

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

      <section className="ld-analytics-section" aria-label="ניתוח נתוני קורס">
        <div className="ld-section-header">
          <h2>ניתוח נתוני קורס</h2>
        </div>

        {data.courses.length === 0 ? (
          <div className="ld-state-box">אין נתונים לניתוח כרגע.</div>
        ) : (
          <>
            <div className="ld-analytics-filters">
              <label>
                קורס
                <select
                  value={selectedCourseId}
                  onChange={(event) => {
                    setSelectedCourseId(event.target.value);
                    setSelectedAssignmentId("");
                  }}
                >
                  {data.courses.map((course) => (
                    <option key={course.id} value={course.id}>
                      {course.code ? `${course.code} · ${course.title}` : course.title}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                מטלה
                <select
                  value={selectedAssignmentId}
                  onChange={(event) => setSelectedAssignmentId(event.target.value)}
                  disabled={analyticsLoading || !analytics?.assignments?.length}
                >
                  <option value="">כל המטלות</option>
                  {(analytics?.assignments || []).map((assignment) => (
                    <option key={assignment.assignment_id} value={assignment.assignment_id}>
                      {assignment.title}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {analyticsLoading && (
              <div className="ld-state-box">טוען נתוני ניתוח...</div>
            )}

            {!analyticsLoading && analyticsError && (
              <div className="ld-state-box" role="alert">{analyticsError}</div>
            )}

            {!analyticsLoading && !analyticsError && analytics && (
              analytics.assignments.length === 0 ||
              analytics.overall_average_grade === null
            ) ? (
              <div className="ld-state-box">אין נתונים לניתוח עבור הבחירה הנוכחית.</div>
            ) : null}

            {!analyticsLoading && !analyticsError && analytics &&
              analytics.assignments.length > 0 &&
              analytics.overall_average_grade !== null && (
              <div className="ld-analytics-content">
                <div className="ld-metrics">
                  <div>
                    <span className="ld-metric-value">
                      {analytics.overall_average_grade}
                    </span>
                    <span className="ld-metric-label">ממוצע ציונים</span>
                  </div>
                  <div>
                    <span className="ld-metric-value">
                      {analytics.assignments.reduce(
                        (sum, assignment) => sum + assignment.submission_percentage,
                        0
                      ) / analytics.assignments.length}%
                    </span>
                    <span className="ld-metric-label">אחוז הגשה ממוצע</span>
                  </div>
                  <div>
                    <span className="ld-metric-value">
                      {analytics.total_students}
                    </span>
                    <span className="ld-metric-label">סטודנטים</span>
                  </div>
                </div>

                <div className="ld-distribution">
                  <h3>התפלגות ציונים</h3>
                  <div className="ld-distribution-bars">
                    {analytics.overall_grade_distribution.map((bin) => (
                      <div className="ld-distribution-row" key={bin.label}>
                        <span>{bin.label}</span>
                        <div className="ld-progress-track">
                          <div
                            className="ld-progress-fill"
                            style={{ width: `${bin.percentage}%` }}
                          />
                        </div>
                        <span>{bin.count} ({bin.percentage}%)</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}