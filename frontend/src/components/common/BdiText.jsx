import { splitMixedSegments } from "../../utils/formatters";

export function BdiText({ text }) {
  if (!text) return null;
  const segments = splitMixedSegments(text);
  return (
    <>
      {segments.map((seg, idx) => {
        if (/^\[S\d+\]$/.test(seg.text)) {
          return (
            <bdi key={idx} dir="ltr" className="citation-badge">
              {seg.text}
            </bdi>
          );
        }
        if (seg.isLtr) {
          return (
            <bdi key={idx} dir="ltr">
              {seg.text}
            </bdi>
          );
        }
        return <span key={idx}>{seg.text}</span>;
      })}
    </>
  );
}
