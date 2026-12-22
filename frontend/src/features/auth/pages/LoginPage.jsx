import { useState } from "react";
import { Link } from "react-router-dom";
import "./LoginPage.css";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [notice, setNotice] = useState("");

  function handleSubmit(event) {
    event.preventDefault();
    setNotice("זהו טופס הדגמה בלבד — לא בוצעה התחברות.");
  }

  return (
    <div className="page login-page">
      <section className="login-card" aria-labelledby="login-title">
        <Link to="/" className="login-back-link">← חזרה לדף הבית</Link>
        <div className="login-icon" aria-hidden="true">ל</div>
        <span className="login-eyebrow">LEV SMART</span>
        <h1 id="login-title">שמחים לראות אותך שוב</h1>
        <p className="login-description">התחברו לחשבון כדי להמשיך ללמוד.</p>

        <form className="login-form" onSubmit={handleSubmit}>
          <div className="login-field">
            <label htmlFor="login-email">כתובת אימייל</label>
            <input
              id="login-email"
              type="email"
              name="email"
              autoComplete="username"
              placeholder="name@example.com"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                setNotice("");
              }}
              required
            />
          </div>
          <div className="login-field">
            <label htmlFor="login-password">סיסמה</label>
            <input
              id="login-password"
              type="password"
              name="password"
              autoComplete="current-password"
              placeholder="הקלידו את הסיסמה"
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
                setNotice("");
              }}
              required
            />
          </div>
          <button className="login-submit" type="submit">התחברות</button>
          {notice && <p className="login-notice" role="status">{notice}</p>}
        </form>

        <p className="login-demo-note">התחברות לחשבון תתווסף בהמשך.</p>
      </section>
    </div>
  );
}
