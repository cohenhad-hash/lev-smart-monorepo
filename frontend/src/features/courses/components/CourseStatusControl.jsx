import { useState } from "react";
import { updateCourseStatus } from "../services/coursesService.js";
import CourseMaterialUpload from "./CourseMaterialUpload.jsx";

export function canPublishCourse(user, course) {
  if (!user || !course) return false;
  if (user.role === "admin") return true;
  return user.role === "lecturer" &&
    (
      user.id === course.lecturer_id ||
      course.ta_ids?.includes(user.id) ||
      user.taughtCourseIds?.includes(course.course_id)
    );
}

function getTokenUserId(accessToken) {
  if (typeof accessToken !== "string") return null;
  const payload = accessToken.split(".")[1];
  if (!payload || !/^[A-Za-z0-9_-]+$/.test(payload) || payload.length % 4 === 1) {
    return null;
  }

  const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
  const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
  const bytes = Uint8Array.from(atob(padded), (character) => character.charCodeAt(0));
  let claims;
  try {
    claims = JSON.parse(new TextDecoder().decode(bytes));
  } catch (error) {
    if (error instanceof SyntaxError) return null;
    throw error;
  }
  return typeof claims?.sub === "string" ? claims.sub : null;
}

export function canUploadCourseMaterials(user, course, accessToken) {
  const tokenUserId = getTokenUserId(accessToken || "");
  if (!tokenUserId || tokenUserId !== user?.id || !course) return false;
  return tokenUserId === course.lecturer_id ||
    course.ta_ids?.includes(tokenUserId);
}

export default function CourseStatusControl({
  course,
  user,
  accessToken,
  onStatusUpdate = updateCourseStatus,
  onCourseStatusUpdated,
}) {
  const [status, setStatus] = useState(course.status || "draft");
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const canPublish = canPublishCourse(user, course);
  const canUploadMaterials = Boolean(
    accessToken && canUploadCourseMaterials(user, course, accessToken),
  );

  async function updateStatus() {
    const nextStatus = status === "draft" ? "published" : "draft";
    setIsSaving(true);
    setError("");
    try {
      const updatedCourse = await onStatusUpdate(course.course_id, user.id, nextStatus);
      setStatus(updatedCourse.status);
      onCourseStatusUpdated?.(updatedCourse);
    } catch (requestError) {
      setError(requestError.message || "לא ניתן לעדכן את סטטוס הקורס.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section
      className={`course-status-control${canUploadMaterials ? " course-has-material-upload" : ""}`}
      aria-label={`סטטוס הקורס ${course.title}`}
    >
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
          onClick={updateStatus}
          disabled={isSaving}
        >
          {isSaving ? "מפרסם..." : "פרסם קורס"}
        </button>
      )}
      {canPublish && status === "published" && (
        <button
          className="secondary-button"
          type="button"
          onClick={updateStatus}
          disabled={isSaving}
        >
          {isSaving ? "שומר..." : "שמור כטיוטה"}
        </button>
      )}
      {error && <p className="course-publish-error" role="alert">{error}</p>}
      {canUploadMaterials && (
        <CourseMaterialUpload
          courseId={course.course_id}
          accessToken={accessToken}
        />
      )}
    </section>
  );
}
