import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { loginUser } from "../services/authService.js";
import { getRoleDestination, getRoleRedirectNotice } from "../services/roleDestination.js";
import "./LoginPage.css";

const PENDING_2FA_EMAIL_KEY = "lev_smart_pending_2fa_email";
const LECTURER_DASHBOARD_AVAILABLE = false;

export default function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmedEmail = email.trim();

    if (!trimmedEmail || !password) {
      setErrorMessage("יש להזין אימייל וסיסמה.");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage("");

    try {
      const result = await loginUser({ email: trimmedEmail, password });

      if (result?.requiresTwoFactor) {
        sessionStorage.setItem(PENDING_2FA_EMAIL_KEY, trimmedEmail);
        navigate("/verify-otp", {
          state: { email: trimmedEmail },
        });
        return;
      }

      const role = result?.user?.role;
      const notice = getRoleRedirectNotice(role, LECTURER_DASHBOARD_AVAILABLE);
      if (notice) window.alert(notice);
      navigate(getRoleDestination(role, LECTURER_DASHBOARD_AVAILABLE), { replace: true });
    } catch (error) {
      setErrorMessage(error.message || "אירעה שגיאה בהתחברות.");
    } finally {
      setIsSubmitting(false);
    }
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
                setErrorMessage("");
              }}
              disabled={isSubmitting}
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
                setErrorMessage("");
              }}
              disabled={isSubmitting}
              required
            />
          </div>
          <button className="login-submit" type="submit" disabled={isSubmitting}>
            {isSubmitting ? "מתחבר..." : "התחברות"}
          </button>
          {errorMessage && (
            <p className="login-notice" role="alert">
              {errorMessage}
            </p>
          )}
        </form>
      </section>
    </div>
  );
}
