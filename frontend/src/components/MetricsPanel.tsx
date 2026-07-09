import type { Metrics } from "../api/types";

const metricKeys: Array<[keyof Metrics, string, "percent" | "number" | "integer"]> = [
  ["total_return", "Total return", "percent"],
  ["annual_return", "Annual return", "percent"],
  ["max_drawdown", "Max drawdown", "percent"],
  ["win_rate", "Win rate", "percent"],
  ["trade_count", "Trades", "integer"],
  ["final_equity", "Final equity", "number"],
  ["benchmark_return", "Benchmark", "percent"],
  ["profit_factor", "Profit factor", "number"],
];

export function MetricsPanel({ metrics }: { metrics?: Metrics | null }) {
  return (
    <section className="result-panel">
      <h2>Backtest Metrics</h2>
      {metrics && Object.keys(metrics).length ? (
        <div className="metric-grid">
          {metricKeys.map(([key, label, format]) => (
            <div className="metric-tile" key={String(key)}>
              <span>{label}</span>
              <strong>{formatValue(metrics[key], format)}</strong>
            </div>
          ))}
        </div>
      ) : (
        <p className="muted-text">Run the pipeline to see metrics.</p>
      )}
    </section>
  );
}

function formatValue(value: unknown, format: "percent" | "number" | "integer") {
  if (value === null || value === undefined || value === "") return "n/a";
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return "n/a";
  if (format === "percent") return `${(numeric * 100).toFixed(2)}%`;
  if (format === "integer") return String(Math.round(numeric));
  return numeric.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

