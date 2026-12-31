const API_BASE_URL = import.meta.env?.VITE_API_URL || "http://localhost:8000";
export const AUTH_TOKEN_KEY = "lev_smart_access_token";
export const AUTH_USER_KEY = "lev_smart_user";
export const PENDING_2FA_EMAIL_KEY = "lev_smart_pending_2fa_email";
const LEGACY_AUTH_TOKEN_KEY = "accessToken";

export function getAccessToken() {
  return sessionStorage.getItem(AUTH_TOKEN_KEY);
}

export function clearAuthSession() {
  sessionStorage.removeItem(AUTH_TOKEN_KEY);
  sessionStorage.removeItem(AUTH_USER_KEY);
  sessionStorage.removeItem(PENDING_2FA_EMAIL_KEY);
  sessionStorage.removeItem(LEGACY_AUTH_TOKEN_KEY);
}

export async function logoutUser() {
  const token = getAccessToken();

  try {
    if (token) {
      await fetch(`${API_BASE_URL}/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
    }
  } catch {
    // Client state is cleared even when the server cannot be reached.
  } finally {
    clearAuthSession();
  }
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
      throw new Error("קוד האימות שגוי או שפג תוקפו. נסו שוב.");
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
