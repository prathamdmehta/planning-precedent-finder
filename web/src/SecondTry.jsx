import { day } from "./format.js";

// Not worth highlighting.
const SMALL = new Set("a an and at be by for from in is of on or the this to which will with".split(" "));

function key(word) {
  const plain = word.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  return SMALL.has(plain) ? "" : plain;
}
const wordsOf = (text) => new Set(text.split(/\s+/).map(key));

// Highlight the words that the other version doesn't have.
function Compared({ text, other }) {
  const known = wordsOf(other);
  return (
    <span>
      {text.split(/(\s+)/).map((part, i) =>
        key(part) && !known.has(key(part)) ? <mark key={i}>{part}</mark> : part,
      )}
    </span>
  );
}

const date = (value) => (value ? day.format(new Date(value)) : "date unknown");

export default function SecondTry({ first, later }) {
  const a = wordsOf(first.description);
  const b = wordsOf(later.description);
  const changed = [...a].some((w) => !b.has(w)) || [...b].some((w) => !a.has(w));

  return (
    <section className="second-try">
      <h3>What changed on the later try</h3>
      <dl>
        <dt className="refused">Refused (applied {date(first.received_date)})</dt>
        <dd className="refused">
          <Compared text={first.description} other={later.description} />
        </dd>
        <dt className="granted">Granted (applied {date(later.received_date)})</dt>
        <dd className="granted">
          <Compared text={later.description} other={first.description} />
        </dd>
      </dl>
      <p>
        {changed
          ? "Highlighted words are in one version only. Other changes may be in the drawings. "
          : "The wording is the same, so any change is in the drawings or documents. "}
        {later.source_url ? (
          <a href={later.source_url} target="_blank" rel="noreferrer">
            Open the granted file {later.app_number}
          </a>
        ) : (
          `The granted file is ${later.app_number}.`
        )}
      </p>
      <p className="caution">
        We matched these by location and wording, so check that they are the same project.
      </p>
    </section>
  );
}
