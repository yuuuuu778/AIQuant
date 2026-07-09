import { useEffect, useRef, useState } from "react";
import * as echarts from "echarts";

import { getDashboardSummary } from "../api/client";
import type { DashboardSummary } from "../api/types";
import { ErrorBox } from "../components/ErrorBox";
import { Loading } from "../components/Loading";
import { StatusBadge } from "../components/StatusBadge";

export function Dashboard() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const chartRef = useRef<HTMLDivElement | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setSummary(await getDashboardSummary());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (!summary || !chartRef.current) return;
    const chart = echarts.init(chartRef.current);
    const entries = Object.entries(summary.status_counts).filter(([, value]) => value > 0);
    chart.setOption({
      tooltip: { trigger: "item" },
      series: [
        {
          type: "pie",
          radius: ["50%", "78%"],
          label: { formatter: "{b}: {c}" },
          data: entries.length ? entries.map(([name, value]) => ({ name, value })) : [{ name: "empty", value: 1 }],
        },
      ],
    });
    const resize = () => chart.resize();
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      chart.dispose();
    };
  }, [summary]);

  return (
    <div className="page-stack">
      <div className="section-header">
        <div>
          <h2>Dashboard</h2>
          <p>Research progress, recent runs, best scores, and accumulated knowledge.</p>
        </div>
        <button onClick={load} disabled={loading}>
          {loading ? <Loading label="Refreshing" /> : "Refresh"}
        </button>
      </div>
      <ErrorBox message={error} />
      {summary ? (
        <>
          <section className="summary-grid">
            <SummaryTile label="Projects" value={summary.project_count} />
            <SummaryTile label="Experiments" value={summary.experiment_count} />
            <SummaryTile label="Knowledge nodes" value={summary.knowledge_count} />
            <SummaryTile label="Strategy DNA" value={summary.dna_count} />
          </section>
          <section className="dashboard-grid">
            <div className="result-panel">
              <h2>Experiment Status</h2>
              <div className="chart-box" ref={chartRef} />
            </div>
            <div className="result-panel">
              <h2>Latest Experiments</h2>
              {summary.latest_experiments.length ? (
                <div className="item-list">
                  {summary.latest_experiments.map((experiment) => (
                    <article className="list-item" key={experiment.id}>
                      <div className="item-heading">
                        <strong>{experiment.name}</strong>
                        <StatusBadge status={experiment.status} />
                      </div>
                      <small>{experiment.id}</small>
                    </article>
                  ))}
                </div>
              ) : (
                <p className="muted-text">No experiments yet.</p>
              )}
            </div>
            <div className="result-panel">
              <h2>Recent Pipeline Runs</h2>
              {summary.latest_pipeline_runs.length ? (
                <div className="item-list">
                  {summary.latest_pipeline_runs.map((run) => (
                    <article className="list-item" key={String(run.id)}>
                      <div className="item-heading">
                        <strong>{String(run.id)}</strong>
                        <StatusBadge status={String(run.status || "unknown")} />
                      </div>
                      <small>Experiment {String(run.experiment_id)}</small>
                    </article>
                  ))}
                </div>
              ) : (
                <p className="muted-text">No pipeline runs yet.</p>
              )}
            </div>
            <div className="result-panel">
              <h2>Best Scores</h2>
              {summary.best_scores.length ? (
                <div className="item-list">
                  {summary.best_scores.map((score) => (
                    <article className="list-item" key={score.id}>
                      <div className="item-heading">
                        <strong>{Number(score.total_score || 0).toFixed(2)}</strong>
                        <span>Experiment {score.experiment_id}</span>
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
                <p className="muted-text">No scores yet.</p>
              )}
            </div>
          </section>
        </>
      ) : loading ? (
        <Loading label="Loading dashboard" />
      ) : null}
    </div>
  );
}

function SummaryTile({ label, value }: { label: string; value: number }) {
  return (
    <div className="summary-tile">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

