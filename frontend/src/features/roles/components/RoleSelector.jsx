import { useId } from "react";
import "./RoleSelector.css";

const ROLE_OPTIONS = [
  {
    value: "user",
    label: "משתמש",
    description: "תפקיד כללי של משתמש/ת במערכת.",
    icon: "●",
  },
  {
    value: "student",
    label: "סטודנט",
    description: "תפקיד למשתמש/ת המשויך/ת ללימודים.",
    icon: "▤",
  },
  {
    value: "lecturer",
    label: "מרצה",
    description: "תפקיד למשתמש/ת המשויך/ת להוראה.",
    icon: "▧",
  },
  {
    value: "admin",
    label: "מנהל מערכת",
    description: "תפקיד מנהל/ת מערכת.",
    icon: "⚙",
  },
];

function RoleState({ variant, icon, title, children }) {
  return (
    <div className={`role-selector__state role-selector__state--${variant}`} role={variant === "error" ? "alert" : "status"}>
      <span className="role-selector__state-icon" aria-hidden="true">{icon}</span>
      <div className="role-selector__state-copy">
        <strong>{title}</strong>
        {children && <p>{children}</p>}
      </div>
    </div>
  );
}

export default function RoleSelector({
  role = "",
  canChangeRole = false,
  loading = false,
  error = "",
  onRoleChange,
}) {
  const radioGroupId = useId();

  if (loading) {
    return (
      <RoleState variant="loading" icon={<span className="role-selector__spinner" />} title="טוען תפקיד">
        הנתונים יופיעו כאן בעוד רגע.
      </RoleState>
    );
  }

  if (error) {
    return (
      <RoleState variant="error" icon="!" title="לא ניתן לטעון את התפקיד">
        {error}
      </RoleState>
    );
  }

  const selectedRole = ROLE_OPTIONS.find((option) => option.value === role);

  if (role && !selectedRole) {
    return (
      <RoleState variant="error" icon="!" title="תפקיד לא מוכר">
        התפקיד שהתקבל אינו אחד מהתפקידים האפשריים.
      </RoleState>
    );
  }

  if (canChangeRole && typeof onRoleChange !== "function") {
    return (
      <RoleState variant="error" icon="!" title="שינוי התפקיד אינו זמין">
        לא ניתן לשמור בחירת תפקיד כרגע.
      </RoleState>
    );
  }

  if (!role && !canChangeRole) {
    return (
      <RoleState variant="empty" icon="◇" title="עדיין לא הוגדר תפקיד">
        כשתפקיד יהיה זמין, הוא יוצג כאן.
      </RoleState>
    );
  }

  if (!canChangeRole) {
    return (
      <div className="role-selector__display">
        <span className="role-selector__display-icon" aria-hidden="true">{selectedRole.icon}</span>
        <span className="role-selector__display-label">תפקיד</span>
        <strong className="role-selector__display-value">{selectedRole.label}</strong>
      </div>
    );
  }

  return (
    <fieldset className="role-selector__group">
      <legend className="role-selector__legend">בחירת תפקיד</legend>
      <div className="role-selector__grid">
        {ROLE_OPTIONS.map((option) => {
          const inputId = `${radioGroupId}-${option.value}`;
          const isSelected = role === option.value;

          return (
            <label
              className={`role-selector__card${isSelected ? " role-selector__card--selected" : ""}`}
              htmlFor={inputId}
              key={option.value}
            >
              <input
                checked={isSelected}
                className="role-selector__radio"
                id={inputId}
                name={radioGroupId}
                onChange={() => onRoleChange(option.value)}
                type="radio"
                value={option.value}
              />
              <span className="role-selector__card-icon" aria-hidden="true">{option.icon}</span>
              <span className="role-selector__card-copy">
                <span className="role-selector__card-title">{option.label}</span>
                <span className="role-selector__card-description">{option.description}</span>
              </span>
              <span className="role-selector__check" aria-hidden="true">✓</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
