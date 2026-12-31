import { useEffect, useRef } from "react";

import { day, tidy } from "./format.js";
import Reasons, { CommonReasons, isRefusal } from "./Reasons.jsx";
import SecondTry from "./SecondTry.jsx";

const plural = (n, one, many = `${one}s`) => `${n.toLocaleString("en-IE")} ${n === 1 ? one : many}`;

function distance(metres) {
  return metres < 1000 ? `${metres} m away` : `${(metres / 1000).toFixed(1)} km away`;
}

const OUTCOMES = { granted: "Granted", refused: "Refused", split: "Split" };

// These councils publish only the first 80 characters of each description.
const CUT_SHORT = [
  "Dun Laoghaire Rathdown County Council",
  "Wexford County Council",
];

const NOTHING_FOUND = {
  all: "decided cases match",
  refused: "refused cases match",
  second_try: "cases refused at first, then granted",
  reasons: "cases with known refusal reasons",
};

const SHOW = {
  all: "All cases",
  refused: "Refused cases only",
  second_try: "Refused at first, then granted",
  reasons: "Cases with known refusal reasons",
};

const hasReasons = ({ appeal }) => (appeal?.reasons ?? []).some(isRefusal);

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
        {!open && hasReasons(item) && (
          <span className="later">
            {item.outcome === "granted"
              ? "Refused by the council, then allowed on appeal. See why."
              : "See why it was refused."}
          </span>
        )}
        {!open && item.second_try && (
          <span className="later">Granted on a later try. See what changed.</span>
        )}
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
      {open && <Reasons outcome={item.outcome} appeal={item.appeal} />}
      {open && item.second_try && <SecondTry first={item} later={item.second_try} />}
    </li>
  );
}

function headline({ mode, show, total, granted, refused, split }) {
  if (show === "second_try") {
    return mode === "words"
      ? `${plural(total, "case")} with these words refused at first, then granted`
      : `${plural(total, "close match", "close matches")} refused at first, then granted`;
  }
  if (show === "reasons") {
    return `${plural(total, mode === "words" ? "case" : "close match", mode === "words" ? "cases" : "close matches")} with known refusal reasons`;
  }
  if (show === "refused") {
    return mode === "words"
      ? `${plural(total, "refused case")} with these words`
      : `${plural(total, "refused close match", "refused close matches")}`;
  }
  const cases =
    mode === "words"
      ? `${plural(total, "case")} with these words`
      : plural(total, "close match", "close matches");
  const splits = split ? `, ${split.toLocaleString("en-IE")} split` : "";
  return `${granted.toLocaleString("en-IE")} of ${cases} granted, ${refused.toLocaleString("en-IE")} refused${splits}`;
}

function CaseList({ cases, selected, onSelect }) {
  return (
    <ul className="cases">
      {cases.map((item) => (
        <Case
          key={item.id}
          item={item}
          open={item.id === selected}
          onSelect={onSelect}
        />
      ))}
    </ul>
  );
}

export default function Results({ query, result, error, loading, selected, onSelect, onChange }) {
  const shown = result?.query ?? query; // the search these results answer
  const near = shown.place ?? "your point";
  const wordsOnly = query.mode === "words";
  const cases = result?.cases ?? [];
  const lessSimilar = cases.filter((item) => !item.close);
  const listProps = { selected, onSelect };

  return (
    <section className="results" aria-busy={loading}>
      <div className="summary" aria-live="polite">
        {error && <p className="problem">{error}</p>}
        {!error && !result && <p>Searching…</p>}
        {result && result.cases.length === 0 && (
          <>
            <h2>
              No {NOTHING_FOUND[shown.show]} near {near}
            </h2>
            <p>
              Try {wordsOnly && "fewer words, such as “attic”, or "}a wider
              distance. This covers all of
              Ireland’s 26 counties since 2016.
            </p>
          </>
        )}
        {result && result.cases.length > 0 && result.total === 0 && (
          <>
            <h2>No close matches near {near}</h2>
            <p>
              The cases below are the nearest we found, but they may be quite
              different. Try other words or a wider distance.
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
        <CommonReasons cases={cases.filter((item) => item.close)} />
        {result && shown.show !== "second_try" && result.refused + result.split > 0 && (
          <p>
            <button className="switch" onClick={() => onChange({ show: "second_try" })}>
              See how others got a yes after a refusal
            </button>
          </p>
        )}
        <p>
          Matching {wordsOnly ? "exact words only" : "words and meaning"}.{" "}
          <button className="switch" onClick={() => onChange({ mode: wordsOnly ? "best" : "words" })}>
            {wordsOnly ? "Match meaning too" : "Match exact words only"}
          </button>
        </p>
        <label className="show">
          Show{" "}
          <select
            value={query.show}
            onChange={(event) => onChange({ show: event.target.value })}
          >
            {Object.entries(SHOW).map(([value, text]) => (
              <option key={value} value={value}>
                {text}
              </option>
            ))}
          </select>
        </label>
      </div>
      <CaseList {...listProps} cases={cases.filter((item) => item.close)} />
      {lessSimilar.length > 0 && (
        <>
          <h2 className="less-similar">
            Less similar cases
            <span>Not counted above.</span>
          </h2>
          <CaseList {...listProps} cases={lessSimilar} />
        </>
      )}
      <footer>
        Data: National Planning Applications, Department of Housing, and appeal papers from An
        Coimisiún Pleanála, CC BY 4.0. Names removed and reasons sorted by us.
      </footer>
    </section>
  );
}
