import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { verifyOtpCode } from "../services/authService.js";
import { getRoleDestination, getRoleRedirectNotice } from "../services/roleDestination.js";
import "./OtpVerifyPage.css";

const PENDING_2FA_EMAIL_KEY = "lev_smart_pending_2fa_email";
const LECTURER_DASHBOARD_AVAILABLE = false;

export default function OtpVerifyPage() {
  const location = useLocation();
  const navigate = useNavigate();

  const email =
    location.state?.email || sessionStorage.getItem(PENDING_2FA_EMAIL_KEY) || "";

  const [code, setCode] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!email) {
    return <Navigate to="/login" replace />;
  }

  function handleCodeChange(event) {
    const digitsOnly = event.target.value.replace(/\D/g, "").slice(0, 6);
    setCode(digitsOnly);
    setErrorMessage("");
  }

  async function handleSubmit(event) {
    event.preventDefault();

    if (code.length !== 6) {
      setErrorMessage("יש להזין קוד אימות בן 6 ספרות.");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage("");

    try {
      const result = await verifyOtpCode({ email, code });
      sessionStorage.removeItem(PENDING_2FA_EMAIL_KEY);
      const role = result?.user?.role;
      const notice = getRoleRedirectNotice(role, LECTURER_DASHBOARD_AVAILABLE);
      if (notice) window.alert(notice);
      navigate(getRoleDestination(role, LECTURER_DASHBOARD_AVAILABLE), { replace: true });
    } catch (error) {
      setErrorMessage(error.message || "קוד האימות שגוי או שפג תוקפו.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="page otp-page">
      <section className="otp-card" aria-labelledby="otp-title">
        <Link to="/login" className="otp-back-link">
          ← חזרה למסך ההתחברות
        </Link>
        <div className="otp-icon" aria-hidden="true">
          2FA
        </div>
        <span className="otp-eyebrow">אימות דו-שלבי</span>
        <h1 id="otp-title">הזנת קוד אימות</h1>
        <p className="otp-description">
          הזינו את קוד האימות החד-פעמי בן 6 הספרות שנשלח עבור{" "}
          <span className="otp-email-highlight">{email}</span>.
        </p>

        <form className="otp-form" noValidate onSubmit={handleSubmit}>
          <div className="otp-field">
            <label htmlFor="otp-code">קוד אימות (6 ספרות)</label>
            <input
              id="otp-code"
              name="otpCode"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              pattern="\d{6}"
              placeholder="••••••"
              className="otp-code-input"
              aria-invalid={Boolean(errorMessage)}
              aria-describedby={errorMessage ? "otp-error-message" : undefined}
              value={code}
              onChange={handleCodeChange}
              disabled={isSubmitting}
              required
            />
          </div>

          <button
            className="otp-submit"
            type="submit"
            disabled={isSubmitting || code.length !== 6}
          >
            {isSubmitting ? "מאמת קוד..." : "אימות והמשך למערכת"}
          </button>

          {errorMessage && (
            <p className="otp-error" id="otp-error-message" role="alert">
              {errorMessage}
            </p>
          )}
        </form>
      </section>
    </div>
  );
}
