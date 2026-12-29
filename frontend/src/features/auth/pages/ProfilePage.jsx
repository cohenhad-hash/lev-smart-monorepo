import { useState } from "react";
import "./ProfilePage.css";

const AUTH_USER_KEY = "lev_smart_user";

function readStoredUser() {
  try {
    const storedUser = sessionStorage.getItem(AUTH_USER_KEY);
    return storedUser ? JSON.parse(storedUser) : {};
  } catch {
    return {};
  }
}

function validateFullName(fullName) {
  const trimmedName = fullName.trim();
  if (!trimmedName) return "יש להזין שם מלא.";
  if (trimmedName.length > 120) return "השם המלא יכול להכיל עד 120 תווים.";
  return "";
}

export default function ProfilePage() {
  const user = readStoredUser();
  const [fullName, setFullName] = useState(user.fullName || "");
  const [errorMessage, setErrorMessage] = useState("");
  const [notice, setNotice] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  function handleSubmit(event) {
    event.preventDefault();
    const validationError = validateFullName(fullName);
    setNotice("");
    setErrorMessage(validationError);
    if (validationError) return;

    setIsSaving(true);
    window.setTimeout(() => {
      try {
        sessionStorage.setItem(
          AUTH_USER_KEY,
          JSON.stringify({ ...user, fullName: fullName.trim() })
        );
        setNotice("השם נשמר בתצוגה המקומית בלבד. השינוי עדיין לא נשלח לשרת.");
      } catch {
        setErrorMessage("לא ניתן לשמור את השם במכשיר. אפשר לנסות שוב.");
      } finally {
        setIsSaving(false);
      }
    }, 300);
  }

  function handleNameChange(event) {
    setFullName(event.target.value);
    setErrorMessage("");
    setNotice("");
  }

  return (
    <section className="profile-page" aria-labelledby="profile-title">
      <header className="profile-heading">
        <span className="eyebrow">החשבון שלך</span>
        <h1 id="profile-title">הפרטים האישיים</h1>
        <p>צפייה בפרטי החשבון ועדכון השם המלא.</p>
      </header>

      <form className="profile-card" noValidate onSubmit={handleSubmit}>
        <div className="profile-details" aria-label="פרטי חשבון לקריאה בלבד">
          <div className="profile-detail">
            <span>כתובת אימייל</span>
            <strong dir="ltr">{user.email || "לא זמין"}</strong>
          </div>
          <div className="profile-detail">
            <span>תפקיד</span>
            <strong>{user.role || "לא זמין"}</strong>
          </div>
          <div className="profile-detail">
            <span>אימות דו-שלבי</span>
            <strong>{user.twoFactorEnabled === true ? "מופעל" : user.twoFactorEnabled === false ? "לא מופעל" : "לא זמין"}</strong>
          </div>
        </div>

        <div className="profile-field">
          <label htmlFor="profile-full-name">שם מלא</label>
          <input
            id="profile-full-name"
            name="fullName"
            type="text"
            autoComplete="name"
            maxLength={120}
            value={fullName}
            onChange={handleNameChange}
            aria-invalid={Boolean(errorMessage)}
            aria-describedby={errorMessage ? "profile-name-error" : undefined}
            disabled={isSaving}
            required
          />
          {errorMessage && (
            <p className="profile-error" id="profile-name-error" role="alert">
              {errorMessage}
            </p>
          )}
        </div>

        <button className="profile-submit" type="submit" disabled={isSaving}>
          {isSaving ? "שומר..." : "שמירת שינויים"}
        </button>
        <p className="profile-notice" aria-live="polite" role="status">{notice}</p>
      </form>
    </section>
  );
}
