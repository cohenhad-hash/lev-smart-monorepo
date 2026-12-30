const KEY_BADGE_META = {
  PK: {
    label: "PK",
    ariaLabel: "מפתח ראשי (Primary Key)",
    className: "example-key-badge example-key-pk",
  },
  FK: {
    label: "FK",
    ariaLabel: "מפתח זר (Foreign Key)",
    className: "example-key-badge example-key-fk",
  },
  "PK+FK": {
    label: "PK+FK",
    ariaLabel: "מפתח ראשי וזר (Composite Primary & Foreign Key)",
    className: "example-key-badge example-key-pkfk",
  },
};

export default function ExampleTablePreview({ tables = [], code = null }) {
  const hasTables = Array.isArray(tables) && tables.length > 0;
  const hasCode = typeof code === "string" && code.trim().length > 0;

  return (
    <div className="example-preview-stack">
      {hasTables && (
        <div className="example-tables-list">
          {tables.map((table) => (
            <div className="example-table-card" key={table.name}>
              <div className="example-table-header">
                <span className="example-table-icon" aria-hidden="true">▤</span>
                <strong dir="ltr">
                  <bdi>{table.name}</bdi>
                </strong>
              </div>
              <div className="example-table-scroll">
                <table className="example-schema-table" aria-label={`טבלת ${table.name}`}>
                  <thead>
                    <tr>
                      <th scope="col">עמודה</th>
                      <th scope="col">מפתח</th>
                    </tr>
                  </thead>
                  <tbody>
                    {table.columns.map((col) => {
                      const badge = KEY_BADGE_META[col.key_type] || null;
                      return (
                        <tr key={`${table.name}-${col.name}`}>
                          <td>
                            <span className="example-col-name" dir="ltr">
                              <bdi>{col.name}</bdi>
                            </span>
                            {col.references && (
                              <span className="example-col-ref" dir="ltr">
                                → <bdi>{col.references}</bdi>
                              </span>
                            )}
                          </td>
                          <td>
                            {badge ? (
                              <span
                                className={badge.className}
                                title={badge.ariaLabel}
                                aria-label={badge.ariaLabel}
                              >
                                {badge.label}
                              </span>
                            ) : (
                              <span className="example-key-none" aria-label="עמודה רגילה">
                                —
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}

      {hasCode && (
        <pre className="example-code-block" dir="ltr">
          <code>{code}</code>
        </pre>
      )}
    </div>
  );
}
