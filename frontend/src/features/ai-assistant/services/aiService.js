const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function readError(response, fallback) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
  } catch {
    // Keep the feature-specific fallback for non-JSON responses.
  }
  return fallback;
}

export async function sendChatMessage(message) {
  const response = await fetch(`${API_BASE_URL}/api/ai/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ message }),
  });

  if (!response.ok) {
    throw new Error(await readError(response, "שגיאה בתקשורת עם עוזר ה-AI."));
  }

  const data = await response.json();
  if (typeof data.reply !== "string" || !data.reply.trim()) {
    throw new Error("התקבלה תשובה ריקה מעוזר ה-AI.");
  }
  return data.reply;
}

export async function uploadSubmission({ file, studentId, assignmentId, userId, userRole }) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("student_id", studentId);
  formData.append("assignment_id", assignmentId);

  const headers = { Accept: "application/json" };
  if (userId) headers["X-User-Id"] = userId;
  if (userRole) headers["X-User-Role"] = userRole;

  const response = await fetch(`${API_BASE_URL}/api/ai/submissions/upload`, {
    method: "POST",
    headers,
    body: formData,
  });

  if (!response.ok) {
    throw new Error(
      await readError(response, "העלאת הקובץ נכשלה. נסו שוב.")
    );
  }

  return response.json();
}

export async function evaluateAssignment({ file, assignmentDescription, criteria, submissionId }) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("assignment_description", assignmentDescription);
  formData.append("criteria_json", JSON.stringify(criteria));
  if (submissionId) formData.append("submission_id", submissionId);

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/ai/evaluate`, {
      method: "POST",
      headers: { Accept: "application/json" },
      body: formData,
    });
  } catch {
    throw new Error("לא הצלחנו להתחבר לשרת לצורך ההערכה. בדקו את החיבור ונסו שוב.");
  }

  if (!response.ok) {
    throw new Error(await readError(response, "לא הצלחנו לבדוק את המטלה. נסו שוב."));
  }

  const data = await response.json();
  if (!data || !Array.isArray(data.criteria_results)) {
    throw new Error("התקבלה תשובה לא תקינה משירות ההערכה. נסו שוב.");
  }
  return data;
}
