import { useEffect, useState } from "react";

import { fetchSimilar } from "./api.js";
import CaseMap from "./CaseMap.jsx";
import { PLACES, placeLabel } from "./places.js";
import Results from "./Results.jsx";
import SearchForm from "./SearchForm.jsx";

const maynooth = PLACES.find((place) => place.name === "Maynooth");

export default function App() {
  // `query` is the search being shown. Changing it triggers a new request.
  const [query, setQuery] = useState({
    text: "two storey extension",
    place: placeLabel(maynooth),
    lat: maynooth.lat,
    lng: maynooth.lng,
    km: 2,
    mode: "both", // words and meaning; or just "words"
    show: "all", // or "refused", or "second_try" (refused, then granted)
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null); // a case id, or null

  useEffect(() => {
    // If the query changes before the answer arrives, drop the old request,
    // so a slow old answer can never replace a newer one.
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setSelected(null);
    fetchSimilar(query, controller.signal)
      .then((data) => {
        // Keep the search with its answer: while the next one loads, the old
        // results must not appear under the new place name.
        setResult({ ...data, query });
        setLoading(false);
      })
      .catch((problem) => {
        if (controller.signal.aborted) return;
        setResult(null);
        setError(problem.message);
        setLoading(false);
      });
    return () => controller.abort();
  }, [query]);

  const cases = result?.cases ?? [];

  return (
    <>
      <SearchForm
        // A map click changes the place outside the form, so start it afresh.
        key={`${query.lat},${query.lng}`}
        query={query}
        onSearch={setQuery}
      />
      <main>
        <Results
          query={query}
          result={result}
          error={error}
          loading={loading}
          selected={selected}
          onSelect={setSelected}
          onChange={(change) => setQuery({ ...query, ...change })}
        />
        <CaseMap
          query={query}
          cases={cases}
          selected={selected}
          onSelect={setSelected}
          onMove={({ lat, lng }) =>
            setQuery({ ...query, place: null, lat, lng })
          }
        />
      </main>
    </>
  );
}
