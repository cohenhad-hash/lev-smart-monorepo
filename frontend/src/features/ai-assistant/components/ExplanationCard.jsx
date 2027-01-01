import ExplanationExamplePanel from "./ExplanationExamplePanel.jsx";

export default function ExplanationCard({
  explanation,
  errorLocation,
  example = null,
  exampleUnavailableMessage = null,
}) {
  return (
    <section className="results-panel" aria-live="polite">
      <span className="eyebrow">LEV SMART · הסבר לי</span>
      <h2 className="explanation-title">ההסבר שלך</h2>
      <p className="explanation-text">{explanation}</p>

      {errorLocation ? (
        <div className="explanation-location">
          <strong>איפה זה מופיע בעבודה שלך:</strong>
          <blockquote dir="auto">{errorLocation}</blockquote>
        </div>
      ) : (
        <p className="explanation-no-location">
          לא נמצא מיקום מדויק בעבודה – ההסבר מתייחס לעבודה כולה.
        </p>
      )}

      {example ? (
        <ExplanationExamplePanel example={example} />
      ) : (
        exampleUnavailableMessage && (
          <p className="explanation-no-example" role="status">
            {exampleUnavailableMessage}
          </p>
        )
      )}
    </section>
  );
}
