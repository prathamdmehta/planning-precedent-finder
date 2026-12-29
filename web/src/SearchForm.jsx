import { useState } from "react";

import { COUNTIES, PLACES, placeLabel } from "./places.js";

const DISTANCES = [1, 2, 5, 10, 20];
const ON_MAP = "map";

export default function SearchForm({ query, onSearch }) {
  const [text, setText] = useState(query.text);
  const [place, setPlace] = useState(query.place ?? ON_MAP);
  const [km, setKm] = useState(query.km);

  function submit(event) {
    event.preventDefault();
    const point = PLACES.find((p) => placeLabel(p) === place) ?? query;
    onSearch({
      ...query,
      text: text.trim(),
      place: place === ON_MAP ? null : place,
      lat: point.lat,
      lng: point.lng,
      km,
    });
  }

  return (
    <header className="notice">
      <h1>What happened when your neighbours applied?</h1>
      <form onSubmit={submit}>
        <p className="sentence">
          I’d like to build a{" "}
          <input
            aria-label="What you want to build"
            value={text}
            onChange={(event) => setText(event.target.value)}
            required
            minLength={3}
            maxLength={200}
          />{" "}
          within{" "}
          <select
            aria-label="Distance"
            value={km}
            onChange={(event) => setKm(Number(event.target.value))}
          >
            {DISTANCES.map((n) => (
              <option key={n} value={n}>
                {n} km
              </option>
            ))}
          </select>{" "}
          of{" "}
          <select
            aria-label="Place"
            value={place}
            onChange={(event) => setPlace(event.target.value)}
          >
            {query.place === null && (
              <option value={ON_MAP}>my point on the map</option>
            )}
            {COUNTIES.map((county) => (
              <optgroup key={county} label={county}>
                {PLACES.filter((p) => p.county === county).map((p) => (
                  <option key={p.name} value={placeLabel(p)}>
                    {placeLabel(p)}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </p>
        <button>Find similar cases</button>
      </form>
    </header>
  );
}
