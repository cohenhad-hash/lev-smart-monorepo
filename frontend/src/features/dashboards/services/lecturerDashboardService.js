const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function resolveAccessToken() {
  return sessionStorage.getItem("lev_smart_access_token")
    || sessionStorage.getItem("accessToken");
}

function resolveLecturerId(token) {
  if (!token) return null;
  try {
    return JSON.parse(atob(token.split(".")[1])).sub || null;
  } catch {
    return null;
  }
}

async function parseError(response) {
  try {
    const body = await response.json();
    if (typeof body?.detail === "string" && body.detail) return body.detail;
  } catch {
    // Ignore non-JSON error responses.
  }
  return "אירעה שגיאה בטעינת לוח הבקרה למרצה.";
}

export async function getLecturerDashboardData(lecturerId) {
  const token = resolveAccessToken();
  const resolvedLecturerId = lecturerId || resolveLecturerId(token);
  if (!token) throw new Error("יש להתחבר כדי לצפות בלוח הבקרה.");
  if (!resolvedLecturerId) throw new Error("לא ניתן לזהות את המרצה המחובר.");

  const response = await fetch(
    `${API_BASE_URL}/api/lecturers/${encodeURIComponent(resolvedLecturerId)}/dashboard`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
}