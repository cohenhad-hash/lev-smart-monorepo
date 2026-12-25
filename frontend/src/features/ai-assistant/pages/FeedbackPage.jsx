import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import StructuredFeedback from "../components/StructuredFeedback.jsx";
import { fetchSubmissionFeedback } from "../services/feedbackService.js";
import "./FeedbackPage.css";

// Example feedback for /ai/feedback/demo, until real submissions exist (Team 2).
const DEMO_FEEDBACK = {
  submission_id: "demo",
  good: [
    { type: "good", criterion: "נכונות התוכן", text: "ההגדרות המרכזיות נכונות ומוסברות היטב." },
  ],
  fix: [
    { type: "fix", criterion: "נכונות התוכן", text: "חסר הסבר על שלב לחיצת היד בפרוטוקול." },
    { type: "fix", criterion: "בהירות והצגה", text: "השקף השלישי עמוס מדי, קשה לקרוא אותו." },
  ],
  improve: [
    { type: "improve", criterion: "בהירות והצגה", text: "אפשר להוסיף תרשים קטן שמראה את סדר השלבים." },
  ],
};

export default function FeedbackPage({ accessToken }) {
  const { fileId } = useParams();
  const isDemo = fileId === "demo";
  const [state, setState] = useState({ status: "loading", feedback: null, error: "" });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (isDemo) return undefined;
    let cancelled = false;
    fetchSubmissionFeedback({ fileId, accessToken })
      .then((data) => {
        if (!cancelled) setState({ status: data ? "ready" : "empty", feedback: data, error: "" });
      })
      .catch((err) => {
        if (!cancelled) setState({ status: "error", feedback: null, error: err.message });
      });
    return () => {
      cancelled = true;
    };
  }, [fileId, accessToken, isDemo, reloadKey]);

  function retry() {
    setState({ status: "loading", feedback: null, error: "" });
    setReloadKey((key) => key + 1);
  }

  const view = isDemo ? { status: "ready", feedback: DEMO_FEEDBACK, error: "" } : state;

  return (
    <div className="feedback-page" dir="rtl">
      <h2>המשוב על העבודה</h2>

      {view.status === "loading" && (
        <p className="sf-state sf-loading" role="status">
          <span className="sf-spinner" aria-hidden="true" /> טוענים את המשוב…
        </p>
      )}

      {view.status === "error" && (
        <div className="sf-state sf-error" role="alert">
          <p>{view.error}</p>
          <button type="button" onClick={retry}>נסו שוב</button>
        </div>
      )}

      {view.status === "empty" && (
        <p className="sf-state sf-empty" role="status">
          עדיין אין משוב על העבודה הזו.
        </p>
      )}

      {view.status === "ready" && <StructuredFeedback feedback={view.feedback} />}
    </div>
  );
}