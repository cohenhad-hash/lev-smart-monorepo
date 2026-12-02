function formatScore(value) {
  return Number.isInteger(value) ? value : Number(value).toFixed(1);
}

export default function EvaluationResults({ result, onUploadAgain }) {
  const percentage = Math.max(0, Math.min(100, (result.total_score / result.max_score) * 100));

  return (
    <section className="results-panel" aria-labelledby="results-title" aria-live="polite">
      <div className="results-heading">
        <div>
          <span className="eyebrow">LEV SMART · AI EVALUATION</span>
          <h2 id="results-title">תוצאות ההערכה</h2>
        </div>
        <span className="result-status"><i /> ההערכה הושלמה</span>
      </div>

      <div className="score-overview">
        <div className="score-ring" style={{ "--score-progress": `${percentage}%` }}>
          <div className="score-ring-inner">
            <strong>{formatScore(result.total_score)}</strong>
            <span>מתוך {formatScore(result.max_score)}</span>
          </div>
        </div>
        <div className="score-summary">
          <strong>{percentage >= 90 ? "עבודה מצוינת!" : percentage >= 75 ? "עבודה טובה!" : "הנה המשוב שלך"}</strong>
          <p>{result.overall_feedback}</p>
        </div>
      </div>

      <div className="criteria-results">
        <h3>פירוט לפי קריטריונים</h3>
        {result.criteria_results.map((item) => {
          const itemPercentage = Math.max(0, Math.min(100, (item.score / item.max_score) * 100));
          return (
            <article className="criterion-result" key={item.name}>
              <div className="criterion-topline">
                <strong>{item.name}</strong>
                <span>{formatScore(item.score)} <small>/ {formatScore(item.max_score)}</small></span>
              </div>
              <div className="criterion-track"><span style={{ width: `${itemPercentage}%` }} /></div>
              <p>{item.feedback}</p>
            </article>
          );
        })}
      </div>

      <div className="results-footer">
        <p>ההערכה נוצרה על ידי AI. מומלץ לעבור על המשוב ולוודא שהוא מתאים להנחיות המטלה.</p>
        <button type="button" className="primary-button" onClick={onUploadAgain}>העלאת עבודה נוספת <span>↻</span></button>
      </div>
    </section>
  );
}
