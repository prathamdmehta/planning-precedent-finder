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

const OUTCOMES = { granted: "Granted", refused: "Refused", split: "Split" };

// These councils publish only the first 80 characters of each description.
const CUT_SHORT = [
  "Dun Laoghaire Rathdown County Council",
  "Wexford County Council",
];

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
          {OUTCOMES[item.outcome]}
        </span>
        <span className="where">{tidy(item.address) || "No address given"}</span>
        <span className="distance">{distance(item.distance_m)}</span>
        <span className="description">{tidy(item.description)}</span>
      </button>
      {open && (
        <p className="details">
          {item.outcome === "split" && "Part of this was granted and part refused. "}
          {item.received_date && `Applied ${day.format(new Date(item.received_date))}. `}
          {item.days_to_decision !== null &&
            `The council decided in ${plural(item.days_to_decision, "day")}. `}
          {CUT_SHORT.includes(item.authority) &&
            item.description.length >= 60 &&
            "This council’s descriptions can be cut short, so check the full file. "}
          {item.source_url ? (
            <a href={item.source_url} target="_blank" rel="noreferrer">
              Open council file {item.app_number}
            </a>
          ) : (
            // Some councils publish no links.
            `Search for ${item.app_number} on the ${item.authority} website.`
          )}
        </p>
      )}
    </li>
  );
}

function headline({ mode, refused_only, total, granted, refused, split }) {
  if (refused_only) {
    return mode === "words"
      ? `${plural(total, "refused case")} with these words`
      : `The ${total} most similar refused cases`;
  }
  const cases =
    mode === "words"
      ? `${plural(total, "case")} with these words`
      : `the ${total} most similar cases`;
  const splits = split ? `, ${split.toLocaleString("en-IE")} split` : "";
  return `${granted.toLocaleString("en-IE")} of ${cases} granted, ${refused.toLocaleString("en-IE")} refused${splits}`;
}

export default function Results({ query, result, error, loading, selected, onSelect, onChange }) {
  const shown = result?.query ?? query; // the search these results answer
  const near = shown.place ?? "your point";
  const wordsOnly = query.mode === "words";

  return (
    <section className="results" aria-busy={loading}>
      <div className="summary" aria-live="polite">
        {error && <p className="problem">{error}</p>}
        {!error && !result && <p>Searching…</p>}
        {result && result.total === 0 && (
          <>
            <h2>
              No {shown.refusedOnly ? "refused" : "decided"} cases match near {near}
            </h2>
            <p>
              Try {wordsOnly && "fewer words, such as “attic”, or "}a wider
              distance. This covers all of
              Ireland’s 26 counties since 2016.
            </p>
          </>
        )}
        {result && result.total > 0 && (
          <>
            <h2>{headline(result)}</h2>
            <p>
              Within {shown.km} km of {near} since 2016, after any appeal.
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
          Matching {wordsOnly ? "exact words only" : "words and meaning"}.{" "}
          <button className="switch" onClick={() => onChange({ mode: wordsOnly ? "both" : "words" })}>
            {wordsOnly ? "Match meaning too" : "Match exact words only"}
          </button>
        </p>
        <label className="refused-only">
          <input
            type="checkbox"
            checked={query.refusedOnly}
            onChange={(event) => onChange({ refusedOnly: event.target.checked })}
          />{" "}
          Show refused cases only
        </label>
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
