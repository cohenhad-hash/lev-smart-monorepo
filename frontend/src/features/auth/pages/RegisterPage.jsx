import { useState } from "react";
import "./RegisterPage.css";

const initialFormValues = {
  fullName: "",
  email: "",
  password: "",
  confirmPassword: "",
};

export default function RegisterPage() {
  const [formValues, setFormValues] = useState(initialFormValues);
  const [notice, setNotice] = useState("");

  function handleChange(event) {
    const { name, value } = event.target;
    setFormValues((currentValues) => ({ ...currentValues, [name]: value }));
    setNotice("");
  }

  function handleSubmit(event) {
    event.preventDefault();
    setNotice("הטופס נשלח לתצוגה בלבד — הפרטים לא נשלחו לשרת.");
  }

  return (
    <section className="register-page">
      <header className="register-heading">
        <span className="eyebrow">הצעד הראשון שלך</span>
        <h1>יצירת חשבון</h1>
        <p>מלאו את הפרטים כדי להצטרף ל־LEV Smart.</p>
      </header>

      <form className="register-card" onSubmit={handleSubmit}>
        <div className="register-field">
          <label htmlFor="register-full-name">שם מלא</label>
          <input
            autoComplete="name"
            id="register-full-name"
            name="fullName"
            onChange={handleChange}
            type="text"
            value={formValues.fullName}
          />
        </div>

        <div className="register-field">
          <label htmlFor="register-email">אימייל</label>
          <input
            autoComplete="email"
            id="register-email"
            name="email"
            onChange={handleChange}
            type="email"
            value={formValues.email}
          />
        </div>

        <div className="register-field">
          <label htmlFor="register-password">סיסמה</label>
          <input
            autoComplete="new-password"
            id="register-password"
            name="password"
            onChange={handleChange}
            type="password"
            value={formValues.password}
          />
        </div>

        <div className="register-field">
          <label htmlFor="register-confirm-password">אימות סיסמה</label>
          <input
            autoComplete="new-password"
            id="register-confirm-password"
            name="confirmPassword"
            onChange={handleChange}
            type="password"
            value={formValues.confirmPassword}
          />
        </div>

        <button className="register-submit" type="submit">הרשמה</button>
        <p aria-live="polite" className="register-notice" role="status">{notice}</p>
      </form>
    </section>
  );
}
