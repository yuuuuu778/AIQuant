import type { AnalysisReport as AnalysisReportType } from "../api/types";

export function AnalysisReport({ report }: { report?: AnalysisReportType | null }) {
  return (
    <section className="result-panel">
      <h2>Analysis Report</h2>
      <div className="disclaimer">本报告仅为研究辅助，不构成投资建议。</div>
      {report && Object.keys(report).length ? (
        <div className="report-body">
          <p>{report.summary || "No summary."}</p>
          <ReportList title="Strengths" items={report.strengths || []} />
          <ReportList title="Weaknesses" items={report.weaknesses || []} />
          <div>
            <h3>Risk analysis</h3>
            <p>{report.risk_analysis || "No risk analysis."}</p>
          </div>
          <ReportList title="Improvement suggestions" items={report.improvement_suggestions || []} />
          <div>
            <h3>Conclusion</h3>
            <p>{report.conclusion || "No conclusion."}</p>
          </div>
          <div className="recommendation">Recommendation: {report.recommendation || "n/a"}</div>
        </div>
      ) : (
        <p className="muted-text">Run the pipeline to see an analysis report.</p>
      )}
    </section>
  );
}

function ReportList({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h3>{title}</h3>
      {items.length ? (
        <ul>
          {items.map((item, index) => (
            <li key={`${title}-${index}`}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="muted-text">None</p>
      )}
    </div>
  );
}

