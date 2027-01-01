import { useState } from "react";

const EMPTY_FORM = {
  course_code: "",
  title: "",
  description: "",
  semester: "",
  syllabus_url: "",
};

export default function CourseDraftForm({ onSave, onCourseCreated }) {
  const [formData, setFormData] = useState(EMPTY_FORM);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");

  function updateField(event) {
    setFormData((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function submitDraft(event) {
    event.preventDefault();
    setIsSaving(true);
    setError("");
    try {
      const course = await onSave(formData);
      onCourseCreated(course);
      setFormData(EMPTY_FORM);
    } catch (saveError) {
      setError(saveError.message || "לא ניתן לשמור את הטיוטה.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form className="course-draft-form" onSubmit={submitDraft}>
      <h3>יצירת קורס כטיוטה</h3>
      <label>
        קוד קורס
        <input name="course_code" value={formData.course_code} onChange={updateField} required />
      </label>
      <label>
        שם הקורס
        <input name="title" value={formData.title} onChange={updateField} required />
      </label>
      <label>
        סמסטר
        <input name="semester" value={formData.semester} onChange={updateField} required />
      </label>
      <label>
        תיאור
        <textarea name="description" value={formData.description} onChange={updateField} required />
      </label>
      <label>
        קישור לסילבוס (לא חובה)
        <input name="syllabus_url" type="url" value={formData.syllabus_url} onChange={updateField} />
      </label>
      <button className="primary-button" type="submit" disabled={isSaving}>
        {isSaving ? "שומר..." : "שמור כטיוטה"}
      </button>
      {error && <p className="course-publish-error" role="alert">{error}</p>}
    </form>
  );
}
