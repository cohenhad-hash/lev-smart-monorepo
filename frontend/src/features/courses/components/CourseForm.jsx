import { useState } from "react";
import "./CourseForm.css";
import { lecturers, tas, semesters } from "../services/mockData.js";

function initialFormData(course) {
  return {
    course_code: course?.course_code ?? "",
    title: course?.title ?? "",
    description: course?.description ?? "",
    semester: course?.semester ?? "",
    lecturer_id: course?.lecturer_id ?? "",
    ta_ids: course?.ta_ids ?? [],
    syllabus_url: course?.syllabus_url ?? "",
  };
}

export default function CourseForm({
  initialData,
  onSubmit,
  isLoading = false,
  detailsOnly = false,
  submitLabel,
}) {
  const [formData, setFormData] = useState(() => initialFormData(initialData));
  const [errors, setErrors] = useState({});

  const isEditing = detailsOnly || Boolean(initialData);
  const buttonLabel = submitLabel ?? (isEditing ? "שמירת שינויים" : "יצירת קורס");

  function handleChange(event) {
    const { name, value, type, selectedOptions } = event.target;
    const nextValue =
      type === "select-multiple"
        ? Array.from(selectedOptions, (option) => option.value)
        : value;

    setFormData((previous) => ({ ...previous, [name]: nextValue }));
    setErrors((previous) => ({ ...previous, [name]: undefined }));
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (isLoading) return;

    const nextErrors = {};

    if (!formData.course_code.trim()) nextErrors.course_code = "קוד הקורס חובה";
    if (!formData.title.trim()) nextErrors.title = "שם הקורס חובה";

    if (!detailsOnly) {
      if (!formData.description.trim()) nextErrors.description = "תיאור הקורס חובה";
      if (!formData.semester) nextErrors.semester = "בחרו סמסטר";
      if (!formData.lecturer_id) nextErrors.lecturer_id = "בחרו מרצה";
    }

    const syllabusUrl = formData.syllabus_url.trim();
    if (syllabusUrl) {
      try {
        const url = new URL(syllabusUrl);
        if (!["http:", "https:"].includes(url.protocol)) {
          nextErrors.syllabus_url = "הזינו קישור שמתחיל ב־http או ב־https";
        }
      } catch {
        nextErrors.syllabus_url = "כתובת הקישור אינה תקינה";
      }
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    if (detailsOnly) {
      onSubmit({
        course_code: formData.course_code.trim(),
        title: formData.title.trim(),
        description: formData.description.trim() || null,
        semester: formData.semester.trim() || null,
        syllabus_url: syllabusUrl || null,
      });
      return;
    }

    onSubmit({ ...formData, syllabus_url: syllabusUrl });
  }

  function fieldProps(name) {
    return {
      id: name,
      name,
      value: formData[name],
      onChange: handleChange,
      disabled: isLoading,
      "aria-invalid": Boolean(errors[name]),
      "aria-describedby": errors[name] ? `${name}-error` : undefined,
    };
  }

  function fieldError(name) {
    return errors[name] ? (
      <span id={`${name}-error`} className="error-text">
        {errors[name]}
      </span>
    ) : null;
  }

  return (
    <form className="course-form" onSubmit={handleSubmit} noValidate>
      <div className="form-section">
        <h2>פרטי הקורס</h2>

        <div className="form-group">
          <label htmlFor="course_code">קוד הקורס</label>
          <input
            {...fieldProps("course_code")}
            type="text"
            placeholder="למשל: CS101"
            maxLength={20}
            required
          />
          {fieldError("course_code")}
        </div>

        <div className="form-group">
          <label htmlFor="title">שם הקורס</label>
          <input
            {...fieldProps("title")}
            type="text"
            placeholder="למשל: מבוא להנדסת תוכנה"
            maxLength={255}
            required
          />
          {fieldError("title")}
        </div>

        <div className="form-group">
          <label htmlFor="description">תיאור הקורס</label>
          <textarea
            {...fieldProps("description")}
            placeholder="תיאור הקורס, דרישות מקדימות וכדומה..."
            rows={5}
            maxLength={detailsOnly ? undefined : 2000}
            required={!detailsOnly}
          />
          {fieldError("description")}
        </div>
      </div>

      <div className="form-section">
        <h2>{detailsOnly ? "סמסטר" : "מרצה וסמסטר"}</h2>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="semester">סמסטר</label>
            {detailsOnly ? (
              <input {...fieldProps("semester")} type="text" maxLength={50} />
            ) : (
              <select {...fieldProps("semester")} required>
                <option value="">בחרו סמסטר</option>
                {semesters.map((semester) => (
                  <option key={semester} value={semester}>
                    {semester}
                  </option>
                ))}
              </select>
            )}
            {fieldError("semester")}
          </div>

          {!detailsOnly && (
            <div className="form-group">
              <label htmlFor="lecturer_id">מרצה</label>
              <select {...fieldProps("lecturer_id")} required>
                <option value="">בחרו מרצה</option>
                {lecturers.map((lecturer) => (
                  <option key={lecturer.id} value={lecturer.id}>
                    {lecturer.name}
                  </option>
                ))}
              </select>
              {fieldError("lecturer_id")}
            </div>
          )}
        </div>
      </div>

      <div className="form-section">
        <h2>{detailsOnly ? "חומר נוסף" : "עוזרי הוראה וחומר נוסף"}</h2>

        {!detailsOnly && (
          <div className="form-group">
            <label htmlFor="ta_ids">עוזרי הוראה (אפשר לבחור יותר מאחד)</label>
            <select
              {...fieldProps("ta_ids")}
              multiple
              size={Math.min(6, tas.length)}
            >
              {tas.map((ta) => (
                <option key={ta.id} value={ta.id}>
                  {ta.name}
                </option>
              ))}
            </select>
            <span className="form-hint">
              השתמשו ב־Ctrl/Cmd ולחצו כדי לבחור כמה עוזרי הוראה
            </span>
          </div>
        )}

        <div className="form-group">
          <label htmlFor="syllabus_url">קישור לסילבוס (אופציונלי)</label>
          <input
            {...fieldProps("syllabus_url")}
            type="url"
            placeholder="https://example.com/syllabus.pdf"
          />
          {fieldError("syllabus_url")}
        </div>
      </div>

      <div className="form-actions">
        <button type="submit" className="primary-button" disabled={isLoading}>
          {isLoading ? (isEditing ? "שומר…" : "יוצר קורס…") : buttonLabel}
        </button>
      </div>
    </form>
  );
}
