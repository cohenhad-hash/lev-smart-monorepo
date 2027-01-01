const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const AUTH_TOKEN_KEY = "lev_smart_access_token";
const AUTH_USER_KEY = "lev_smart_user";

function storeAccessToken(data, required) {
  if (typeof data?.accessToken === "string" && data.accessToken) {
    sessionStorage.setItem(AUTH_TOKEN_KEY, data.accessToken);
  } else if (required) {
    throw new Error("שרת האימות לא החזיר אסימון התחברות.");
  }
  if (data?.user) {
    sessionStorage.setItem(AUTH_USER_KEY, JSON.stringify(data.user));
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

async function requestProfile({ method = "GET", body } = {}) {
  const token = sessionStorage.getItem(AUTH_TOKEN_KEY);
  if (!token) {
    const error = new Error("יש להתחבר כדי לצפות בפרופיל ולעדכן אותו.");
    error.status = 401;
    throw error;
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/auth/profile`, {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new Error("לא ניתן להתחבר לשרת כרגע. בדקו שהשרת פעיל ונסו שוב.");
  }

  if (!response.ok) {
    const message = response.status === 401
      ? "ההתחברות פגה או שאינה תקפה. התחברו מחדש כדי להמשיך."
      : await parseErrorMessage(
          response,
          method === "PATCH"
            ? "אירעה שגיאה בשמירת הפרטים. נסו שוב מאוחר יותר."
            : "אירעה שגיאה בטעינת הפרופיל. נסו שוב מאוחר יותר."
        );
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return response.json();
}

export function getProfile() {
  return requestProfile();
}

export function updateProfile({ fullName }) {
  return requestProfile({ method: "PATCH", body: { fullName } });
}

async function requestProfileEmailChange(endpoint, body) {
  const token = sessionStorage.getItem(AUTH_TOKEN_KEY);
  if (!token) {
    const error = new Error("יש להתחבר כדי לשנות את כתובת האימייל.");
    error.status = 401;
    throw error;
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/auth/profile/email/${endpoint}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("לא ניתן להתחבר לשרת כרגע. בדקו שהשרת פעיל ונסו שוב.");
  }

  if (!response.ok) {
    const statusMessages = endpoint === "request"
      ? {
          400: "כתובת האימייל החדשה זהה לכתובת הנוכחית.",
          401: "ההתחברות פגה או שאינה תקפה. התחברו מחדש כדי להמשיך.",
          409: "כתובת האימייל הזו כבר משויכת לחשבון אחר.",
        }
      : {
          400: "קוד האימות פג תוקף. התחילו את תהליך שינוי האימייל מחדש.",
          401: "קוד האימות שגוי או שההתחברות פגה. בדקו את הקוד או התחברו מחדש.",
          409: "כתובת האימייל הזו כבר משויכת לחשבון אחר.",
        };
    const message = statusMessages[response.status]
      || await parseErrorMessage(
        response,
        endpoint === "request"
          ? "לא ניתן לשלוח קוד אימות כרגע. נסו שוב."
          : "לא ניתן לאמת את הקוד כרגע. נסו שוב."
      );
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return response.json();
}

export function requestEmailChange({ newEmail }) {
  return requestProfileEmailChange("request", { newEmail });
}

export function verifyEmailChange({ code }) {
  return requestProfileEmailChange("verify", { code });
}
