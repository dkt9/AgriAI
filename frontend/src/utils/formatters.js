export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** idx;
  return `${value.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

export function formatDate(isoString, lang = "en") {
  if (!isoString) return "";
  try {
    return new Intl.DateTimeFormat(lang === "ar" ? "ar-EG" : "en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(isoString));
  } catch {
    return isoString;
  }
}

export function splitMixedSegments(text) {
  if (!text) return [];
  // Isolate Latin technical terms, scientific binomials, units, and citation tags inside RTL paragraphs
  const regex = /(\[S\d+\]|[A-Za-z][A-Za-z0-9_.\-/]*(?:\s+[A-Za-z0-9_.\-/]+)*)/g;
  const segments = [];
  let lastIndex = 0;
  let match;
  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      segments.push({ text: text.slice(lastIndex, match.index), isLtr: false });
    }
    segments.push({ text: match[0], isLtr: true });
    lastIndex = regex.lastIndex;
  }
  if (lastIndex < text.length) {
    segments.push({ text: text.slice(lastIndex), isLtr: false });
  }
  return segments;
}
