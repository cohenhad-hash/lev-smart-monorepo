import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getProfile,
  requestEmailChange,
  updateProfile,
  verifyEmailChange,
} from "../services/authService.js";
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
  const [profile, setProfile] = useState(null);
  const [fullName, setFullName] = useState("");
  const [validationMessage, setValidationMessage] = useState("");
  const [requestError, setRequestError] = useState(null);
  const [notice, setNotice] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [emailChangeStep, setEmailChangeStep] = useState(null);
  const [newEmail, setNewEmail] = useState("");
  const [emailCode, setEmailCode] = useState("");
  const [emailChangeError, setEmailChangeError] = useState("");
  const [isEmailChangeLoading, setIsEmailChangeLoading] = useState(false);

  useEffect(() => {
    let isCurrent = true;

    getProfile()
      .then((data) => {
        if (!isCurrent) return;
        if (!data) {
          setRequestError({ message: "לא נמצאו פרטי פרופיל לחשבון הזה." });
          return;
        }
        setProfile(data);
        setFullName(data.fullName || "");
      })
      .catch((error) => {
        if (isCurrent) {
          setRequestError({
            message: error.message || "לא ניתן לטעון את הפרופיל כרגע.",
            status: error.status,
          });
        }
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false);
      });

    return () => {
      isCurrent = false;
    };
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    const validationError = validateFullName(fullName);
    setNotice("");
    setValidationMessage(validationError);
    setRequestError(null);
    if (validationError) return;

    setIsSaving(true);
    try {
      const updatedProfile = await updateProfile({ fullName: fullName.trim() });
      setProfile(updatedProfile);
      setFullName(updatedProfile.fullName);
      setNotice("הפרטים האישיים נשמרו בשרת בהצלחה.");
      saveSessionUser(updatedProfile);
    } catch (error) {
      setRequestError({
        message: error.message || "לא ניתן לשמור את הפרטים כרגע. נסו שוב.",
        status: error.status,
      });
    } finally {
      setIsSaving(false);
    }
  }

  function saveSessionUser(updatedProfile) {
    try {
      sessionStorage.setItem(
        AUTH_USER_KEY,
        JSON.stringify({ ...readStoredUser(), ...updatedProfile })
      );
      return true;
    } catch {
      setRequestError({
        message: "השרת שמר את הפרטים, אך לא ניתן לעדכן את נתוני המשתמש המקומיים.",
      });
      return false;
    }
  }

  function handleNameChange(event) {
    setFullName(event.target.value);
    setValidationMessage("");
    setRequestError(null);
    setNotice("");
  }

  function openEmailChange() {
    setEmailChangeStep("request");
    setNewEmail("");
    setEmailCode("");
    setEmailChangeError("");
    setNotice("");
  }

  function cancelEmailChange() {
    setEmailChangeStep(null);
    setNewEmail("");
    setEmailCode("");
    setEmailChangeError("");
  }

  async function handleEmailRequest(event) {
    event.preventDefault();
    setEmailChangeError("");
    const normalizedEmail = newEmail.trim();
    if (!normalizedEmail) {
      setEmailChangeError("יש להזין כתובת אימייל חדשה.");
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
      setEmailChangeError("כתובת האימייל אינה תקינה.");
      return;
    }

    setIsEmailChangeLoading(true);
    try {
      await requestEmailChange({ newEmail: normalizedEmail });
      setEmailChangeStep("verify");
      setEmailCode("");
    } catch (error) {
      setEmailChangeError(error.message || "לא ניתן לשלוח קוד אימות כרגע.");
    } finally {
      setIsEmailChangeLoading(false);
    }
  }

  async function handleEmailVerify(event) {
    event.preventDefault();
    if (emailCode.length !== 6) {
      setEmailChangeError("יש להזין קוד אימות בן 6 ספרות.");
      return;
    }

    setEmailChangeError("");
    setIsEmailChangeLoading(true);
    try {
      const updatedProfile = await verifyEmailChange({ code: emailCode });
      setProfile(updatedProfile);
      setFullName(updatedProfile.fullName || "");
      const sessionSaved = saveSessionUser(updatedProfile);
      setNotice(
        sessionSaved
          ? "כתובת האימייל עודכנה בהצלחה."
          : "כתובת האימייל עודכנה בשרת בהצלחה."
      );
      cancelEmailChange();
    } catch (error) {
      setEmailChangeError(error.message || "לא ניתן לאמת את הקוד כרגע.");
    } finally {
      setIsEmailChangeLoading(false);
    }
  }

  function handleCodeChange(event) {
    setEmailCode(event.target.value.replace(/\D/g, "").slice(0, 6));
    setEmailChangeError("");
  }

  if (isLoading) {
    return (
      <section className="profile-page" aria-labelledby="profile-title">
        <header className="profile-heading">
          <span className="eyebrow">החשבון שלך</span>
          <h1 id="profile-title">הפרטים האישיים</h1>
        </header>
        <p className="profile-card" role="status" aria-live="polite">
          טוען את פרטי הפרופיל...
        </p>
      </section>
    );
  }

  if (requestError && !profile) {
    return (
      <section className="profile-page" aria-labelledby="profile-title">
        <header className="profile-heading">
          <span className="eyebrow">החשבון שלך</span>
          <h1 id="profile-title">הפרטים האישיים</h1>
        </header>
        <div className="profile-card">
          <p className="profile-error" role="alert">{requestError.message}</p>
          {requestError.status === 401 && (
            <Link className="profile-submit profile-login-link" to="/login">
              מעבר להתחברות
            </Link>
          )}
        </div>
      </section>
    );
  }

  if (!profile) {
    return (
      <section className="profile-page" aria-labelledby="profile-title">
        <header className="profile-heading">
          <span className="eyebrow">החשבון שלך</span>
          <h1 id="profile-title">הפרטים האישיים</h1>
        </header>
        <p className="profile-card" role="status">לא נמצאו פרטי פרופיל להצגה.</p>
      </section>
    );
  }

  return (
    <section className="profile-page" aria-labelledby="profile-title">
      <header className="profile-heading">
        <span className="eyebrow">החשבון שלך</span>
        <h1 id="profile-title">הפרטים האישיים</h1>
        <p>צפייה בפרטי החשבון ועדכון הפרטים האישיים.</p>
      </header>

      <div className="profile-card">
        <div className="profile-details" aria-label="פרטי חשבון">
          <div className="profile-detail">
            <span>כתובת אימייל</span>
            <div className="profile-detail-value">
              <strong dir="ltr">{profile.email || "לא זמין"}</strong>
              <button
                className="profile-inline-action"
                type="button"
                onClick={openEmailChange}
                disabled={isEmailChangeLoading || isSaving}
              >
                שינוי אימייל
              </button>
            </div>
          </div>

          <div className="profile-detail">
            <span>תפקיד</span>
            <strong>{profile.role || "לא זמין"}</strong>
          </div>

          <div className="profile-detail">
            <span>אימות דו-שלבי</span>
            <strong>
              {profile.twoFactorEnabled === true
                ? "מופעל"
                : profile.twoFactorEnabled === false
                  ? "לא מופעל"
                  : "לא זמין"}
            </strong>
          </div>

          <div className="profile-detail profile-name-row">
            <label htmlFor="profile-full-name">שם מלא</label>
            <form className="profile-name-form" noValidate onSubmit={handleSubmit}>
              <div className="profile-name-controls">
                <input
                  id="profile-full-name"
                  name="fullName"
                  type="text"
                  autoComplete="name"
                  maxLength={120}
                  value={fullName}
                  onChange={handleNameChange}
                  aria-invalid={Boolean(validationMessage)}
                  aria-describedby={validationMessage ? "profile-name-error" : undefined}
                  disabled={isSaving || isEmailChangeLoading}
                  required
                />
                <button
                  className="profile-inline-action profile-name-save"
                  type="submit"
                  disabled={isSaving || isEmailChangeLoading}
                >
                  {isSaving ? "שומר..." : "שמירה"}
                </button>
              </div>
              {validationMessage && (
                <p className="profile-error" id="profile-name-error" role="alert">
                  {validationMessage}
                </p>
              )}
            </form>
          </div>
        </div>

        {requestError && <p className="profile-error" role="alert">{requestError.message}</p>}

        {emailChangeStep && (
          <form
            className="profile-email-form"
            noValidate
            onSubmit={emailChangeStep === "request" ? handleEmailRequest : handleEmailVerify}
          >
            <h2>{emailChangeStep === "request" ? "עדכון כתובת אימייל" : "אימות כתובת האימייל"}</h2>
            {emailChangeStep === "request" ? (
              <div className="profile-field">
                <label htmlFor="profile-new-email">כתובת אימייל חדשה</label>
                <input
                  id="profile-new-email"
                  type="email"
                  dir="ltr"
                  autoComplete="email"
                  maxLength={254}
                  value={newEmail}
                  onChange={(event) => {
                    setNewEmail(event.target.value);
                    setEmailChangeError("");
                  }}
                  disabled={isEmailChangeLoading}
                  aria-invalid={Boolean(emailChangeError)}
                  aria-describedby={emailChangeError ? "profile-email-input-error" : undefined}
                  required
                />
              </div>
            ) : (
              <div className="profile-field">
                <label htmlFor="profile-email-code">קוד אימות בן 6 ספרות</label>
                <p className="profile-email-destination" dir="ltr">{newEmail.trim()}</p>
                <input
                  id="profile-email-code"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  pattern="\d{6}"
                  dir="ltr"
                  value={emailCode}
                  onChange={handleCodeChange}
                  disabled={isEmailChangeLoading}
                  aria-invalid={Boolean(emailChangeError)}
                  aria-describedby={emailChangeError ? "profile-email-code-error" : undefined}
                  required
                />
              </div>
            )}

            {emailChangeError && (
              <p
                className="profile-error"
                id={
                  emailChangeStep === "verify"
                    ? "profile-email-code-error"
                    : "profile-email-input-error"
                }
                role="alert"
              >
                {emailChangeError}
              </p>
            )}

            <div className="profile-email-actions">
              <button
                className="profile-submit"
                type="submit"
                disabled={isEmailChangeLoading || (emailChangeStep === "verify" && emailCode.length !== 6)}
              >
                {isEmailChangeLoading
                  ? "שולח..."
                  : emailChangeStep === "request"
                    ? "שליחת קוד אימות"
                    : "אימות ועדכון אימייל"}
              </button>
              <button
                className="profile-cancel-button"
                type="button"
                onClick={cancelEmailChange}
                disabled={isEmailChangeLoading}
              >
                ביטול
              </button>
            </div>
          </form>
        )}

        <p className="profile-notice" aria-live="polite" role="status">{notice}</p>
      </div>
    </section>
  );
}
