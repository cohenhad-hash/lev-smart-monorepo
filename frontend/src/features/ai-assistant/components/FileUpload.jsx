import { useRef, useState } from "react";

const ACCEPTED_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];
const ACCEPTED_MIME_TYPES = ["application/pdf", "image/png", "image/jpeg"];
const MAX_FILE_SIZE = 10 * 1024 * 1024;

function validateFile(file) {
  if (!file) return "";
  const extension = `.${file.name.split(".").pop()}`.toLowerCase();
  const mimeType = (file.type || "").toLowerCase();
  const isValidExtension = ACCEPTED_EXTENSIONS.includes(extension);
  const isValidMime = !mimeType || ACCEPTED_MIME_TYPES.includes(mimeType);

  if (!isValidExtension || !isValidMime) {
    return "סוג קובץ לא נתמך. ניתן להעלות קבצי PDF, PNG או JPG בלבד.";
  }
  if (file.size === 0) {
    return "הקובץ ריק. יש לבחור קובץ תקין.";
  }
  if (file.size > MAX_FILE_SIZE) {
    return "גודל הקובץ חורג מהמגבלה המותרת של 10MB.";
  }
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
  isUploading = false,
  uploadStatus = null,
  uploadError = "",
}) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);
  const [error, setError] = useState("");
  const [statusNotice, setStatusNotice] = useState(null);

  const isDisabled = disabled || isSyncing || isUploading;
  const visibleError = error || uploadError;
  const aiValidation = uploadStatus?.ai_validation || null;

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
    <div className="evaluation-field" dir="rtl">
      <label className="field-label" htmlFor="assignment-file">
        קובץ המטלה
      </label>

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
          accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
          disabled={isDisabled}
          onChange={(event) => {
            selectFile(event.target.files?.[0]);
            event.target.value = "";
          }}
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

            {isUploading && (
              <p className="upload-hint" role="status">
                מעלה קובץ לשרת...
              </p>
            )}

            {!isUploading && uploadStatus && (
              <>
                <p className="upload-hint" role="status">
                  הקובץ הועלה בהצלחה (מזהה: {uploadStatus.file_id || uploadStatus.id || "נשמר"})
                </p>
                {aiValidation?.message && (
                  <p
                    className={`upload-hint ${aiValidation.status === "valid" ? "upload-ai-valid" : "upload-ai-warning"}`}
                    role="status"
                  >
                    {aiValidation.message}
                  </p>
                )}
              </>
            )}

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
            <strong>גררו ושחררו לכאן את קובץ המטלה</strong>
            <span className="upload-hint">או בחרו קובץ מהמחשב</span>
            <button
              type="button"
              className="browse-button"
              onClick={() => inputRef.current?.click()}
              disabled={isDisabled}
            >
              בחירת קובץ
            </button>
            <span className="upload-formats">PDF · PNG · JPG · עד 10MB</span>
          </>
        )}
      </div>

      {statusNotice && !visibleError && (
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

      {visibleError && (
        <p className="field-error" role="alert">
          {visibleError}
        </p>
      )}
    </div>
  );
}