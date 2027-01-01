import ExampleTablePreview from "./ExampleTablePreview.jsx";
import "./ExplanationExamplePanel.css";

export default function ExplanationExamplePanel({ example }) {
  if (!example) return null;

  const hasTables =
    (example.before?.tables?.length || 0) > 0 ||
    (example.after?.tables?.length || 0) > 0;
  const keysSummary = Array.isArray(example.keys_summary)
    ? example.keys_summary.filter((item) => typeof item === "string" && item.trim())
    : [];
  const steps = Array.isArray(example.steps) ? example.steps : [];

  return (
    <section
      className="explanation-example-panel"
      aria-labelledby="explanation-example-title"
    >
      <div className="explanation-example-header">
        <div>
          <div className="explanation-example-badges">
            <span className="example-type-pill">{example.error_type}</span>
            <span className="example-generic-pill">
              דוגמה גנרית להמחשה בלבד – לא מתוך הקובץ שהוגש
            </span>
          </div>
          <h3 id="explanation-example-title" className="explanation-example-title">
            {example.title}
          </h3>
        </div>
      </div>

      <div className="example-compare-grid">
        <article
          className="example-state-card example-state-before"
          aria-label="לפני התיקון – מצב שגוי"
        >
          <div className="example-state-heading">
            <span className="example-state-tag example-state-tag-before">
              ✗ {example.before.label || "לפני – מצב שגוי"}
            </span>
          </div>
          <p className="example-state-summary">{example.before.summary}</p>
          <ExampleTablePreview
            tables={example.before.tables}
            code={example.before.code}
          />
        </article>

        <article
          className="example-state-card example-state-after"
          aria-label="אחרי התיקון – מצב מתוקן"
        >
          <div className="example-state-heading">
            <span className="example-state-tag example-state-tag-after">
              ✓ {example.after.label || "אחרי – מצב מתוקן"}
            </span>
          </div>
          <p className="example-state-summary">{example.after.summary}</p>
          <ExampleTablePreview
            tables={example.after.tables}
            code={example.after.code}
          />
        </article>
      </div>

      {(hasTables || keysSummary.length > 0) && (
        <div className="example-keys-box">
          <div className="example-keys-legend">
            <strong>מקרא מפתחות:</strong>
            <span>
              <span className="example-key-badge example-key-pk">PK</span> מפתח ראשי
              (מזהה ייחודי לשורה)
            </span>
            <span>
              <span className="example-key-badge example-key-fk">FK</span> מפתח זר
              (מקשר לטבלה אחרת)
            </span>
            <span>
              <span className="example-key-badge example-key-pkfk">PK+FK</span> מפתח
              מורכב בטבלת קשר
            </span>
          </div>
          {keysSummary.length > 0 && (
            <ul className="example-keys-list">
              {keysSummary.map((line, index) => (
                <li key={index}>{line}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {steps.length > 0 && (
        <div className="example-steps-box">
          <h4>שלבי התיקון</h4>
          <ol className="example-steps-list">
            {steps.map((step) => (
              <li className="example-step-item" key={`${step.step_number}-${step.title}`}>
                <span className="example-step-number" aria-hidden="true">
                  {step.step_number}
                </span>
                <div className="example-step-body">
                  <strong>{step.title}</strong>
                  <p>{step.description}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
