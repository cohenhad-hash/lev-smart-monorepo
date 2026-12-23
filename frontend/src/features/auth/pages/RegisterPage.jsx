import { useState } from "react";
import "./RegisterPage.css";

const initialFormValues = {
  fullName: "",
  email: "",
  password: "",
  confirmPassword: "",
};

function validateForm(formValues) {
  const errors = {};

  if (!formValues.fullName.trim()) {
    errors.fullName = "יש להזין שם מלא.";
  }

  if (!formValues.email.trim()) {
    errors.email = "יש להזין כתובת אימייל.";
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formValues.email.trim())) {
    errors.email = "כתובת האימייל אינה תקינה.";
  }

  if (!formValues.password) {
    errors.password = "יש להזין סיסמה.";
  } else if (
    formValues.password.length < 8 ||
    !/\p{L}/u.test(formValues.password) ||
    !/\d/.test(formValues.password)
  ) {
    errors.password = "הסיסמה חייבת להכיל לפחות 8 תווים, כולל אותיות ומספרים.";
  }

  if (!formValues.confirmPassword) {
    errors.confirmPassword = "יש לאמת את הסיסמה.";
  } else if (formValues.confirmPassword !== formValues.password) {
    errors.confirmPassword = "אימות הסיסמה אינו תואם לסיסמה.";
  }

  return errors;
}

export default function RegisterPage() {
  const [formValues, setFormValues] = useState(initialFormValues);
  const [hasAttemptedSubmit, setHasAttemptedSubmit] = useState(false);
  const [notice, setNotice] = useState("");
  const errors = hasAttemptedSubmit ? validateForm(formValues) : {};

  function handleChange(event) {
    const { name, value } = event.target;
    setFormValues((currentValues) => ({ ...currentValues, [name]: value }));
    setNotice("");
  }

  function handleSubmit(event) {
    event.preventDefault();
    setHasAttemptedSubmit(true);

    if (Object.keys(validateForm(formValues)).length > 0) {
      setNotice("");
      return;
    }

    setNotice("הטופס נשלח לתצוגה בלבד — הפרטים לא נשלחו לשרת.");
  }

  return (
    <section className="register-page">
      <header className="register-heading">
        <span className="eyebrow">הצעד הראשון שלך</span>
        <h1>יצירת חשבון</h1>
        <p>מלאו את הפרטים כדי להצטרף ל־LEV Smart.</p>
      </header>

      <form className="register-card" noValidate onSubmit={handleSubmit}>
        <div className="register-field">
          <label htmlFor="register-full-name">שם מלא</label>
          <input
            autoComplete="name"
            aria-describedby={errors.fullName ? "register-full-name-error" : undefined}
            aria-invalid={Boolean(errors.fullName)}
            id="register-full-name"
            name="fullName"
            onChange={handleChange}
            required
            type="text"
            value={formValues.fullName}
          />
          {errors.fullName && (
            <p className="register-error" id="register-full-name-error" role="alert">
              {errors.fullName}
            </p>
          )}
        </div>

        <div className="register-field">
          <label htmlFor="register-email">אימייל</label>
          <input
            autoComplete="email"
            aria-describedby={errors.email ? "register-email-error" : undefined}
            aria-invalid={Boolean(errors.email)}
            id="register-email"
            name="email"
            onChange={handleChange}
            required
            type="email"
            value={formValues.email}
          />
          {errors.email && (
            <p className="register-error" id="register-email-error" role="alert">
              {errors.email}
            </p>
          )}
        </div>

        <div className="register-field">
          <label htmlFor="register-password">סיסמה</label>
          <input
            autoComplete="new-password"
            aria-describedby={errors.password ? "register-password-error" : undefined}
            aria-invalid={Boolean(errors.password)}
            id="register-password"
            name="password"
            onChange={handleChange}
            required
            type="password"
            value={formValues.password}
          />
          {errors.password && (
            <p className="register-error" id="register-password-error" role="alert">
              {errors.password}
            </p>
          )}
        </div>

        <div className="register-field">
          <label htmlFor="register-confirm-password">אימות סיסמה</label>
          <input
            autoComplete="new-password"
            aria-describedby={
              errors.confirmPassword ? "register-confirm-password-error" : undefined
            }
            aria-invalid={Boolean(errors.confirmPassword)}
            id="register-confirm-password"
            name="confirmPassword"
            onChange={handleChange}
            required
            type="password"
            value={formValues.confirmPassword}
          />
          {errors.confirmPassword && (
            <p
              className="register-error"
              id="register-confirm-password-error"
              role="alert"
            >
              {errors.confirmPassword}
            </p>
          )}
        </div>

        <button className="register-submit" type="submit">הרשמה</button>
        <p aria-live="polite" className="register-notice" role="status">{notice}</p>
      </form>
    </section>
  );
}
