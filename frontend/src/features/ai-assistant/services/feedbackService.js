const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function fetchSubmissionFeedback({ fileId, accessToken }) {
  const headers = { Accept: "application/json" };
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/api/ai/submissions/${encodeURIComponent(fileId)}/feedback`,
      { headers },
    );
  } catch {
    throw new Error("לא הצלחנו להתחבר לשרת. בדקו את החיבור ונסו שוב.");
  }

  if (response.status === 404) return null;
  if (response.status === 401) throw new Error("צריך להתחבר כדי לראות את המשוב.");
  if (response.status === 403) throw new Error("אין לך הרשאה לראות את המשוב של ההגשה הזו.");
  if (!response.ok) throw new Error("לא הצלחנו לטעון את המשוב כרגע. נסו שוב.");

  return response.json();
}