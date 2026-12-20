import { useMemo, useRef, useState } from "react";
import FileUpload from "../components/FileUpload.jsx";
import EvaluationResults from "../components/EvaluationResults.jsx";
import { evaluateAssignment } from "../services/aiService.js";
import "./EvaluationPage.css";

const INITIAL_CRITERIA = [
  { id: 1, name: "נכונות התוכן", description: "המידע מדויק, נכון ועונה על דרישות המטלה.", max_score: 60 },
  { id: 2, name: "בהירות והצגה", description: "ההסבר ברור, מאורגן וקל להבנה.", max_score: 40 },
];

function createSubmissionId() {
  return globalThis.crypto?.randomUUID?.() || `submission-${Date.now()}`;
}

export default function EvaluationPage() {
  const [file, setFile] = useState(null);
  const [assignmentDescription, setAssignmentDescription] = useState("");
  const [criteria, setCriteria] = useState(INITIAL_CRITERIA);
  const [result, setResult] = useState(null);
  const [previousResult, setPreviousResult] = useState(null);
  const [submittedFileInfo, setSubmittedFileInfo] = useState(null);
  const [revisionNumber, setRevisionNumber] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const submissionIdRef = useRef(createSubmissionId());
  const uploadSectionRef = useRef(null);
  const resultsSectionRef = useRef(null);
  const totalPoints = useMemo(() => criteria.reduce((sum, criterion) => sum + (Number(criterion.max_score) || 0), 0), [criteria]);
  const isUpdating = isLoading && Boolean(result);

  function updateCriterion(id, field, value) {
    setCriteria((current) => current.map((criterion) => criterion.id === id ? { ...criterion, [field]: field === "max_score" ? value : value } : criterion));
  }

  function addCriterion() {
    setCriteria((current) => [...current, { id: Date.now(), name: "", description: "", max_score: 10 }]);
  }

  function removeCriterion(id) {
    setCriteria((current) => current.filter((criterion) => criterion.id !== id));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!file) return setError("צריך לבחור קובץ לפני שליחת העבודה להערכה.");
    if (!assignmentDescription.trim()) return setError("צריך להוסיף תיאור קצר של המטלה.");
    if (criteria.length === 0) return setError("יש להוסיף לפחות קריטריון הערכה אחד.");
    if (criteria.some((item) => !item.name.trim() || !item.description.trim() || !Number.isFinite(Number(item.max_score)) || Number(item.max_score) <= 0)) {
      return setError("יש למלא שם, תיאור וניקוד חיובי לכל קריטריון.");
    }
    const criterionNames = criteria.map((item) => item.name.trim().toLocaleLowerCase());
    if (new Set(criterionNames).size !== criterionNames.length) {
      return setError("לכל קריטריון צריך להיות שם ייחודי.");
    }

    setIsLoading(true);
    try {
      const payload = criteria.map(({ name, description, max_score }) => ({ name: name.trim(), description: description.trim(), max_score: Number(max_score) }));
      const evaluation = await evaluateAssignment({
        file,
        assignmentDescription: assignmentDescription.trim(),
        criteria: payload,
        submissionId: submissionIdRef.current,
      });
      setPreviousResult(result);
      setResult(evaluation);
      setSubmittedFileInfo({ name: file.name, size: file.size });
      setRevisionNumber((current) => current + 1);
      requestAnimationFrame(() => {
        resultsSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    } catch (requestError) {
      setError(requestError.message || "לא הצלחנו להעריך את העבודה כרגע. נסו שוב.");
    } finally {
      setIsLoading(false);
    }
  }

  function handleUploadRevised() {
    setFile(null);
    setError("");
    uploadSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <div className="page evaluation-page">
      <div className="evaluation-page-heading">
        <div>
          <span className="eyebrow">AI STUDY ASSISTANT</span>
          <h1>בדיקת עבודות חכמה</h1>
          <p>העלו את העבודה, הגדירו את הקריטריונים וקבלו משוב מפורט בעזרת AI.</p>
        </div>
        <div className="evaluation-heading-icon" aria-hidden="true">✧</div>
      </div>

      <div className="evaluation-layout">
        <form className="evaluation-form-panel" onSubmit={handleSubmit}>
          <div ref={uploadSectionRef} className="form-section-heading"><span className="step-number">1</span><div><h2>העלאת העבודה</h2><p>{result ? "בחרו קובץ מתוקן כדי לעדכן את הציון והמשוב." : "בחרו את הקובץ שתרצו לבדוק."}</p></div></div>
          <FileUpload file={file} onFileChange={(nextFile) => { setFile(nextFile); setError(""); }} disabled={isLoading} />

          <div className="form-divider" />
          <div className="form-section-heading"><span className="step-number">2</span><div><h2>פרטי המטלה</h2><p>תנו ל־AI את ההקשר הדרוש להערכה.</p></div></div>
          <div className="evaluation-field">
            <label className="field-label" htmlFor="assignment-description">תיאור והנחיות המטלה</label>
            <textarea id="assignment-description" className="evaluation-textarea" rows={4} maxLength={5000} value={assignmentDescription} onChange={(event) => setAssignmentDescription(event.target.value)} placeholder="לדוגמה: הסבירו את ההבדלים המרכזיים בין RAM ל־ROM..." disabled={isLoading} />
          </div>

          <div className="form-divider" />
          <div className="form-section-heading criteria-heading"><span className="step-number">3</span><div><h2>קריטריונים להערכה</h2><p>אפשר לערוך, להוסיף או להסיר קריטריונים.</p></div></div>
          <div className="criteria-editor">
            {criteria.map((criterion, index) => (
              <article className="criteria-edit-card" key={criterion.id}>
                <div className="criteria-edit-title"><strong>קריטריון {index + 1}</strong><button type="button" className="remove-criterion" onClick={() => removeCriterion(criterion.id)} disabled={isLoading || criteria.length === 1}>הסרה</button></div>
                <div className="criteria-input-grid">
                  <label className="evaluation-field"><span className="field-label">שם הקריטריון</span><input className="evaluation-input" value={criterion.name} onChange={(event) => updateCriterion(criterion.id, "name", event.target.value)} placeholder="למשל: נכונות" disabled={isLoading} maxLength={100} /></label>
                  <label className="evaluation-field"><span className="field-label">ניקוד מרבי</span><input className="evaluation-input" type="number" min="1" max="1000" step="1" value={criterion.max_score} onChange={(event) => updateCriterion(criterion.id, "max_score", event.target.value)} disabled={isLoading} /></label>
                </div>
                <label className="evaluation-field"><span className="field-label">מה בודקים בקריטריון?</span><textarea className="evaluation-textarea criteria-description" rows={2} value={criterion.description} onChange={(event) => updateCriterion(criterion.id, "description", event.target.value)} placeholder="תארו מה נחשב לתשובה טובה..." disabled={isLoading} maxLength={1000} /></label>
              </article>
            ))}
          </div>
          <div className="criteria-total"><button type="button" className="add-criterion-button" onClick={addCriterion} disabled={isLoading}>＋ הוספת קריטריון</button><span>סה״כ ניקוד מרבי: <strong>{totalPoints}</strong></span></div>

          {error && <div className="evaluation-error" role="alert"><strong>לא ניתן להשלים את הבדיקה</strong><span>{error}</span></div>}
          <button type="submit" className="evaluate-submit" disabled={isLoading}>
            {isLoading ? (
              <><span className="button-spinner" /> {isUpdating ? "מעדכנים את הציון והמשוב..." : "בודקים את העבודה..."}</>
            ) : (
              <>{result ? "עדכון הערכה לקובץ המתוקן" : "התחלת הערכה"} <span>←</span></>
            )}
          </button>
          <p className="evaluation-privacy-note">הקובץ נשלח לשרת לצורך ההערכה. היסטוריית גרסאות והגשות תתחבר בהמשך למערכת הקורסים.</p>
        </form>

        <aside className="evaluation-side-panel">
          <div className="side-panel-art"><span>✦</span><div className="side-art-orbit" /></div>
          <h3>משוב שעוזר להתקדם</h3>
          <p>ה־AI מנתח את העבודה לפי הקריטריונים שהגדרתם ומחזיר ציון, הסבר ומשוב לכל סעיף.</p>
          <div className="side-benefit"><span>✓</span><div><strong>בדיקה לפי הקריטריונים שלכם</strong><small>אתם קובעים מה חשוב ואיך לנקד.</small></div></div>
          <div className="side-benefit"><span>✓</span><div><strong>משוב מפורט</strong><small>הסבר לכל ציון והערכה כללית.</small></div></div>
          <div className="side-benefit"><span>✓</span><div><strong>כמה פורמטים נתמכים</strong><small>PDF, Word ו־PowerPoint עד 10MB.</small></div></div>
          <div className="side-panel-tip"><strong>כדאי לדעת</strong><p>במסמכי Word ו־PowerPoint נבדקים כרגע הטקסט והטבלאות. תמונות שמוטמעות בהם אינן מנותחות.</p></div>
        </aside>
      </div>

      {result && (
        <div ref={resultsSectionRef} className="results-panel-wrap">
          {submittedFileInfo && !isUpdating && (
            <div className="submission-confirmation-banner" role="status" aria-live="polite">
              <span className="submission-confirmation-icon" aria-hidden="true">✓</span>
              <div>
                <strong>ההגשה בוצעה בהצלחה</strong>
                <span>
                  הקובץ <bdi dir="ltr">{submittedFileInfo.name}</bdi> (
                  <bdi dir="ltr">
                    {submittedFileInfo.size < 1024 * 1024
                      ? `${Math.max(1, Math.round(submittedFileInfo.size / 1024))} KB`
                      : `${(submittedFileInfo.size / (1024 * 1024)).toFixed(1)} MB`}
                  </bdi>
                  ) התקבל ונבדק על ידי ה־AI.
                </span>
              </div>
            </div>
          )}
          <EvaluationResults
            result={result}
            previousResult={previousResult}
            revisionNumber={revisionNumber}
            isUpdating={isUpdating}
            onUploadAgain={handleUploadRevised}
          />
        </div>
      )}
    </div>
  );
}
