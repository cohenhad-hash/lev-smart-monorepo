const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function requestPreEvaluation({ file, assignment, accessToken }) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("assignment_description", assignment.description);
  formData.append("criteria_json", JSON.stringify(assignment.criteria));
  formData.append("assignment_id", assignment.id);

  const headers = { Accept: "application/json" };
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/ai/pre-evaluate`, {
      method: "POST",
      headers,
      body: formData,
    });
  } catch {
    throw new Error("לא הצלחנו להתחבר לשרת. בדקו את החיבור ונסו שוב.");
  }

  if (!response.ok) {
    throw new Error("לא הצלחנו לקבל הערכה מקדימה כרגע. נסו שוב.");
  }

  const data = await response.json();
  if (!data?.evaluation || data.is_final !== false) {
    throw new Error("התקבלה תשובה לא תקינה משירות ההערכה.");
  }
  return data;
}