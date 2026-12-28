const MESSAGES = {
  422: "That search didn't work. Use at least 3 letters, and a point in Ireland.",
};

export async function fetchSimilar({ text, lat, lng, km, mode }, signal) {
  // By meaning, every case is ranked, so a short list keeps out weak matches.
  const limit = mode === "meaning" ? 30 : 100;
  const params = new URLSearchParams({ text, lat, lng, km, mode, limit });
  const response = await fetch(`/precedents?${params}`, { signal });
  if (response.status === 503) {
    // Our own API says what is missing and how to fix it.
    const body = await response.json().catch(() => null);
    if (body?.detail) throw new Error(body.detail);
  }
  if (!response.ok) {
    throw new Error(
      MESSAGES[response.status] ??
        "The search service isn't answering. Check that FastAPI is running, then search again.",
    );
  }
  return response.json();
}
