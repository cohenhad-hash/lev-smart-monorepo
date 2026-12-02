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

export default function FileUpload({ file, onFileChange, disabled = false }) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState("");

  function selectFile(nextFile) {
    const validationError = validateFile(nextFile);
    setError(validationError);
    if (!validationError) onFileChange(nextFile);
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    if (!disabled) selectFile(event.dataTransfer.files?.[0]);
  }

  return (
    <div className="evaluation-field">
      <label className="field-label" htmlFor="assignment-file">קובץ העבודה</label>
      <div
        className={`upload-dropzone ${isDragging ? "upload-dragging" : ""} ${file ? "upload-has-file" : ""}`}
        onDragOver={(event) => { event.preventDefault(); if (!disabled) setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          id="assignment-file"
          className="sr-only"
          type="file"
          accept=".pdf,.docx,.pptx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.openxmlformats-officedocument.presentationml.presentation"
          disabled={disabled}
          onChange={(event) => { selectFile(event.target.files?.[0]); event.target.value = ""; }}
        />
        {file ? (
          <>
            <span className="upload-icon upload-icon-success">✓</span>
            <strong className="upload-file-name">{file.name}</strong>
            <span className="upload-hint">{formatSize(file.size)} · הקובץ מוכן לבדיקה</span>
            <div className="upload-actions">
              <button type="button" className="text-button" onClick={() => inputRef.current?.click()} disabled={disabled}>בחירת קובץ אחר</button>
              <button type="button" className="text-button text-button-danger" onClick={() => { onFileChange(null); setError(""); }} disabled={disabled}>הסרה</button>
            </div>
          </>
        ) : (
          <>
            <span className="upload-icon">↑</span>
            <strong>גררו לכאן את קובץ העבודה</strong>
            <span className="upload-hint">או בחרו קובץ מהמחשב</span>
            <button type="button" className="browse-button" onClick={() => inputRef.current?.click()} disabled={disabled}>בחירת קובץ</button>
            <span className="upload-formats">PDF · DOCX · PPTX · עד 10MB</span>
          </>
        )}
      </div>
      {error && <p className="field-error" role="alert">{error}</p>}
    </div>
  );
}
