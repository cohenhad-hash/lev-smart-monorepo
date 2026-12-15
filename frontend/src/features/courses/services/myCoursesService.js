const API_BASE_URL = import.meta.env?.VITE_API_URL || "http://localhost:8000";

export async function fetchMyCourses(accessToken, { signal } = {}) {
  const response = await fetch(`${API_BASE_URL}/api/courses/mine`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  });

  if (response.status === 401) {
    throw new Error("יש להתחבר כדי לצפות בקורסים שלך.");
  }

  if (!response.ok) {
    throw new Error("לא ניתן לטעון את הקורסים כרגע.");
  }

  return response.json();
}