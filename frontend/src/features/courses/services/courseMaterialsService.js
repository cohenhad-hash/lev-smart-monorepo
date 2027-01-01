const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function responseDetail(response, fallback) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
  } catch {
    // Use the status-specific message when the response is not JSON.
  }
  return fallback;
}

export async function uploadCourseMaterial({
  courseId,
  accessToken,
  file,
  title,
  folderId,
}) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("title", title);
  if (folderId) formData.append("folder_id", folderId);

  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/api/courses/${encodeURIComponent(courseId)}/materials`,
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
    throw new Error("אין לכם הרשאה להעלות חומר לקורס הזה.");
  }
  if (response.status === 413) {
    throw new Error("הקובץ גדול מדי. הגודל המרבי הוא 25 MiB.");
  }
  if (response.status === 400) {
    throw new Error(
      await responseDetail(response, "הקובץ או פרטי ההעלאה אינם תקינים."),
    );
  }
  if (!response.ok) {
    throw new Error(
      await responseDetail(response, "העלאת חומר הלימוד נכשלה. נסו שוב."),
    );
  }
  if (response.status !== 201) {
    throw new Error("התקבלה תשובה לא צפויה מהשרת לאחר ההעלאה.");
  }

  try {
    return await response.json();
  } catch {
    throw new Error("התקבלה תשובה לא תקינה מהשרת לאחר ההעלאה.");
  }
}
