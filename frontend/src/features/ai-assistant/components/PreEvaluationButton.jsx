export default function PreEvaluationButton({ file, isLoading, onClick }) {
  if (!file) return null;

  return (
    <button
      type="button"
      className="pre-eval-button"
      onClick={onClick}
      disabled={isLoading}
    >
      {isLoading ? "מכינים הערכה מקדימה..." : "קבל הערכה מקדימה"}
    </button>
  );
}