const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function responseError(response, fallback) {
  try {
    const errorData = await response.json();
    if (typeof errorData.detail === "string") return errorData.detail;
  } catch {
    // Keep the fallback for non-JSON API responses.
  }
  return fallback;
}

export async function listCoursesForUser(userId) {
  const response = await fetch(
    `${API_BASE_URL}/api/courses?user_id=${encodeURIComponent(userId)}`,
    { headers: { Accept: "application/json" } },
  );
  if (!response.ok) {
    throw new Error(await responseError(response, "לא ניתן לטעון את הקורסים."));
  }

  const result = await response.json();
  if (!result || typeof result !== "object" || !result.user || !Array.isArray(result.courses)) {
    throw new Error("התקבל מבנה נתונים לא צפוי משירות הקורסים.");
  }
  return result;
}

export async function createCourseDraft(userId, courseData) {
  const response = await fetch(`${API_BASE_URL}/api/courses`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ ...courseData, user_id: userId }),
  });
  if (!response.ok) {
    throw new Error(await responseError(response, "לא ניתן לשמור את הטיוטה."));
  }

  const course = await response.json();
  if (course.status !== "draft") {
    throw new Error("התקבל סטטוס לא צפוי משירות הקורסים.");
  }
  return course;
}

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
    throw new Error(await responseError(response, "לא ניתן לעדכן את סטטוס הקורס."));
  }

  const course = await response.json();
  if (course.status !== status) {
    throw new Error("התקבל סטטוס לא צפוי משירות הקורסים.");
  }
  return course;
}
