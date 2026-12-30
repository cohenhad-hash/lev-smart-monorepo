const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function resolveAccessToken() {
  return sessionStorage.getItem("lev_smart_access_token")
    || sessionStorage.getItem("accessToken");
}

function clearAccessToken() {
  sessionStorage.removeItem("lev_smart_access_token");
  sessionStorage.removeItem("accessToken");
}

function resolveStudentId(token) {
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
  return "אירעה שגיאה בטעינת לוח הבקרה.";
}

export async function getStudentDashboardData(studentId) {
  const token = resolveAccessToken();
  const resolvedStudentId = studentId || resolveStudentId(token);
  if (!token) throw new Error("יש להתחבר כדי לצפות בלוח הבקרה.");
  if (!resolvedStudentId) throw new Error("לא ניתן לזהות את הסטודנט המחובר.");

  const response = await fetch(
    `${API_BASE_URL}/api/students/${encodeURIComponent(resolvedStudentId)}/dashboard`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (response.status === 401 || response.status === 403) {
    clearAccessToken();
    const error = new Error("החיבור פג תוקף.");
    error.status = response.status;
    throw error;
  }
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
}