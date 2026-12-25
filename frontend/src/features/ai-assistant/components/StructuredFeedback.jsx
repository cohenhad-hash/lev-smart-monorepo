const SECTIONS = [
  { key: "good", title: "מה בוצע טוב", icon: "✓" },
  { key: "fix", title: "מה לתקן", icon: "!" },
  { key: "improve", title: "הצעה לשיפור", icon: "➜" },
];

export default function StructuredFeedback({ feedback }) {
  return (
    <div className="sf-sections">
      {SECTIONS.map((section) => {
        const points = feedback[section.key] || [];
        const titleId = `sf-title-${section.key}`;
        return (
          <section
            key={section.key}
            className={`sf-section sf-${section.key}`}
            aria-labelledby={titleId}
          >
            <h3 id={titleId} className="sf-title">
              <span className="sf-icon" aria-hidden="true">{section.icon}</span>
              {section.title}
              <span className="sf-count">({points.length})</span>
            </h3>
            {points.length === 0 ? (
              <p className="sf-none">אין נקודות בחלק הזה.</p>
            ) : (
              <ul className="sf-points">
                {points.map((point, index) => (
                  <li key={index}>
                    <strong>{point.criterion}</strong>
                    <p>{point.text}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}