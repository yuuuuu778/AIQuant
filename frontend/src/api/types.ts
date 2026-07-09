export type ResearchProject = {
  id: string;
  name: string;
  description?: string | null;
  domain?: string | null;
  created_at: string;
  updated_at: string;
};

export type Experiment = {
  id: string;
  project_id: string;
  name: string;
  hypothesis?: string | null;
  source_type?: string | null;
  raw_prompt?: string | null;
  raw_response?: string | null;
  status: string;
  created_at: string;
  updated_at: string;
};

export type DslValidationResult = {
  valid: boolean;
  errors: string[];
  warnings: string[];
  normalized_dsl: Record<string, unknown>;
};

export type DslDraftResult = {
  strategy_version_id?: string;
  draft_dsl_yaml: string;
  validation_result?: DslValidationResult;
  missing_fields: string[];
  warnings: string[];
};

export type StrategyVersion = {
  id: string;
  experiment_id: string;
  version: number;
  dsl_yaml: string;
  dsl_hash: string;
  validation_status: string;
  created_at: string;
};

export type Metrics = {
  total_return?: number;
  annual_return?: number;
  max_drawdown?: number;
  win_rate?: number;
  trade_count?: number;
  final_equity?: number;
  benchmark_return?: number;
  profit_factor?: number | null;
  [key: string]: unknown;
};

export type StrategyScore = {
  total_score?: number;
  return_score?: number;
  risk_score?: number;
  stability_score?: number;
  execution_score?: number;
  complexity_score?: number;
  confidence_score?: number;
  sub_scores?: Record<string, number>;
  [key: string]: unknown;
};

export type AnalysisReport = {
  summary?: string;
  strengths?: string[];
  weaknesses?: string[];
  risk_analysis?: string;
  improvement_suggestions?: string[];
  conclusion?: string;
  recommendation?: string;
  [key: string]: unknown;
};

export type KnowledgeNode = {
  id: string;
  type: string;
  title: string;
  content: string;
  confidence: number;
  source_experiment_id: string;
  tags: string[];
  evidence: Record<string, unknown>;
  created_at: string;
};

export type StrategyDna = {
  id: string;
  experiment_id: string;
  factor: string;
  factor_type: string;
  weight: number;
  evidence: Record<string, unknown>;
  created_at: string;
};

export type PipelineRunResult = {
  pipeline_run_id?: string | null;
  experiment_id: string;
  strategy_version_id?: string | null;
  backtest_result_id?: string | null;
  score_id?: string | null;
  analysis_report_id?: string | null;
  final_status: string;
  dsl_validation: DslValidationResult | Record<string, unknown>;
  metrics: Metrics;
  score: StrategyScore;
  report: AnalysisReport;
  knowledge_count: number;
  dna_count: number;
  knowledge_warnings: string[];
  warnings: string[];
  errors: string[];
  logs: Array<Record<string, unknown>>;
};

export type ExperimentKnowledge = {
  experiment_id: string;
  knowledge_nodes: KnowledgeNode[];
  strategy_dna: StrategyDna[];
};

export type DashboardSummary = {
  project_count: number;
  experiment_count: number;
  status_counts: Record<string, number>;
  latest_experiments: Experiment[];
  latest_pipeline_runs: Array<Record<string, unknown>>;
  best_scores: Array<StrategyScore & { id: string; experiment_id: string; created_at: string }>;
  knowledge_count: number;
  dna_count: number;
};

