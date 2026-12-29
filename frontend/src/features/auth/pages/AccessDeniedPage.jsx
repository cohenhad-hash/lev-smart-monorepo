import { Link, useNavigate } from "react-router-dom";
import "./AccessDeniedPage.css";

export default function AccessDeniedPage() {
  const navigate = useNavigate();

  function goBack() {
    navigate(window.history.state?.idx > 0 ? -1 : "/");
  }

  return (
    <section className="page access-denied-page" aria-labelledby="access-denied-title">
      <div className="access-denied-card">
        <div className="access-denied-code" aria-hidden="true">403</div>
        <span className="eyebrow">LEV SMART</span>
        <h1 id="access-denied-title">הגישה נדחתה</h1>
        <p>
          אין לך הרשאה לצפות בעמוד הזה או לבצע את הפעולה שביקשת.
          אם לדעתך זו טעות, פנה/י למנהל המערכת.
        </p>
        <div className="access-denied-actions">
          <Link className="primary-button" to="/">חזרה לדף הבית</Link>
          <button className="secondary-button" onClick={goBack} type="button">
            חזור אחורה
          </button>
        </div>
      </div>
    </section>
  );
}
