import { useEffect, useMemo, useRef, useState } from "react";
import FileUpload from "../components/FileUpload.jsx";
import EvaluationResults from "../components/EvaluationResults.jsx";
import SubmissionChatDrawer from "../components/SubmissionChatDrawer.jsx";
import { evaluateAssignment, uploadSubmission } from "../services/aiService.js";
import "./EvaluationPage.css";

const CHAT_SESSION_PREFIX = "lev-smart-submission-chat:";

const INITIAL_CRITERIA = [
  {
    id: 1,
    name: "נכונות תוכנית",
    description: "התאמה לדרישות, נכונות לוגית או התמודדות עם מקרי קצה.",
    max_score: 60,
  },
  {
    id: 2,
    name: "איכות קוד",
    description: "קריאות קוד, ארגון פונקציות או סגנון כתיבה.",
    max_score: 40,
  },
];

function createSubmissionId() {
  return globalThis.crypto?.randomUUID?.() || `submission-${Date.now()}`;
}

export default function EvaluationPage() {
  const [file, setFile] = useState(null);
  const [studentId, setStudentId] = useState("stu_1");
  const [assignmentId, setAssignmentId] = useState("hw_1");
  const [assignmentDescription, setAssignmentDescription] = useState("");
  const [criteria, setCriteria] = useState(INITIAL_CRITERIA);
  const [result, setResult] = useState(null);
  const [previousResult, setPreviousResult] = useState(null);
  const [submittedFileInfo, setSubmittedFileInfo] = useState(null);
  const [revisionNumber, setRevisionNumber] = useState(0);
  const [chatViewState, setChatViewState] = useState("closed");
  const [chatId, setChatId] = useState(null);
  const [chatMessages, setChatMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [uploadError, setUploadError] = useState("");
  const [error, setError] = useState("");
const submissionIdRef = useRef(createSubmissionId());
  const uploadSectionRef = useRef(null);
  const resultsSectionRef = useRef(null);
  const totalPoints = useMemo(
    () => criteria.reduce((sum, criterion) => sum + (Number(criterion.max_score) || 0), 0),
    [criteria]
  );
  const isUpdating = isLoading && Boolean(result);

  function handleSelectedFileChange(nextFile) {
    setFile(nextFile);
    setError("");
    setUploadError("");
    setUploadStatus(null);
  }

  async function handleUploadOnly() {
    setUploadError("");
    setUploadStatus(null);

    if (!file) {
      setUploadError("יש לבחור קובץ לפני ההעלאה.");
      return;
    }
    if (!studentId.trim() || !assignmentId.trim()) {
      setUploadError("יש למלא מזהה סטודנט ומזהה מטלה.");
      return;
    }

    setIsUploading(true);
    try {
      const metadata = await uploadSubmission({
        file,
        studentId: studentId.trim(),
        assignmentId: assignmentId.trim(),
        userId: studentId.trim(),
        userRole: "student",
      });
      setUploadStatus(metadata);
    } catch (err) {
      setUploadError(err.message || "העלאת הקובץ נכשלה.");
    } finally {
      setIsUploading(false);
    }
  }

  useEffect(() => {
    const key = `${CHAT_SESSION_PREFIX}${submissionIdRef.current}`;
    if (!chatId && chatMessages.length === 0) return;
    try {
      sessionStorage.setItem(
        key,
        JSON.stringify({ chatId, messages: chatMessages })
      );
    } catch {
      // Ignore storage quota errors in private browsing modes.
    }
  }, [chatId, chatMessages]);
  function updateCriterion(id, field, value) {
    setCriteria((current) =>
      current.map((criterion) =>
        criterion.id === id ? { ...criterion, [field]: value } : criterion
      )
    );
  }

  function addCriterion() {
    setCriteria((current) => [
      ...current,
      { id: Date.now(), name: "", description: "", max_score: 10 },
    ]);
  }

  function removeCriterion(id) {
    setCriteria((current) => current.filter((criterion) => criterion.id !== id));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!file) return setError("יש לצרף קובץ של המטלה לפני הבדיקה.");
    if (!assignmentDescription.trim()) return setError("יש להזין תיאור קצר של המטלה.");
    if (criteria.length === 0) return setError("יש להזין לפחות קריטריון בדיקה אחד.");
    if (
      criteria.some(
        (item) =>
          !item.name.trim() ||
          !item.description.trim() ||
          !Number.isFinite(Number(item.max_score)) ||
          Number(item.max_score) <= 0
      )
    ) {
      return setError("יש למלא שם, תיאור וניקוד חיובי לכל קריטריון.");
    }
    const criterionNames = criteria.map((item) => item.name.trim().toLocaleLowerCase());
    if (new Set(criterionNames).size !== criterionNames.length) {
      return setError("שמות הקריטריונים חייבים להיות ייחודיים.");
    }

    setIsLoading(true);
    try {
      const payload = criteria.map(({ name, description, max_score }) => ({
        name: name.trim(),
        description: description.trim(),
        max_score: Number(max_score),
      }));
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
      setError(requestError.message || "לא הצלחנו לבדוק את המטלה כרגע. נסו שוב.");
    } finally {
      setIsLoading(false);
    }
  }

function handleUploadRevised() {
    setFile(null);
    setError("");
    uploadSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const isBusy = isLoading || isUploading;

  return (
    <div className="page evaluation-page" dir="rtl">
      <div className="evaluation-page-heading">
        <div>
          <span className="eyebrow">AI STUDY ASSISTANT</span>
          <h1>בדיקת מטלות חכמה</h1>
          <p>העלו את המטלה, הגדירו את הקריטריונים וקבלו משוב מפורט בעזרת AI.</p>
        </div>
        <div className="evaluation-heading-icon" aria-hidden="true">✦</div>
      </div>

      <div className="evaluation-layout">
        <form className="evaluation-form-panel" onSubmit={handleSubmit}>
<div ref={uploadSectionRef} className="form-section-heading">
            <span className="step-number">1</span>
            <div>
              <h2>העלאת המטלה</h2>
              <p>
                {result
                  ? "בחרו קובץ מתוקן כדי לעדכן את הציון והמשוב."
                  : "בחרו או גררו קובץ PDF, PNG או JPG (עד 10MB)."}
              </p>
            </div>
          </div>

          <div className="criteria-input-grid">
            <label className="evaluation-field">
              <span className="field-label">מזהה סטודנט</span>
              <input
                className="evaluation-input"
                value={studentId}
                onChange={(event) => setStudentId(event.target.value)}
                disabled={isBusy}
              />
            </label>
            <label className="evaluation-field">
              <span className="field-label">מזהה מטלה</span>
              <input
                className="evaluation-input"
                value={assignmentId}
                onChange={(event) => setAssignmentId(event.target.value)}
                disabled={isBusy}
              />
            </label>
          </div>

          <FileUpload
            file={file}
            onFileChange={handleSelectedFileChange}
            disabled={isLoading}
            isUploading={isUploading}
            uploadStatus={uploadStatus}
            uploadError={uploadError}
          />

          {file && (
            <div className="upload-actions">
              <button
                type="button"
                className="browse-button"
                onClick={handleUploadOnly}
                disabled={isBusy}
              >
                {isUploading ? "מעלה קובץ..." : "העלאת קובץ לשרת"}
              </button>
            </div>
          )}

          <div className="form-divider" />
          <div className="form-section-heading">
            <span className="step-number">2</span>
            <div>
              <h2>תיאור המטלה</h2>
              <p>הסבירו ל-AI על מה השאלה או המשימה.</p>
            </div>
          </div>
          <div className="evaluation-field">
            <label className="field-label" htmlFor="assignment-description">
              תיאור קצר של המטלה
            </label>
            <textarea
              id="assignment-description"
              className="evaluation-textarea"
              rows={4}
              maxLength={5000}
              value={assignmentDescription}
              onChange={(event) => setAssignmentDescription(event.target.value)}
              disabled={isBusy}
            />
          </div>

          <div className="form-divider" />
          <div className="form-section-heading criteria-heading">
            <span className="step-number">3</span>
            <div>
              <h2>קריטריונים לבדיקה</h2>
              <p>הגדירו שם, תיאור ואת ניקוד הקריטריונים.</p>
            </div>
          </div>
          <div className="criteria-editor">
            {criteria.map((criterion, index) => (
              <article className="criteria-edit-card" key={criterion.id}>
                <div className="criteria-edit-title">
                  <strong>קריטריון {index + 1}</strong>
                  <button
                    type="button"
                    className="remove-criterion"
                    onClick={() => removeCriterion(criterion.id)}
                    disabled={isBusy || criteria.length === 1}
                  >
                    הסרה
                  </button>
                </div>
                <div className="criteria-input-grid">
                  <label className="evaluation-field">
                    <span className="field-label">שם הקריטריון</span>
                    <input
                      className="evaluation-input"
                      value={criterion.name}
                      onChange={(event) => updateCriterion(criterion.id, "name", event.target.value)}
                      disabled={isBusy}
                      maxLength={100}
                    />
                  </label>
                  <label className="evaluation-field">
                    <span className="field-label">ניקוד מקסימלי</span>
                    <input
                      className="evaluation-input"
                      type="number"
                      min="1"
                      max="1000"
                      step="1"
                      value={criterion.max_score}
                      onChange={(event) =>
                        updateCriterion(criterion.id, "max_score", event.target.value)
                      }
                      disabled={isBusy}
                    />
                  </label>
                </div>
                <label className="evaluation-field">
                  <span className="field-label">מה בודק הקריטריון?</span>
                  <textarea
                    className="evaluation-textarea criteria-description"
                    rows={2}
                    value={criterion.description}
                    onChange={(event) =>
                      updateCriterion(criterion.id, "description", event.target.value)
                    }
                    disabled={isBusy}
                    maxLength={1000}
                  />
                </label>
              </article>
            ))}
          </div>
          <div className="criteria-total">
            <button
              type="button"
              className="add-criterion-button"
              onClick={addCriterion}
              disabled={isBusy}
            >
              + הוספת קריטריון
            </button>
            <span>
              סה״כ ניקוד מקסימלי: <strong>{totalPoints}</strong>
            </span>
          </div>

{error && (
            <div className="evaluation-error" role="alert">
              <strong>לא ניתן להשלים את הבדיקה</strong>
              <span>{error}</span>
            </div>
          )}

          <button type="submit" className="evaluate-submit" disabled={isBusy}>
            {isLoading ? (
              <>
                <span className="button-spinner" />{" "}
                {isUpdating ? "מעדכנים את הציון והמשוב..." : "בודקים את העבודה..."}
              </>
            ) : (
              <>
                {result ? "עדכון הערכה לקובץ המתוקן" : "התחלת הערכה"} <span>←</span>
              </>
            )}
          </button>
        </form>

        <aside className="evaluation-side-panel">
          <div className="side-panel-art">
            <span>✦</span>
            <div className="side-art-orbit" />
          </div>
          <h3>בדיקה חכמה וממוקדת</h3>
          <p>העלו קובץ PDF, PNG או JPG והגדירו קריטריונים לבדיקה מסודרת.</p>
          <div className="side-benefit">
            <span>✓</span>
            <div>
              <strong>קבצים נתמכים</strong>
              <small>PDF, PNG ו-JPG עד 10MB.</small>
            </div>
          </div>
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
            onUploadAgain={() => {
              setUploadStatus(null);
              handleUploadRevised();
            }}
            onOpenChat={() => setChatViewState("open")}
            chatMessageCount={chatMessages.length}
          />
        </div>
      )}

      {result && (
        <SubmissionChatDrawer
          viewState={chatViewState}
          onMinimize={() => setChatViewState("minimized")}
          onExpand={() => setChatViewState("open")}
          onClose={() => setChatViewState("closed")}
          submissionId={result.submission_id || submissionIdRef.current}
          submissionFilename={submittedFileInfo?.name || null}
          assignmentDescription={assignmentDescription}
          criteria={criteria}
          evaluation={result}
          revisionNumber={revisionNumber}
          chatId={chatId}
          onChatIdChange={setChatId}
          messages={chatMessages}
          onMessagesChange={setChatMessages}
        />
      )}
    </div>
  );
}
