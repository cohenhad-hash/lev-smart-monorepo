const API_BASE_URL = import.meta.env?.VITE_API_URL || "http://localhost:8000";
const AUTH_TOKEN_KEY = "lev_smart_access_token";

function resolveAccessToken(explicitToken) {
  if (explicitToken) return explicitToken;
  try {
    return sessionStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

function buildHeaders(accessToken) {
  const headers = {
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  const resolvedToken = resolveAccessToken(accessToken);
  if (resolvedToken) {
    headers.Authorization = `Bearer ${resolvedToken}`;
  }
  return headers;
}

async function readErrorMessage(response, fallback) {
  if (response.status === 401) {
    return "יש להתחבר כדי לפתוח צ'אט על העבודה.";
  }
  if (response.status === 403) {
    return "אין לך הרשאה לגשת לצ'אט של עבודה אחרת.";
  }
  try {
    const data = await response.json();
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Keep Hebrew fallback if response body is not JSON.
  }
  return fallback;
}

export async function createOrResumeSubmissionChat({
  submissionId,
  context,
  accessToken = null,
}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/ai/submission-chats`, {
      method: "POST",
      headers: buildHeaders(accessToken),
      body: JSON.stringify({
        submission_id: submissionId,
        context,
      }),
    });
  } catch {
    throw new Error("לא הצלחנו להתחבר לשרת כדי לפתוח את הצ'אט. בדקו את החיבור ונסו שוב.");
  }

  if (!response.ok) {
    throw new Error(
      await readErrorMessage(response, "לא הצלחנו לפתוח צ'אט על העבודה כרגע.")
    );
  }

  return response.json();
}

export async function fetchSubmissionChat({ chatId, accessToken = null }) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/ai/submission-chats/${encodeURIComponent(chatId)}`, {
      method: "GET",
      headers: buildHeaders(accessToken),
    });
  } catch {
    throw new Error("לא הצלחנו לטעון את היסטוריית הצ'אט כרגע.");
  }

  if (!response.ok) {
    throw new Error(
      await readErrorMessage(response, "לא הצלחנו לטעון את היסטוריית הצ'אט.")
    );
  }

  return response.json();
}

export async function sendSubmissionChatMessage({
  chatId,
  message,
  accessToken = null,
}) {
  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/api/ai/submission-chats/${encodeURIComponent(chatId)}/messages`,
      {
        method: "POST",
        headers: buildHeaders(accessToken),
        body: JSON.stringify({ message }),
      }
    );
  } catch {
    throw new Error("לא הצלחנו להתחבר לשרת כדי לשלוח את ההודעה. נסו שוב.");
  }

  if (!response.ok) {
    throw new Error(
      await readErrorMessage(response, "לא הצלחנו לקבל תשובה מה־AI כרגע. נסו שוב.")
    );
  }

  return response.json();
}
