export const MAX_SUBMISSION_BYTES = 10_000_000;
export const SUBMISSION_FORMATS = Object.freeze({
  ".pdf": "application/pdf",
  ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
});
export const SUBMISSION_ACCEPT = Object.keys(SUBMISSION_FORMATS).join(",");

export function validateSubmissionFile(file) {
  if (!file) return "יש לבחור קובץ להגשה.";
  if (!Number.isSafeInteger(file.size) || file.size <= 0) return "לא ניתן להגיש קובץ ריק או לא תקין.";
  if (file.size > MAX_SUBMISSION_BYTES) return "גודל הקובץ המרבי הוא 10MB.";
  const name = file.name;
  if (typeof name !== "string" || !name.trim() || /[\\/\x00-\x1f\x7f]/.test(name) || name.length > 255)
    return "שם הקובץ אינו תקין.";
  const dot = name.lastIndexOf(".");
  const ext = dot > 0 ? name.slice(dot).toLowerCase() : "";
  if (!Object.hasOwn(SUBMISSION_FORMATS, ext)) return "סוג הקובץ אינו נתמך.";
  // Some browsers do not provide a MIME type. The server must validate the bytes.
  if (file.type && file.type !== SUBMISSION_FORMATS[ext])
    return "סוג הקובץ אינו תואם לסיומת.";
  return "";
}

export function validateSubmissionReceipt(record, courseId, assignmentId) {
  if (!record || typeof record.id !== "string" || !record.id ||
      record.course_id !== courseId || record.assignment_id !== assignmentId ||
      typeof record.original_filename !== "string" || !record.original_filename ||
      !Number.isSafeInteger(record.size_bytes) || record.size_bytes <= 0 ||
      record.size_bytes > MAX_SUBMISSION_BYTES ||
      typeof record.submitted_at !== "string" || !Number.isFinite(Date.parse(record.submitted_at))) {
    throw new Error("לא התקבל אישור שמירה תקין מהשרת.");
  }
  return record;
}
