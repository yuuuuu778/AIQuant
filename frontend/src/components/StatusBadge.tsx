const toneByStatus: Record<string, string> = {
  analyzed: "ok",
  backtested: "ok",
  running: "info",
  ready: "info",
  failed: "danger",
  draft: "muted",
};

export function StatusBadge({ status }: { status?: string | null }) {
  const value = status || "unknown";
  return <span className={`status-badge ${toneByStatus[value] || "muted"}`}>{value}</span>;
}

