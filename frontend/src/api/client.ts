import type {
  DashboardSummary,
  DslDraftResult,
  DslValidationResult,
  Experiment,
  ExperimentKnowledge,
  PipelineRunResult,
  ResearchProject,
  StrategyVersion,
} from "./types";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:18080").replace(/\/$/, "");

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const error = data?.error || data?.detail || {};
    const message = error.message || error.code || response.statusText || "API request failed";
    const details = error.details ? `: ${JSON.stringify(error.details)}` : "";
    throw new Error(`${message}${details}`);
  }
  return data as T;
}

export function getHealth() {
  return request<{ status: string; service: string; version: string }>("/health");
}

export function getDashboardSummary() {
  return request<DashboardSummary>("/dashboard/summary");
}

export function createResearchProject(payload: { name: string; description?: string; domain?: string }) {
  return request<ResearchProject>("/research-projects", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listResearchProjects() {
  return request<ResearchProject[]>("/research-projects");
}

export function createExperiment(payload: {
  project_id: string;
  name: string;
  hypothesis?: string;
  source_type?: string;
  raw_prompt?: string;
  raw_response?: string;
}) {
  return request<Experiment>("/experiments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listExperiments() {
  return request<Experiment[]>("/experiments");
}

export function getExperiment(experimentId: string) {
  return request<Experiment>(`/experiments/${experimentId}`);
}

export function draftDslForExperiment(experimentId: string, naturalLanguageText?: string) {
  return request<DslDraftResult>(`/experiments/${experimentId}/draft-dsl`, {
    method: "POST",
    body: JSON.stringify({ natural_language_text: naturalLanguageText || null }),
  });
}

export function validateDsl(dslYaml: string) {
  return request<DslValidationResult>("/dsl/validate", {
    method: "POST",
    body: JSON.stringify({ dsl_yaml: dslYaml }),
  });
}

export function saveDslToExperiment(experimentId: string, dslYaml: string) {
  return request<StrategyVersion>(`/experiments/${experimentId}/dsl`, {
    method: "POST",
    body: JSON.stringify({ dsl_yaml: dslYaml }),
  });
}

export function runPipeline(
  experimentId: string,
  payload: {
    strategy_version_id?: string | null;
    symbols: string[];
    start_date: string;
    end_date: string;
    initial_cash: number;
    force_refresh: boolean;
  },
) {
  return request<PipelineRunResult>(`/experiments/${experimentId}/run-pipeline`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getPipelineSummary(experimentId: string) {
  return request<Record<string, unknown>>(`/experiments/${experimentId}/pipeline-summary`);
}

export function getExperimentKnowledge(experimentId: string) {
  return request<ExperimentKnowledge>(`/experiments/${experimentId}/knowledge`);
}

