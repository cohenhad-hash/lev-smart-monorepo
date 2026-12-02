const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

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

  return response.json();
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

  return response.json();
}
