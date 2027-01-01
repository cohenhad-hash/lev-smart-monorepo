import { useState } from "react";
import FileUpload from "../components/FileUpload.jsx";
import PreEvaluationButton from "../components/PreEvaluationButton.jsx";
import PreEvaluationResult from "../components/PreEvaluationResult.jsx";
import { requestPreEvaluation } from "../services/preEvaluationService.js";
import "./PreEvaluationPage.css";

// Demo assignment until Team 2's assignments table is available.
const DEMO_ASSIGNMENT = {
  id: "demo-hw1",
  title: "מטלה 1 – סיכום נושא",
  description: "כתבו סיכום קצר וברור על נושא מהקורס.",
  criteria: [
    { name: "נכונות התוכן", description: "המידע מדויק ועונה על דרישות המטלה.", max_score: 60 },
    { name: "בהירות והצגה", description: "ההסבר ברור, מאורגן וקל להבנה.", max_score: 40 },
  ],
};

export default function PreEvaluationPage({ accessToken }) {
  const [file, setFile] = useState(null);
  const [preEvaluation, setPreEvaluation] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  async function handlePreEvaluate() {
    setError("");
    setIsLoading(true);
    try {
      const result = await requestPreEvaluation({ file, assignment: DEMO_ASSIGNMENT, accessToken });
      setPreEvaluation(result);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="page evaluation-page pre-eval-page">
      <div className="evaluation-page-heading">
        <div>
          <span className="eyebrow">AI STUDY ASSISTANT</span>
          <h1>{DEMO_ASSIGNMENT.title}</h1>
          <p>העלו את העבודה וקבלו ציון משוער לפני ההגשה הסופית.</p>
        </div>
      </div>

      <div className="evaluation-form-panel pre-eval-assignment">
        <span className="field-label">המחוון של המטלה</span>
        <ul className="pre-eval-rubric">
          {DEMO_ASSIGNMENT.criteria.map((item) => (
            <li key={item.name}><span>{item.name}</span><strong>{item.max_score}</strong></li>
          ))}
        </ul>

        <FileUpload
          file={file}
          onFileChange={(nextFile) => { setFile(nextFile); setError(""); }}
          disabled={isLoading}
        />

        {error && <div className="evaluation-error" role="alert"><span>{error}</span></div>}

        <PreEvaluationButton file={file} isLoading={isLoading} onClick={handlePreEvaluate} />
      </div>

      {preEvaluation && <PreEvaluationResult preEvaluation={preEvaluation} />}
    </div>
  );
}