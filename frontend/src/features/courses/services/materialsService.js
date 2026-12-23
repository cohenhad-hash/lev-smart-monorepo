const API_BASE_URL = import.meta?.env?.VITE_API_URL || "http://localhost:8000";

export async function updateMaterial(courseId, materialId, accessToken, { title, description, topic_id, file } = {}) {
  const url = `${API_BASE_URL}/api/courses/${encodeURIComponent(courseId)}/materials/${encodeURIComponent(materialId)}`;
  const form = new FormData();
  if (title != null) form.append("title", String(title).trim());
  if (description != null) form.append("description", String(description).trim());
  if (topic_id != null) form.append("topic_id", topic_id);
  if (file) form.append("file", file);

  let response;
  try {
    response = await fetch(url, {
      method: "PUT",
      headers: { Authorization: `Bearer ${accessToken}` },
      body: form,
    });
  } catch {
    throw new Error("אין חיבור לשרת. נסו שוב.");
  }

  if (response.status === 401) throw new Error("יש להתחבר מחדש.");
  if (response.status === 403) throw new Error("אין לך הרשאה לעדכן חומר זה.");
  if (response.status === 404) throw new Error("החומר לא נמצא.");
  if (!response.ok) throw new Error("עדכון החומר נכשל.");
  return response.json();
}

export async function deleteMaterial(courseId, materialId, accessToken) {
  const url = `${API_BASE_URL}/api/courses/${encodeURIComponent(courseId)}/materials/${encodeURIComponent(materialId)}`;
  let response;
  try {
    response = await fetch(url, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${accessToken}` },
    });
  } catch {
    throw new Error("אין חיבור לשרת. נסו שוב.");
  }

  if (response.status === 401) throw new Error("יש להתחבר מחדש.");
  if (response.status === 403) throw new Error("אין לך הרשאה למחוק חומר זה.");
  if (response.status === 404) throw new Error("החומר לא נמצא.");
  if (!response.ok) throw new Error("מחיקת החומר נכשלה.");
  return true;
}
