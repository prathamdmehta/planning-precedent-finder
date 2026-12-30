export const day = new Intl.DateTimeFormat("en-IE", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

// Council text often starts mid-sentence and has spaces before commas.
export function tidy(text) {
  const clean = (text ?? "").replace(/\s+,/g, ",").trim();
  return clean.charAt(0).toUpperCase() + clean.slice(1);
}
