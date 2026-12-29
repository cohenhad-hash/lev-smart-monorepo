import { useState } from "react";
import { uploadCourseMaterial } from "../services/courseMaterialsService.js";
import "./CourseMaterialUpload.css";

const MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024;
const ALLOWED_FILES = {
  ".pdf": "application/pdf",
  ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
};
const ACCEPTED_FILES = ".pdf,.docx,.pptx,.png,.jpg,.jpeg";

function validateFile(file) {
  if (!file) return "בחרו קובץ להעלאה.";
  if (file.size > MAX_FILE_SIZE_BYTES) {
    return "הקובץ גדול מדי. הגודל המרבי הוא 25 MiB.";
  }

  const extension = `.${file.name.split(".").pop()?.toLowerCase()}`;
  if (
    !Object.hasOwn(ALLOWED_FILES, extension) ||
    file.type !== ALLOWED_FILES[extension]
  ) {
    return "סוג הקובץ אינו נתמך. ניתן להעלות PDF, DOCX, PPTX, PNG או JPG.";
  }
  return "";
}

function formatFileSize(sizeBytes) {
  return `${(sizeBytes / (1024 * 1024)).toFixed(2)} MiB`;
}

export default function CourseMaterialUpload({
  courseId,
  accessToken,
}) {
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [error, setError] = useState("");
  const [uploadedMaterial, setUploadedMaterial] = useState(null);
  const [isUploading, setIsUploading] = useState(false);

  function handleFileChange(event) {
    const selectedFile = event.target.files?.[0] || null;
    setFile(selectedFile);
    setUploadedMaterial(null);
    setError(validateFile(selectedFile));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setError("");
    setUploadedMaterial(null);

    const fileError = validateFile(file);
    if (fileError) {
      setError(fileError);
      return;
    }
    if (!title.trim()) {
      setError("יש להזין כותרת לחומר הלימוד.");
      return;
    }

    setIsUploading(true);
    try {
      const material = await uploadCourseMaterial({
        courseId,
        accessToken,
        file,
        title: title.trim(),
      });
      setUploadedMaterial(material);
      setFile(null);
      setTitle("");
      formElement.reset();
    } catch (uploadError) {
      setError(uploadError.message || "העלאת חומר הלימוד נכשלה. נסו שוב.");
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <div className="course-material-upload">
      <h4>העלאת חומר לימוד</h4>
      <form className="course-material-upload-form" onSubmit={handleSubmit}>
        <label>
          כותרת החומר
          <input
            type="text"
            value={title}
            onChange={(event) => {
              setTitle(event.target.value);
              setError("");
              setUploadedMaterial(null);
            }}
            disabled={isUploading}
            required
          />
        </label>
        <label>
          קובץ
          <input
            type="file"
            accept={ACCEPTED_FILES}
            onChange={handleFileChange}
            disabled={isUploading}
            required
          />
          <span className="course-material-upload-hint">
            PDF, DOCX, PPTX, PNG או JPG — עד 25 MiB
          </span>
        </label>
        <button
          className="primary-button"
          type="submit"
          disabled={isUploading || !accessToken}
        >
          {isUploading ? "מעלה קובץ..." : "העלאת חומר"}
        </button>
      </form>

      {error && <p className="course-material-upload-error" role="alert">{error}</p>}
      {uploadedMaterial && (
        <div className="course-material-upload-success" role="status" aria-live="polite">
          <strong>החומר נשמר בהצלחה.</strong>
          <span>{uploadedMaterial.title}</span>
          <span dir="ltr">{uploadedMaterial.original_filename}</span>
          <span>{formatFileSize(uploadedMaterial.size_bytes)}</span>
        </div>
      )}
    </div>
  );
}
