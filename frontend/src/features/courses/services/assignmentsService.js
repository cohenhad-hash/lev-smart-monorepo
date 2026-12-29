const API_BASE_URL = import.meta.env?.VITE_API_URL || "http://localhost:8000";

async function responseDetail(response, fallback) {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string") return data.detail;
  } catch {
    // ignore non-JSON
  }
  return fallback;
}

/**
 * שליפת מטלות לקורס
 * @param {string} courseId
 * @param {{ accessToken?: string, signal?: AbortSignal }} [options]
 * @returns {Promise<Array>}
 */
export async function getAssignments(courseId, { accessToken, signal } = {}) {
  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/api/courses/${encodeURIComponent(courseId)}/assignments`,
      {
        method: "GET",
        signal,
        headers: {
          ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        },
      },
    );
  } catch {
    throw new Error("אין חיבור לשרת. נסו שוב.");
  }

  if (response.status === 401) throw new Error("יש להתחבר מחדש.");
  if (response.status === 403) throw new Error("אין גישה למטלות בקורס הזה.");
  if (response.status === 404) throw new Error("הקורס אינו זמין.");
  if (!response.ok) {
    throw new Error(await responseDetail(response, "טעינת המטלות נכשלה."));
  }

  try {
    return await response.json();
  } catch {
    throw new Error("התקבלה תשובה לא תקינה מהשרת.");
  }
}

/**
 * יצירת מטלה חדשה בקורס
 * @param {string} courseId
 * @param {{ title: string, description?: string, dueDate: string, file?: File, accessToken: string }} payload
 * @returns {Promise<Object>}
 */
export async function createAssignment(
  courseId,
  { title, description, dueDate, file, accessToken },
) {
  const formData = new FormData();
  formData.append("title", String(title ?? "").trim());
  formData.append("due_date", String(dueDate)); // ISO 8601 UTC
  if (description) formData.append("description", description);
  if (file) formData.append("file", file);

  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/api/courses/${encodeURIComponent(courseId)}/assignments`,
      {
        method: "POST",
        headers: { Authorization: `Bearer ${accessToken}` },
        body: formData,
      },
    );
  } catch {
    throw new Error("לא ניתן להתחבר לשרת. בדקו את החיבור ונסו שוב.");
  }

  if (response.status === 401) {
    throw new Error("פג תוקף ההתחברות. התחברו מחדש ונסו שוב.");
  }
  if (response.status === 403) {
    throw new Error("אין לכם הרשאה ליצור מטלה בקורס הזה.");
  }
  if (response.status === 413) {
    throw new Error("הקובץ גדול מדי. הגודל המרבי הוא 25 MiB.");
  }
  if (response.status === 400) {
    throw new Error(await responseDetail(response, "פרטי המטלה אינם תקינים."));
  }
  if (!response.ok) {
    throw new Error(
      await responseDetail(response, "שמירת המטלה נכשלה. נסו שוב."),
    );
  }
  if (response.status !== 201) {
    throw new Error("התקבלה תשובה לא צפויה מהשרת לאחר יצירת המטלה.");
  }

  try {
    return await response.json();
  } catch {
    throw new Error("התקבלה תשובה לא תקינה מהשרת לאחר יצירת המטלה.");
  }
}
