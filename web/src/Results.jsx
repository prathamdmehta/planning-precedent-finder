import { useEffect, useRef } from "react";

const day = new Intl.DateTimeFormat("en-IE", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

const plural = (n, word) => `${n.toLocaleString("en-IE")} ${word}${n === 1 ? "" : "s"}`;

function distance(metres) {
  return metres < 1000 ? `${metres} m away` : `${(metres / 1000).toFixed(1)} km away`;
}

// Council text often starts mid-sentence and has spaces before commas.
function tidy(text) {
  const clean = (text ?? "").replace(/\s+,/g, ",").trim();
  return clean.charAt(0).toUpperCase() + clean.slice(1);
}

function Case({ item, open, onSelect }) {
  const ref = useRef(null);

  useEffect(() => {
    if (open) ref.current.scrollIntoView({ block: "nearest" });
  }, [open]);

  return (
    <li ref={ref} className={open ? "case open" : "case"}>
      <button
        className="case-toggle"
        aria-expanded={open}
        onClick={() => onSelect(open ? null : item.id)}
      >
        <span className={`outcome ${item.outcome}`}>
          {item.outcome === "granted" ? "Granted" : "Refused"}
        </span>
        <span className="where">{tidy(item.address) || "No address given"}</span>
        <span className="distance">{distance(item.distance_m)}</span>
        <span className="description">{tidy(item.description)}</span>
      </button>
      {open && (
        <p className="details">
          {item.received_date && `Applied ${day.format(new Date(item.received_date))}. `}
          {item.days_to_decision !== null &&
            `The council decided in ${plural(item.days_to_decision, "day")}. `}
          {item.source_url && (
            <a href={item.source_url} target="_blank" rel="noreferrer">
              Open council file {item.app_number}
            </a>
          )}
        </p>
      )}
    </li>
  );
}

export default function Results({ query, result, error, loading, selected, onSelect, onMode }) {
  const near = query.place ?? "your point";
  const byMeaning = query.mode === "meaning";

  return (
    <section className="results" aria-busy={loading}>
      <div className="summary" aria-live="polite">
        {error && <p className="problem">{error}</p>}
        {!error && !result && <p>Searching…</p>}
        {result && result.total === 0 && (
          <>
            <h2>No decided cases match near {near}</h2>
            <p>
              Try {byMeaning ? "" : "fewer words, such as “attic”, or "}a wider
              distance. This covers County Kildare since 2017.
            </p>
          </>
        )}
        {result && result.total > 0 && (
          <>
            <h2>
              {result.granted.toLocaleString("en-IE")} of{" "}
              {result.mode === "meaning"
                ? `the ${result.total} most similar cases`
                : `${plural(result.total, "case")} with these words`}{" "}
              granted, {result.refused} refused
            </h2>
            <p>
              Within {query.km} km of {near}, after any appeal.
              {result.median_days !== null &&
                ` The council typically took ${plural(result.median_days, "day")} to decide.`}
            </p>
            <p className="caution">
              This is what happened before, not your chance of approval.
              Withdrawn and incomplete applications aren’t counted.
            </p>
            {result.total > result.cases.length && (
              <p>Showing the best {result.cases.length} matches.</p>
            )}
          </>
        )}
        <p>
          Matching {byMeaning ? "by meaning" : "exact words"}.{" "}
          <button className="switch" onClick={() => onMode(byMeaning ? "words" : "meaning")}>
            {byMeaning ? "Match exact words instead" : "Match by meaning instead"}
          </button>
        </p>
      </div>
      <ul className="cases">
        {result?.cases.map((item) => (
          <Case
            key={item.id}
            item={item}
            open={item.id === selected}
            onSelect={onSelect}
          />
        ))}
      </ul>
      <footer>
        Data: National Planning Applications, Department of Housing, CC BY 4.0.
      </footer>
    </section>
  );
}
