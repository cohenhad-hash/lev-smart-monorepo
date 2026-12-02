const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const NETWORK_ERROR_MESSAGE =
  "לא הצלחנו להתחבר לשרת כדי ליצור הסבר. בדקו את החיבור ונסו שוב.";
const SERVER_ERROR_MESSAGE =
  "לא הצלחנו ליצור הסבר כרגע. ייתכן שיש תקלה זמנית בשירות.";
const INVALID_RESPONSE_MESSAGE =
  "התקבלה תשובה לא תקינה מהשרת. נסו שוב.";

export async function explainFeedback({ submissionText, rubricExpectation, feedback }) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/ai/explain`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({
        submission_text: submissionText,
        rubric_expectation: rubricExpectation,
        feedback,
      }),
    });
  } catch {
    throw new Error(NETWORK_ERROR_MESSAGE);
  }

  if (!response.ok) {
    throw new Error(SERVER_ERROR_MESSAGE);
  }

  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(INVALID_RESPONSE_MESSAGE);
  }

  if (typeof data?.explanation !== "string" || !data.explanation.trim()) {
    throw new Error(INVALID_RESPONSE_MESSAGE);
  }

  return data;
}