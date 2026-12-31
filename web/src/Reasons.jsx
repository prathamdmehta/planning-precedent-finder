// Why a case was refused, from the official appeal papers.
import { tidy } from "./format.js";

export const isRefusal = ({ source }) => source === "council" || source === "final";
const topicsOf = (reasons) => [...new Set(reasons.flatMap((item) => item.topics))];

function ReasonList({ title, reasons }) {
  if (reasons.length === 0) return null;
  const topics = topicsOf(reasons);
  return (
    <>
      <h3>{title}</h3>
      {topics.length > 0 && (
        <ul className="topics">
          {topics.map((topic) => (
            <li key={topic}>{topic}</li>
          ))}
        </ul>
      )}
      <details open={topics.length === 0}>
        <summary>Read the official wording</summary>
        <ol>
          {reasons.map((item) => (
            <li key={item.reason}>{tidy(item.reason)}</li>
          ))}
        </ol>
      </details>
    </>
  );
}

function Paper({ url, children }) {
  return (
    url && (
      <a href={url} target="_blank" rel="noreferrer">
        {children}
      </a>
    )
  );
}

export default function Reasons({ outcome, appeal }) {
  const from = (source) => (appeal?.reasons ?? []).filter((item) => item.source === source);
  const [council, final, change, allowed] = ["council", "final", "change", "allowed"].map(from);

  if (!council.length && !final.length) {
    if (outcome === "granted") return null;
    return (
      <p className="no-reason">
        We don’t have the reasons for this one. The council’s file will have them, in the
        decision notice.
      </p>
    );
  }

  return (
    <section className="reasons">
      <ReasonList
        title={council.length ? "Why it was refused on appeal" : "Why it was refused"}
        reasons={final}
      />
      <ReasonList title="Why the council refused it" reasons={council} />
      {allowed.length + change.length > 0 && (
        <>
          <h3>What changed to get a yes</h3>
          {change.length > 0 && <p>The appeal allowed it on condition that:</p>}
          <ul className="changes">
            {change.map((item) => (
              <li key={item.reason}>{tidy(item.reason)}</li>
            ))}
          </ul>
          {appeal.new_plans && <p>Changed plans were sent in before the decision.</p>}
          {!change.length && !appeal.new_plans && (
            <p>
              We found no design change in the decision, so the appeal may simply have disagreed
              with the council.
            </p>
          )}
        </>
      )}
      <ReasonList title="Why the appeal allowed it" reasons={allowed} />
      <p>
        <Paper url={appeal.order_url}>Signed decision (PDF)</Paper>
        <Paper url={appeal.report_url}>Inspector’s report (PDF)</Paper>
      </p>
      <p className="caution">
        Our program sorted these reasons into topics, so check the official wording.
        {appeal.scanned && " This decision was read from a scan and may have small typing mistakes."}
      </p>
    </section>
  );
}

// The topics that come up most in the refused cases of a search.
export function CommonReasons({ cases }) {
  const counts = new Map();
  let known = 0;
  for (const { appeal } of cases) {
    const reasons = (appeal?.reasons ?? []).filter(isRefusal);
    if (reasons.length === 0) continue;
    known += 1;
    for (const topic of topicsOf(reasons)) counts.set(topic, (counts.get(topic) ?? 0) + 1);
  }
  if (known < 2 || counts.size === 0) return null;

  const top = [...counts].sort((a, b) => b[1] - a[1]).slice(0, 4);
  return (
    <div className="common">
      <h3>What went wrong in the {known} cases with known reasons</h3>
      <ul>
        {top.map(([topic, count]) => (
          <li key={topic}>
            {topic} <span>{count} of {known}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
