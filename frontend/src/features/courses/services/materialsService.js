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


const API = import.meta.env?.VITE_API_URL || "http://localhost:8000";

async function request(course, token, suffix, signal) {
  if (!token) throw new Error("יש להתחבר מחדש");
  let response;
  try {
    response = await fetch(API + "/api/courses/" + encodeURIComponent(course) + "/materials" + suffix,
      { headers: { Authorization: "Bearer " + token }, signal, cache: "no-store" });
  } catch {
    throw new Error("אין חיבור לשרת. נסו שוב");
  }
  const errors = {401: "יש להתחבר מחדש", 403: "אין הרשאה לקורס", 404: "הקובץ לא נמצא",
    415: "התצוגה אינה נתמכת. אפשר להוריד את הקובץ", 503: "השירות אינו זמין כרגע"};
  if (!response.ok) throw new Error(errors[response.status] || "טעינת החומרים נכשלה");
  return response;
}

export async function listMaterials(course, token, signal) {
  const rows = await (await request(course, token, "", signal)).json();
  if (!Array.isArray(rows)) throw new Error("רשימת החומרים אינה תקינה");
  return rows;
}

export async function listFolders(course, token, signal) {
  return (await request(course, token, "/folders", signal)).json();
}

export function groupMaterials(topics, rows) {
  const groups = topics.map(t => ({ ...t, files: [] }));
  const index = new Map(groups.map(g => [g.id, g]));
  const other = { id: "other", name: "חומרים ללא תיקייה מזוהה", files: [] };
  const root = { id: "root", name: "חומרי הקורס", files: [] };
  for (const row of rows) {
    const folder = row.folder_id === null ? root : index.get(row.folder_id ?? row.topic_id);
    (folder || other).files.push(row);
  }
  if (root.files.length) groups.unshift(root);
  if (other.files.length) groups.push(other);
  return groups;
}

export async function getFile(course, token, row, download, signal) {
  const response = await request(course, token, "/" + encodeURIComponent(row.id) +
    "/file?download=" + download, signal);
  const blob = await response.blob();
  if (!download && !/^(application\/pdf|image\/(jpeg|png)|text\/plain)(;|$)/i.test(blob.type))
    throw new Error("לא ניתן להציג קובץ זה");
  const encoded = response.headers.get("Content-Disposition")?.match(/filename\*=UTF-8''([^;]+)/i);
  return { blob, name: encoded ? decodeURIComponent(encoded[1]) : row.original_filename || row.title };
}

