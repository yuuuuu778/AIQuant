import { useState, type FormEvent } from "react";

import type { PipelineRunResult } from "../api/types";
import { ErrorBox } from "./ErrorBox";
import { Loading } from "./Loading";
import { StatusBadge } from "./StatusBadge";

type PipelineRunnerProps = {
  disabled: boolean;
  loading: boolean;
  error?: string | null;
  result: PipelineRunResult | null;
  onRun: (params: {
    symbols: string[];
    start_date: string;
    end_date: string;
    initial_cash: number;
    force_refresh: boolean;
  }) => void;
};

export function PipelineRunner({ disabled, loading, error, result, onRun }: PipelineRunnerProps) {
  const [symbols, setSymbols] = useState("000001");
  const [startDate, setStartDate] = useState("2023-01-02");
  const [endDate, setEndDate] = useState("2023-03-31");
  const [initialCash, setInitialCash] = useState(1000000);

  function submit(event: FormEvent) {
    event.preventDefault();
    onRun({
      symbols: symbols.split(",").map((item) => item.trim()).filter(Boolean),
      start_date: startDate,
      end_date: endDate,
      initial_cash: initialCash,
      force_refresh: false,
    });
  }

  return (
    <section className="tool-panel">
      <form onSubmit={submit}>
        <div className="section-header compact">
          <h2>Pipeline</h2>
          {result && <StatusBadge status={result.final_status} />}
        </div>
        <label>
          Symbols
          <input value={symbols} onChange={(event) => setSymbols(event.target.value)} />
        </label>
        <div className="two-column">
          <label>
            Start date
            <input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} />
          </label>
          <label>
            End date
            <input type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} />
          </label>
        </div>
        <label>
          Initial cash
          <input type="number" min={1} value={initialCash} onChange={(event) => setInitialCash(Number(event.target.value))} />
        </label>
        <button type="submit" disabled={disabled || loading}>
          {loading ? <Loading label="Running" /> : "Run Pipeline"}
        </button>
      </form>
      <ErrorBox message={error} />
      {result && (
        <div className="summary-list">
          <div>
            <span>Strategy version</span>
            <strong>{result.strategy_version_id || "n/a"}</strong>
          </div>
          <div>
            <span>Backtest result</span>
            <strong>{result.backtest_result_id || "n/a"}</strong>
          </div>
          <div>
            <span>Score</span>
            <strong>{result.score_id || "n/a"}</strong>
          </div>
          <div>
            <span>Analysis report</span>
            <strong>{result.analysis_report_id || "n/a"}</strong>
          </div>
          <div>
            <span>Knowledge</span>
            <strong>{result.knowledge_count} nodes / {result.dna_count} DNA</strong>
          </div>
        </div>
      )}
      {result?.warnings?.length ? <NoticeList title="Warnings" items={result.warnings} /> : null}
      {result?.errors?.length ? <NoticeList title="Errors" items={result.errors} danger /> : null}
      {result?.knowledge_warnings?.length ? <NoticeList title="Knowledge warnings" items={result.knowledge_warnings} /> : null}
    </section>
  );
}

function NoticeList({ title, items, danger = false }: { title: string; items: string[]; danger?: boolean }) {
  return (
    <div className={danger ? "notice-list danger" : "notice-list"}>
      <strong>{title}</strong>
      <ul>
        {items.map((item, index) => (
          <li key={`${title}-${index}`}>{item}</li>
        ))}
      </ul>
    </div>
  );
}
