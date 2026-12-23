function formatScore(value) {
  return Number.isInteger(value) ? value : Number(value).toFixed(1);
}

export default function PreEvaluationResult({ preEvaluation }) {
  const { evaluation, saved } = preEvaluation;

  return (
    <section className="results-panel pre-eval-result" aria-live="polite">
      <div className="pre-eval-badge" role="note">
        הערכה מקדימה · זה ציון משוער ולא ציון סופי
      </div>

      <div className="pre-eval-score">
        <span>ציון משוער</span>
        <strong>{formatScore(evaluation.total_score)}</strong>
        <span>מתוך {formatScore(evaluation.max_score)}</span>
      </div>

      <p className="pre-eval-feedback">{evaluation.overall_feedback}</p>

      <h3 className="pre-eval-subtitle">מה כדאי לשפר לפני ההגשה</h3>
      <ul className="pre-eval-criteria">
        {evaluation.criteria_results.map((item) => (
          <li key={item.name}>
            <div className="pre-eval-criterion-head">
              <strong>{item.name}</strong>
              <span>{formatScore(item.score)} / {formatScore(item.max_score)}</span>
            </div>
            <p>{item.feedback}</p>
          </li>
        ))}
      </ul>

      <p className="pre-eval-note">
        העבודה עדיין לא הוגשה. אפשר לתקן ולבקש הערכה מקדימה נוספת.
        {saved ? " ההערכה נשמרה בהיסטוריה שלך." : ""}
      </p>
    </section>
  );
}