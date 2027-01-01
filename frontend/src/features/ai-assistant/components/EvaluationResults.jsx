


function formatScore(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) return "0";
  return Number.isInteger(num) ? String(num) : num.toFixed(1);
}
function formatDeltaLabel(delta) {
  if (Math.abs(delta) < 0.05) return { text: "ללא שינוי מהגרסה הקודמת", tone: "same" };
  const amount = formatScore(Math.abs(delta));
  return delta > 0
    ? { text: `שיפור של +${amount} נקודות מהגרסה הקודמת`, tone: "up" }
    : { text: `ירידה של -${amount} נקודות מהגרסה הקודמת`, tone: "down" };
}

export default function EvaluationResults({
  result,
  previousResult = null,
  revisionNumber = 1,
  isUpdating = false,
  onUploadAgain,
  onOpenChat,
  chatMessageCount = 0,
}) {
  const percentage = Math.max(0, Math.min(100, (result.total_score / result.max_score) * 100));
  const isUpdated = revisionNumber > 1 && Boolean(previousResult);
  const canCompareTotal = isUpdated && previousResult.max_score === result.max_score;
  const totalDelta = canCompareTotal ? formatDeltaLabel(result.total_score - previousResult.total_score) : null;
  const previousByCriterion = new Map(
    (previousResult?.criteria_results || []).map((item) => [item.name, item])
  );

  return (
    <section
      className={`results-panel ${isUpdating ? "results-panel-updating" : ""}`}
      aria-labelledby="results-title"
      aria-live="polite"
      aria-busy={isUpdating}
    >
      {isUpdating && (
        <div className="results-updating-banner" role="status">
          <span className="results-updating-spinner" aria-hidden="true" />
          <span>מעדכנים את הציון והמשוב לפי העבודה המתוקנת...</span>
        </div>
      )}

      <div className="results-swap-body" key={revisionNumber}>
        <div className="results-heading">
          <div>
            <span className="eyebrow">LEV SMART · AI EVALUATION</span>
            <h2 id="results-title">תוצאות ההערכה</h2>
          </div>
          <span className={`result-status ${isUpdated ? "result-status-updated" : ""}`}>
            <i /> {isUpdated ? `הציון והמשוב עודכנו · גרסה ${revisionNumber}` : "ההערכה הושלמה"}
          </span>
        </div>

        <div className="score-overview">
          <div className="score-ring" style={{ "--score-progress": `${percentage}%` }}>
            <div className="score-ring-inner">
              <strong>{formatScore(result.total_score)}</strong>
              <span>מתוך {formatScore(result.max_score)}</span>
            </div>
          </div>
          <div className="score-summary">
            <div className="score-summary-header">
              <strong>{percentage >= 90 ? "עבודה מצוינת!" : percentage >= 75 ? "עבודה טובה!" : "הנה המשוב שלך"}</strong>
              {totalDelta && (
                <span className={`score-delta score-delta-${totalDelta.tone}`}>{totalDelta.text}</span>
              )}
            </div>
            <p>{result.overall_feedback}</p>
          </div>
        </div>

        <div className="criteria-results">
          <h3>פירוט לפי קריטריונים</h3>
          {result.criteria_results.map((item) => {
            const itemPercentage = Math.max(0, Math.min(100, (item.score / item.max_score) * 100));
            const prevItem = previousByCriterion.get(item.name);
            const itemDelta =
              isUpdated && prevItem && prevItem.max_score === item.max_score
                ? item.score - prevItem.score
                : null;
            return (
              <article className="criterion-result" key={item.name}>
                <div className="criterion-topline">
                  <strong>{item.name}</strong>
                  <span className="criterion-score-group">
                    {itemDelta !== null && Math.abs(itemDelta) >= 0.05 && (
                      <span className={`criterion-delta score-delta-${itemDelta > 0 ? "up" : "down"}`}>
                        {itemDelta > 0 ? `+${formatScore(itemDelta)}` : `-${formatScore(Math.abs(itemDelta))}`}
                      </span>
                    )}
                    <span>{formatScore(item.score)} <small>/ {formatScore(item.max_score)}</small></span>
                  </span>
                </div>
                <div className="criterion-track"><span style={{ width: `${itemPercentage}%` }} /></div>
                <p>{item.feedback}</p>
              </article>
            );
          })}
        </div>

        <div className="results-footer">
          <p>ההערכה נוצרה על ידי AI. מומלץ לעבור על המשוב ולוודא שהוא מתאים להנחיות המטלה.</p>
          <div className="results-footer-actions">
            {onOpenChat && (
              <button
                type="button"
                className="open-chat-button"
                onClick={onOpenChat}
                disabled={isUpdating}
              >
                <span aria-hidden="true">✦</span>
                <span>פתח צ׳אט על העבודה</span>
                {chatMessageCount > 0 && (
                  <span className="open-chat-badge">{chatMessageCount}</span>
                )}
              </button>
            )}
            <button type="button" className="primary-button" onClick={onUploadAgain} disabled={isUpdating}>
              העלאת עבודה מתוקנת <span>↻</span>
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}