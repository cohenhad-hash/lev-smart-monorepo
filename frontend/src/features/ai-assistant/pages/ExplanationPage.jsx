import { useState } from "react";
import ExplanationCard from "../components/ExplanationCard.jsx";
import { explainFeedback } from "../services/explanationService.js";
import "./ExplanationPage.css";

export default function ExplanationPage() {
  const [submissionText, setSubmissionText] = useState("");
  const [rubricExpectation, setRubricExpectation] = useState("");
  const [feedback, setFeedback] = useState("");
  const [result, setResult] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [canRetry, setCanRetry] = useState(false);

  async function requestExplanation() {
    if (isLoading) return;

    const trimmedSubmission = submissionText.trim();
    const trimmedRubric = rubricExpectation.trim();
    const trimmedFeedback = feedback.trim();

    setError("");
    setCanRetry(false);

    if (!trimmedSubmission || !trimmedRubric || !trimmedFeedback) {
      setError("צריך למלא את שלושת השדות.");
      return;
    }

    setIsLoading(true);
    setResult(null);
    try {
      const explanation = await explainFeedback({
        submissionText: trimmedSubmission,
        rubricExpectation: trimmedRubric,
        feedback: trimmedFeedback,
      });
      setResult(explanation);
    } catch (requestError) {
      setError(
        requestError?.message ||
          "לא הצלחנו ליצור הסבר כרגע. ייתכן שיש תקלה זמנית בשירות."
      );
      setCanRetry(true);
    } finally {
      setIsLoading(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    await requestExplanation();
  }

  return (
    <div className="page evaluation-page">
      <div className="evaluation-page-heading">
        <div>
          <span className="eyebrow">AI STUDY ASSISTANT</span>
          <h1>הסבר מותאם לעבודה שהגשת</h1>
          <p>הדביקו את העבודה, מה שהמחוון ציפה ואת הערת המשוב, וקבלו הסבר פשוט.</p>
        </div>
      </div>

      <form className="evaluation-form-panel explanation-form" onSubmit={handleSubmit}>
        <label className="evaluation-field">
          <span className="field-label">העבודה שהוגשה</span>
          <textarea className="evaluation-textarea" dir="auto" rows={8} maxLength={20000}
            value={submissionText} onChange={(event) => setSubmissionText(event.target.value)} disabled={isLoading} />
        </label>

        <label className="evaluation-field">
          <span className="field-label">מה המחוון ציפה</span>
          <textarea className="evaluation-textarea" dir="auto" rows={3} maxLength={4000}
            value={rubricExpectation} onChange={(event) => setRubricExpectation(event.target.value)} disabled={isLoading} />
        </label>

        <label className="evaluation-field">
          <span className="field-label">הערת המשוב</span>
          <textarea className="evaluation-textarea" dir="auto" rows={2} maxLength={4000}
            value={feedback} onChange={(event) => setFeedback(event.target.value)} disabled={isLoading} />
        </label>

        {error && (
          <div className="evaluation-error explanation-error" role="alert">
            <div className="explanation-error-copy">
              {canRetry && <strong>יצירת ההסבר נכשלה</strong>}
              <span>{error}</span>
            </div>
            {canRetry && (
              <button
                type="button"
                className="explanation-retry-button"
                onClick={requestExplanation}
                disabled={isLoading}
              >
                נסי שוב
              </button>
            )}
          </div>
        )}

        <button type="submit" className="evaluate-submit" disabled={isLoading}>
          {isLoading ? "מכינים הסבר..." : "קבלת הסבר ←"}
        </button>
      </form>

      {result && (
        <ExplanationCard
          explanation={result.explanation}
          errorLocation={result.error_location}
          example={result.example}
          exampleUnavailableMessage={result.example_unavailable_message}
        />
      )}
    </div>
  );
}