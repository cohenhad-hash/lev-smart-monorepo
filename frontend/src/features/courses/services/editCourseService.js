const API_BASE_URL = import.meta.env?.VITE_API_URL || "http://localhost:8000";

async function requestCourseEdit(courseId, accessToken, options) {
  const response = await fetch(
    `${API_BASE_URL}/api/courses/${encodeURIComponent(courseId)}/edit`,
    {
      ...options,
      headers: {
        ...options.headers,
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );

  if (response.status === 401) {
    throw new Error("יש להתחבר כדי לערוך קורס.");
  }

  if (response.status === 403 || response.status === 404) {
    throw new Error("הקורס אינו זמין לעריכה.");
  }

  if (response.status === 422) {
    throw new Error("בדקו את פרטי הקורס ונסו שוב.");
  }

  if (!response.ok) {
    throw new Error("לא ניתן להשלים את הפעולה כרגע.");
  }

  return response.json();
}

export function fetchCourseForEdit(courseId, accessToken, { signal } = {}) {
  return requestCourseEdit(courseId, accessToken, { method: "GET", signal });
}

export function saveCourseDetails(courseId, accessToken, values) {
  return requestCourseEdit(courseId, accessToken, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      course_code: values.course_code.trim(),
      title: values.title.trim(),
      description: values.description?.trim() || null,
      semester: values.semester?.trim() || null,
      syllabus_url: values.syllabus_url?.trim() || null,
    }),
  });
}