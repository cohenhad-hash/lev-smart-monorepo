import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { getStudentGradesData } from "../services/studentGradesService.js";
import "./StudentGradeAnalytics.css";

function formatDate(dateStr) {
  const [year, month, day] = dateStr.split("-");
  return `${day}/${month}/${year}`;
}

export default function StudentGradeAnalyticsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedCourse, setSelectedCourse] = useState("ALL");
  const [selectedGrade, setSelectedGrade] = useState(null);

  useEffect(() => {
    let isMounted = true;

    async function loadGrades() {
      try {
        const result = await getStudentGradesData();
        if (isMounted) {
          setData(result);
        }
      } catch {
        if (isMounted) {
          setError("לא ניתן לטעון את נתוני הציונים כרגע.");
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    }

    loadGrades();
    return () => {
      isMounted = false;
    };
  }, []);

  const courses = useMemo(() => {
    if (!data?.grades) return [];
    const map = new Map();
    data.grades.forEach((g) => {
      if (!map.has(g.courseCode)) {
        map.set(g.courseCode, g.courseTitle);
      }
    });
    return Array.from(map.entries()).map(([code, title]) => ({ code, title }));
  }, [data]);

  const filteredGrades = useMemo(() => {
    if (!data?.grades) return [];
    const list =
      selectedCourse === "ALL"
        ? data.grades
        : data.grades.filter((g) => g.courseCode === selectedCourse);
    return [...list].sort((a, b) => new Date(a.date) - new Date(b.date));
  }, [data, selectedCourse]);

  const averageGrade = useMemo(() => {
    if (filteredGrades.length === 0) return 0;
    const sum = filteredGrades.reduce((acc, item) => acc + item.grade, 0);
    return (sum / filteredGrades.length).toFixed(1);
  }, [filteredGrades]);

  const highestGrade = useMemo(() => {
    if (filteredGrades.length === 0) return 0;
    return Math.max(...filteredGrades.map((item) => item.grade));
  }, [filteredGrades]);

  // SVG line chart dimensions
  const chartWidth = 680;
  const chartHeight = 220;
  const paddingX = 48;
  const paddingY = 28;

  const chartPoints = useMemo(() => {
    if (filteredGrades.length === 0) return [];
    const usableW = chartWidth - paddingX * 2;
    const usableH = chartHeight - paddingY * 2;

    return filteredGrades.map((item, idx) => {
      const x =
        filteredGrades.length === 1
          ? chartWidth / 2
          : paddingX + (idx / (filteredGrades.length - 1)) * usableW;
      const y = paddingY + ((100 - item.grade) / 100) * usableH;
      return { ...item, x, y };
    });
  }, [filteredGrades]);

  const polylinePoints = chartPoints.map((p) => `${p.x},${p.y}`).join(" ");

  if (loading) {
    return (
      <div className="grades-page" dir="rtl">
        <p className="grades-status">טוען נתוני ציונים...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="grades-page" dir="rtl">
        <p className="grades-status grades-error">{error}</p>
      </div>
    );
  }

  return (
    <div className="grades-page" dir="rtl">
      <header className="grades-header">
        <div>
          <Link to="/student-dashboard" className="back-link">
            → חזרה ללוח הבקרה לסטודנט
          </Link>
          <h1>ניתוח ציונים אישי</h1>
          <p className="grades-subtitle">
            שלום {data.studentName}, כאן תוכלי לעקוב אחר ממוצע הציונים, המגמה לאורך זמן והמשוב לכל מטלה.
          </p>
        </div>

        <div className="filter-box">
          <label htmlFor="course-filter">סינון לפי קורס:</label>
          <select
            id="course-filter"
            value={selectedCourse}
            onChange={(e) => setSelectedCourse(e.target.value)}
          >
            <option value="ALL">כל הקורסים</option>
            {courses.map((c) => (
              <option key={c.code} value={c.code}>
                {c.title} ({c.code})
              </option>
            ))}
          </select>
        </div>
      </header>

      {/* KPI Summary Cards */}
      <section className="kpi-grid">
        <div className="kpi-card">
          <span className="kpi-label">ממוצע ציונים</span>
          <strong className="kpi-value">{averageGrade}</strong>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">ציון גבוה ביותר</span>
          <strong className="kpi-value">{highestGrade}</strong>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">מספר מטלות מדורגות</span>
          <strong className="kpi-value">{filteredGrades.length}</strong>
        </div>
      </section>

      {/* Line Chart: Grade Progression Over Time */}
      <section className="chart-section">
        <h2>התפתחות ציונים לאורך זמן</h2>
        {chartPoints.length === 0 ? (
          <p className="empty-msg">אין עדיין ציונים להצגה עבור הבחירה הנוכחית.</p>
        ) : (
          <div className="chart-wrapper">
            <svg viewBox={`0 0 ${chartWidth} ${chartHeight}`} className="grades-chart">
              {[0, 25, 50, 75, 100].map((val) => {
                const y = paddingY + ((100 - val) / 100) * (chartHeight - paddingY * 2);
                return (
                  <g key={val}>
                    <line
                      x1={paddingX}
                      y1={y}
                      x2={chartWidth - paddingX}
                      y2={y}
                      stroke="#e5e7eb"
                      strokeDasharray="4 4"
                    />
                    <text x={paddingX - 10} y={y + 4} textAnchor="end" fontSize="11" fill="#6b7280">
                      {val}
                    </text>
                  </g>
                );
              })}

              {chartPoints.length > 1 && (
                <polyline
                  fill="none"
                  stroke="#2563eb"
                  strokeWidth="3"
                  points={polylinePoints}
                />
              )}

              {chartPoints.map((p) => (
                <g key={p.id} className="chart-point" onClick={() => setSelectedGrade(p)}>
                  <circle cx={p.x} cy={p.y} r="6" fill="#2563eb" stroke="#fff" strokeWidth="2" />
                  <text x={p.x} y={p.y - 12} textAnchor="middle" fontSize="11" fontWeight="bold" fill="#1e3a8a">
                    {p.grade}
                  </text>
                  <text
                    x={p.x}
                    y={chartHeight - 6}
                    textAnchor="middle"
                    fontSize="10"
                    fill="#4b5563"
                  >
                    {formatDate(p.date)}
                  </text>
                </g>
              ))}
            </svg>
          </div>
        )}
      </section>

      {/* Grades Table */}
      <section className="table-section">
        <h2>פירוט ציונים לפי קורס ומטלה</h2>
        <div className="table-wrapper">
          <table className="grades-table">
            <thead>
              <tr>
                <th>קורס</th>
                <th>מטלה</th>
                <th>תאריך</th>
                <th>ציון</th>
                <th>פעולות</th>
              </tr>
            </thead>
            <tbody>
              {filteredGrades.map((item) => (
                <tr key={item.id}>
                  <td>
                    {item.courseTitle} <span className="course-code">({item.courseCode})</span>
                  </td>
                  <td>{item.assignmentTitle}</td>
                  <td>{formatDate(item.date)}</td>
                  <td>
                    <span className="grade-badge">{item.grade}</span>
                  </td>
                  <td className="actions-cell">
                    <button
                      type="button"
                      className="feedback-btn"
                      onClick={() => setSelectedGrade(item)}
                    >
                      הצג משוב
                    </button>
                    <Link
                      to={`/assignments/${item.assignmentId}`}
                      className="assignment-link"
                    >
                      לפרטי המטלה ←
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Feedback Drawer / Modal */}
      {selectedGrade && (
        <div className="feedback-modal-backdrop" onClick={() => setSelectedGrade(null)}>
          <div className="feedback-modal" onClick={(e) => e.stopPropagation()}>
            <h3>{selectedGrade.assignmentTitle}</h3>
            <p className="modal-meta">
              {selectedGrade.courseTitle} ({selectedGrade.courseCode}) • ציון:{" "}
              <strong>{selectedGrade.grade}</strong>
            </p>
            <div className="modal-feedback-box">
              <strong>משוב המרצה:</strong>
              <p>{selectedGrade.feedback}</p>
            </div>
            <div className="modal-actions">
              <Link
                to={`/assignments/${selectedGrade.assignmentId}`}
                className="assignment-link-primary"
              >
                מעבר מלא לפרטי המטלה
              </Link>
              <button
                type="button"
                className="close-btn"
                onClick={() => setSelectedGrade(null)}
              >
                סגירה
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}