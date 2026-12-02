import { useRef, useState } from "react";

const ACCEPTED_TYPES = [".pdf", ".docx", ".pptx"];
const MAX_FILE_SIZE = 10 * 1024 * 1024;

function validateFile(file) {
  if (!file) return "";
  const extension = `.${file.name.split(".").pop()}`.toLowerCase();
  if (!ACCEPTED_TYPES.includes(extension)) return "סוג הקובץ לא נתמך. אפשר להעלות PDF, DOCX או PPTX.";
  if (file.size === 0) return "הקובץ ריק. בחרו קובץ אחר.";
  if (file.size > MAX_FILE_SIZE) return "גודל הקובץ חורג מהמגבלה של 10MB.";
  return "";
}

function formatSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function getFileTypeLabel(filename) {
  const ext = filename?.split(".").pop()?.toUpperCase();
  return ext || "FILE";
}

export default function FileUpload({
  file,
  onFileChange,
  onReplaceFile,
  onDeleteFile,
  disabled = false,
}) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);
  const [error, setError] = useState("");
  const [statusNotice, setStatusNotice] = useState(null);

  const isDisabled = disabled || isSyncing;

  async function selectFile(nextFile) {
    if (!nextFile) return;
    const validationError = validateFile(nextFile);
    setError(validationError);
    if (validationError) return;

    const wasReplacing = Boolean(file);
    try {
      if (wasReplacing && onReplaceFile) {
        setIsSyncing(true);
        await onReplaceFile(nextFile, file);
      }
      onFileChange(nextFile);
      setStatusNotice({
        type: "success",
        title: wasReplacing ? "הקובץ הוחלף בהצלחה" : "הקובץ הועלה בהצלחה",
        fileName: nextFile.name,
        fileSize: formatSize(nextFile.size),
      });
    } catch (actionError) {
      setError(actionError?.message || "לא הצלחנו להחליף את הקובץ. נסו שוב.");
    } finally {
      setIsSyncing(false);
    }
  }

  async function handleDelete() {
    if (!file || isDisabled) return;
    const removedName = file.name;
    setError("");
    try {
      if (onDeleteFile) {
        setIsSyncing(true);
        await onDeleteFile(file);
      }
      onFileChange(null);
      setStatusNotice({
        type: "deleted",
        title: "הקובץ נמחק",
        detail: `הקובץ ${removedName} הוסר. ניתן להעלות קובץ חדש לפני ההגשה הסופית.`,
      });
    } catch (actionError) {
      setError(actionError?.message || "לא הצלחנו למחוק את הקובץ. נסו שוב.");
    } finally {
      setIsSyncing(false);
    }
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    if (!isDisabled) selectFile(event.dataTransfer.files?.[0]);
  }

  return (
    <div className="evaluation-field">
      <label className="field-label" htmlFor="assignment-file">קובץ העבודה</label>
      <div
        className={`upload-dropzone ${isDragging ? "upload-dragging" : ""} ${file ? "upload-has-file" : ""}`}
        onDragOver={(event) => { event.preventDefault(); if (!isDisabled) setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          id="assignment-file"
          className="sr-only"
          type="file"
          accept=".pdf,.docx,.pptx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.openxmlformats-officedocument.presentationml.presentation"
          disabled={isDisabled}
          onChange={(event) => { selectFile(event.target.files?.[0]); event.target.value = ""; }}
        />
        {file ? (
          <>
            <span className="upload-icon upload-icon-success" aria-hidden="true">✓</span>
            <div className="upload-confirmed-badge" role="status" aria-live="polite">
              <span>{statusNotice?.type === "success" ? statusNotice.title : "הקובץ הועלה בהצלחה"}</span>
            </div>
            <strong className="upload-file-name" dir="auto">{file.name}</strong>
            <div className="upload-file-meta">
              <span className="upload-meta-pill">{getFileTypeLabel(file.name)}</span>
              <span className="upload-meta-pill" dir="ltr">{formatSize(file.size)}</span>
              <span className="upload-hint">מוכן להגשה סופית</span>
            </div>
            <div className="upload-actions">
              <button
                type="button"
                className="text-button"
                onClick={() => inputRef.current?.click()}
                disabled={isDisabled}
              >
                החלפת קובץ
              </button>
              <button
                type="button"
                className="text-button text-button-danger"
                onClick={handleDelete}
                disabled={isDisabled}
              >
                מחיקת קובץ
              </button>
            </div>
          </>
        ) : (
          <>
            <span className="upload-icon">↑</span>
            <strong>גררו לכאן את קובץ העבודה</strong>
            <span className="upload-hint">או בחרו קובץ מהמחשב</span>
            <button type="button" className="browse-button" onClick={() => inputRef.current?.click()} disabled={isDisabled}>בחירת קובץ</button>
            <span className="upload-formats">PDF · DOCX · PPTX · עד 10MB</span>
          </>
        )}
      </div>

      {statusNotice && !error && (
        <div
          className={`upload-status-banner upload-status-${statusNotice.type}`}
          role="status"
          aria-live="polite"
        >
          <strong>{statusNotice.title}</strong>
          <span>
            {statusNotice.type === "success" ? (
              <>
                <bdi dir="ltr">{statusNotice.fileName}</bdi>{" "}
                (<bdi dir="ltr">{statusNotice.fileSize}</bdi>) מוכן להגשה ובדיקת AI.
              </>
            ) : (
              statusNotice.detail
            )}
          </span>
        </div>
      )}

      {error && <p className="field-error" role="alert">{error}</p>}
    </div>
  );
}
