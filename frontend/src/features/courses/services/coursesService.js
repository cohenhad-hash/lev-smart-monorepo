const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function updateCourseStatus(courseId, userId, status) {
  const response = await fetch(
    `${API_BASE_URL}/api/courses/${encodeURIComponent(courseId)}/status`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ user_id: userId, status }),
    },
  );

  if (!response.ok) {
    let detail = "לא ניתן לעדכן את סטטוס הקורס.";
    try {
      const errorData = await response.json();
      if (typeof errorData.detail === "string") detail = errorData.detail;
    } catch { /* Keep the fallback for non-JSON API responses. */ }
    throw new Error(detail);
  }

  const course = await response.json();
  if (course.status !== status) {
    throw new Error("התקבל סטטוס לא צפוי משירות הקורסים.");
  }
  return course;
}
