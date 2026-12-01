const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function explainFeedback({ submissionText, rubricExpectation, feedback }) {
  const response = await fetch(`${API_BASE_URL}/api/ai/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({
      submission_text: submissionText,
      rubric_expectation: rubricExpectation,
      feedback,
    }),
  });

  if (!response.ok) {
    throw new Error("לא הצלחנו לקבל הסבר כרגע.");
  }

  return response.json();
}