export function Skeleton({ height = "16px", width = "100%", style = {} }) {
  return (
    <div
      className="skeleton"
      aria-hidden="true"
      style={{ height, width, ...style }}
    />
  );
}

export function SkeletonList({ rows = 4, height = "42px" }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
      {Array.from({ length: rows }).map((_, idx) => (
        <Skeleton key={idx} height={height} />
      ))}
    </div>
  );
}
