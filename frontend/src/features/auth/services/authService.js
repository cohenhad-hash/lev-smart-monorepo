const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const AUTH_TOKEN_KEY = "lev_smart_access_token";

export function getAccessToken() {
  return sessionStorage.getItem(AUTH_TOKEN_KEY);
}

function storeAccessToken(data, required) {
  if (typeof data?.accessToken === "string" && data.accessToken) {
    sessionStorage.setItem(AUTH_TOKEN_KEY, data.accessToken);
    return;
  }
  if (required) {
    throw new Error("שרת האימות לא החזיר אסימון התחברות.");
  }
}

async function parseErrorMessage(response, fallbackMessage) {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Ignore non-JSON error bodies
  }
  return fallbackMessage;
}

export async function loginUser({ email, password }) {
  sessionStorage.removeItem(AUTH_TOKEN_KEY);
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
  } catch {
    throw new Error("לא ניתן להתחבר לשרת כרגע. בדקו שהשרת פעיל ונסו שוב.");
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error("אימייל או סיסמה שגויים.");
    }
    const message = await parseErrorMessage(
      response,
      "אירעה שגיאה בהתחברות. נסו שוב מאוחר יותר."
    );
    throw new Error(message);
  }

  const data = await response.json();
  storeAccessToken(data, !data?.requiresTwoFactor);
  return data;
}

export async function verifyOtpCode({ email, code }) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/auth/2fa/verify`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code }),
    });
  } catch {
    throw new Error("לא ניתן להתחבר לשרת כרגע. בדקו שהשרת פעיל ונסו שוב.");
  }

  if (!response.ok) {
    if (response.status === 401) {
      const detail = await parseErrorMessage(response, "");
      const messages = {
        "Invalid 2FA code": "הקוד שגוי. בדקו אותו ונסו שוב.",
        "2FA code expired": "הקוד פג תוקף. התחברו מחדש כדי לקבל קוד חדש.",
        "No pending 2FA code found": "לא נמצאה בקשת אימות פעילה. התחברו מחדש.",
      };
      throw new Error(
        messages[detail] || "לא ניתן לאמת את הקוד. נסו להתחבר מחדש."
      );
    }
    const message = await parseErrorMessage(
      response,
      "אירעה שגיאה באימות הקוד. נסו שוב."
    );
    throw new Error(message);
  }

  const data = await response.json();
  storeAccessToken(data, true);
  return data;
}

export async function assignUserRole({ userId, role }) {
  const token = sessionStorage.getItem(AUTH_TOKEN_KEY);
  if (!token) {
    throw new Error("יש להתחבר לפני שינוי תפקיד.");
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/auth/role`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ userId, role }),
    });
  } catch {
    throw new Error("לא ניתן להתחבר לשרת כרגע. בדקו שהשרת פעיל ונסו שוב.");
  }

  if (!response.ok) {
    const message = await parseErrorMessage(
      response,
      "אירעה שגיאה בעדכון התפקיד. נסו שוב."
    );
    throw new Error(message);
  }

  return response.json();
}
