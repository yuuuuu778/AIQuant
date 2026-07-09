import type { StrategyScore } from "../api/types";

const scoreKeys = [
  ["return_score", "Return"],
  ["risk_score", "Risk"],
  ["stability_score", "Stability"],
  ["execution_score", "Execution"],
  ["complexity_score", "Complexity"],
  ["confidence_score", "Confidence"],
] as const;

export function ScorePanel({ score }: { score?: StrategyScore | null }) {
  const subScores = score?.sub_scores || score || {};
  const total = Number(score?.total_score ?? 0);
  return (
    <section className="result-panel">
      <div className="section-header compact">
        <h2>Strategy Score</h2>
        {score && Object.keys(score).length ? <strong className="score-total">{total.toFixed(2)}</strong> : null}
      </div>
      {score && Object.keys(score).length ? (
        <div className="score-bars">
          {scoreKeys.map(([key, label]) => {
            const value = Number(subScores[key] ?? 0);
            return (
              <div className="score-row" key={key}>
                <span>{label}</span>
                <div className="bar-track">
                  <div className="bar-fill" style={{ width: `${Math.max(0, Math.min(value, 100))}%` }} />
                </div>
                <strong>{value.toFixed(1)}</strong>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="muted-text">Run analysis through the pipeline to see score.</p>
      )}
    </section>
  );
}

