import { useState } from "react";
import { updateCourseStatus } from "../services/coursesService.js";

export function canPublishCourse(user, course) {
  if (!user || !course) return false;
  if (user.role === "admin") return true;
  return user.role === "lecturer" &&
    (user.id === course.lecturer_id || course.ta_ids?.includes(user.id));
}

export default function CourseStatusControl({
  course,
  user,
  onStatusUpdate = updateCourseStatus,
}) {
  const [status, setStatus] = useState(course.status || "draft");
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const canPublish = canPublishCourse(user, course);

  async function publishCourse() {
    setIsSaving(true);
    setError("");
    try {
      const updatedCourse = await onStatusUpdate(course.course_id, user.id, "published");
      setStatus(updatedCourse.status);
    } catch (requestError) {
      setError(requestError.message || "לא ניתן לפרסם את הקורס.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section className="course-status-control" aria-label={`סטטוס הקורס ${course.title}`}>
      <div>
        <h3>{course.title}</h3>
        <p className={`course-status course-status-${status}`} role="status">
          סטטוס: {status === "published" ? "מפורסם" : "טיוטה"}
        </p>
      </div>
      {canPublish && status !== "published" && (
        <button
          className="primary-button"
          type="button"
          onClick={publishCourse}
          disabled={isSaving}
        >
          {isSaving ? "מפרסם..." : "פרסם קורס"}
        </button>
      )}
      {error && <p className="course-publish-error" role="alert">{error}</p>}
    </section>
  );
}
