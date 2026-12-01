import { useId } from "react";
import "./RoleSelector.css";

const ROLE_LABELS = {
  user: "משתמש",
  student: "סטודנט",
  lecturer: "מרצה",
  admin: "מנהל מערכת",
};

export default function RoleSelector({
  role = "",
  canChangeRole = false,
  loading = false,
  error = "",
  onRoleChange,
}) {
  const selectId = useId();

  if (loading) {
    return <p className="role-selector__state" role="status">טוען תפקיד...</p>;
  }

  if (error) {
    return <p className="role-selector__state role-selector__state--error" role="alert">{error}</p>;
  }

  if (role && !Object.prototype.hasOwnProperty.call(ROLE_LABELS, role)) {
    return <p className="role-selector__state role-selector__state--error" role="alert">התפקיד שהתקבל אינו מוכר.</p>;
  }

  if (canChangeRole && typeof onRoleChange !== "function") {
    return <p className="role-selector__state role-selector__state--error" role="alert">שינוי התפקיד אינו זמין כרגע.</p>;
  }

  if (!role && !canChangeRole) {
    return (
      <div className="role-selector">
        <span className="role-selector__label">תפקיד</span>
        <p className="role-selector__state">לא הוגדר תפקיד.</p>
      </div>
    );
  }

  return (
    <div className="role-selector">
      {canChangeRole ? (
        <>
          <label className="role-selector__label" htmlFor={selectId}>תפקיד</label>
          <select
            className="role-selector__control"
            id={selectId}
            value={role}
            onChange={(event) => onRoleChange(event.target.value)}
          >
            {!role && <option value="" disabled>בחירת תפקיד</option>}
            {Object.entries(ROLE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </>
      ) : (
        <>
          <span className="role-selector__label">תפקיד</span>
          <p className="role-selector__value">{ROLE_LABELS[role]}</p>
        </>
      )}
    </div>
  );
}
