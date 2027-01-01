import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import CourseDraftForm from "../../courses/components/CourseDraftForm.jsx";
import CourseStatusControl from "../../courses/components/CourseStatusControl.jsx";
import {
  createCourseDraft,
  listCoursesForUser,
} from "../../courses/services/coursesService.js";

const courseUserId = (import.meta.env.VITE_COURSE_USER_ID || "").trim();

const features = [
  { icon: "▤", title: "קורסים ומטלות", description: "כל חומרי הלימוד והמשימות שלכם במקום אחד.", status: "בקרוב" },
  { icon: "◷", title: "מעקב התקדמות", description: "עקבו אחר ההתקדמות והיעדים הלימודיים שלכם.", status: "בקרוב" },
];

export default function HomePage({ accessToken }) {
  const [courseViewer, setCourseViewer] = useState(null);
  const [courses, setCourses] = useState([]);
  const [isLoadingCourses, setIsLoadingCourses] = useState(Boolean(courseUserId));
  const [courseError, setCourseError] = useState("");

  useEffect(() => {
    if (!courseUserId) return undefined;
    let active = true;
    listCoursesForUser(courseUserId)
      .then((result) => {
        if (!active) return;
        setCourseViewer(result.user);
        setCourses(result.courses);
      })
      .catch((error) => {
        if (active) setCourseError(error.message || "לא ניתן לטעון את הקורסים.");
      })
      .finally(() => {
        if (active) setIsLoadingCourses(false);
      });
    return () => {
      active = false;
    };
  }, []);

  function addCourse(course) {
    setCourses((current) => [...current, course]);
  }

  function replaceCourse(updatedCourse) {
    setCourses((current) => current.map((course) =>
      course.course_id === updatedCourse.course_id ? updatedCourse : course
    ));
  }

  return (
    <div className="page home-page">
      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow"><span className="eyebrow-dot" /> סביבת הלמידה שלך</span>
          <h1>הלמידה שלך.<br /><span>בדרך חכמה יותר.</span></h1>
          <p>ברוכים הבאים ל־LEV Smart – המקום שבו כלים חכמים עוזרים לכם ללמוד, להתארגן ולהתקדם.</p>
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
            <Link to="/student-dashboard" className="primary-button">
              <span>כניסה ללוח הבקרה לסטודנט</span>
              <span>←</span>
            </Link>
            <Link to="/chat" className="primary-button">
              <span>מתחילים לדבר עם עוזר ה־AI</span>
              <span>←</span>
            </Link>
          </div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="orbit orbit-one" /><div className="orbit orbit-two" />
          <div className="hero-glow"><span className="hero-spark">✦</span><span className="hero-book">▤</span><span className="hero-small-spark">✧</span></div>
          <div className="floating-card floating-card-top">✦ למידה חכמה</div>
          <div className="floating-card floating-card-bottom">הצעד הבא שלך מתחיל כאן</div>
        </div>
      </section>

      <nav aria-label="קורסים">
        <Link to="/courses/mine" className="primary-button">הקורסים שלי</Link>
        <Link to="/courses/student-picker" className="primary-button">הוספת סטודנטים</Link>
      </nav>

      <section className="section-heading">
        <div><span className="eyebrow">הכלים שלך</span><h2>מה תרצו לעשות היום?</h2></div>
        <span className="section-caption">היכולות של LEV Smart</span>
      </section>

      <section className="ai-entry-card">
        <div className="ai-entry-icon">✦</div>
        <div className="ai-entry-copy">
          <span className="status status-live">זמין עכשיו</span>
          <h2>AI Study Assistant</h2>
          <p>כל כלי ה־AI במקום אחד: שיחה עם עוזר הלמידה, היסטוריית שיחות והערכת עבודות לפי קריטריונים.</p>
          <div className="ai-entry-actions">
            <Link to="/ai/chat" className="primary-button">פתיחת עוזר AI <span>←</span></Link>
            <Link to="/ai/evaluate" className="text-link">להערכת עבודה</Link>
            <Link to="/ai/explain" className="text-link">להסבר משוב</Link>
          </div>
        </div>
        <div className="ai-entry-features">
          <span>✦ צ׳אט לימודי</span><span>◷ היסטוריית שיחות</span><span>✓ הערכת עבודות</span>
        </div>
      </section>

      <section className="feature-grid secondary-feature-grid">
        {features.map((feature) => (
          <article className="feature-card" key={feature.title}>
            <div className="feature-card-top"><span className="feature-icon">{feature.icon}</span><span className="status">{feature.status}</span></div>
            <h3>{feature.title}</h3><p>{feature.description}</p><span className="coming-soon">נוסיף בהמשך</span>
          </article>
        ))}
      </section>
      <section className="courses-section" aria-labelledby="courses-heading">
        <div className="section-heading">
          <div><span className="eyebrow">ניהול וצפייה</span><h2 id="courses-heading">הקורסים שלי</h2></div>
        </div>
        {!courseUserId && (
          <p className="course-message" role="status">
            יש להגדיר VITE_COURSE_USER_ID בקובץ הסביבה כדי לטעון קורסים.
          </p>
        )}
        {isLoadingCourses && <p className="course-message" role="status">טוען קורסים...</p>}
        {courseError && <p className="course-publish-error" role="alert">{courseError}</p>}
        {!isLoadingCourses && !courseError && courseUserId && courses.length === 0 && (
          <p className="course-message">לא נמצאו קורסים שזמינים למשתמש הזה.</p>
        )}
        {courses.map((course) => (
          <CourseStatusControl
            key={course.course_id}
            course={course}
            user={courseViewer}
            accessToken={accessToken}
            onCourseStatusUpdated={replaceCourse}
          />
        ))}
        {courseViewer?.role === "lecturer" && (
          <CourseDraftForm
            onSave={(courseData) => createCourseDraft(courseViewer.id, courseData)}
            onCourseCreated={addCourse}
          />
        )}
      </section>
      <section className="home-tip">
        <span className="tip-icon">✧</span>
        <div><strong>טיפ קטן להתחלה</strong><p>אפשר לבקש מעוזר ה־AI להסביר נושא, לתת דוגמאות או לעזור להבין שאלה.</p></div>
        <Link to="/ai/chat" className="tip-link">נסו עכשיו ←</Link>
      </section>
    </div>
  );
}