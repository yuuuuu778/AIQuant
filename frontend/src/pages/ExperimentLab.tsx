import { useEffect, useMemo, useState } from "react";

import {
  draftDslForExperiment,
  getExperimentKnowledge,
  listExperiments,
  listResearchProjects,
  runPipeline,
  saveDslToExperiment,
  validateDsl,
} from "../api/client";
import type {
  DslValidationResult,
  Experiment,
  ExperimentKnowledge,
  PipelineRunResult,
  ResearchProject,
} from "../api/types";
import { AnalysisReport } from "../components/AnalysisReport";
import { DslEditor } from "../components/DslEditor";
import { ErrorBox } from "../components/ErrorBox";
import { ExperimentForm } from "../components/ExperimentForm";
import { KnowledgePanel } from "../components/KnowledgePanel";
import { MetricsPanel } from "../components/MetricsPanel";
import { PipelineRunner } from "../components/PipelineRunner";
import { ProjectForm } from "../components/ProjectForm";
import { ScorePanel } from "../components/ScorePanel";
import { StatusBadge } from "../components/StatusBadge";

export function ExperimentLab() {
  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [selectedExperimentId, setSelectedExperimentId] = useState("");
  const [dslYaml, setDslYaml] = useState("");
  const [validation, setValidation] = useState<DslValidationResult | null>(null);
  const [draftWarnings, setDraftWarnings] = useState<string[]>([]);
  const [missingFields, setMissingFields] = useState<string[]>([]);
  const [pipelineResult, setPipelineResult] = useState<PipelineRunResult | null>(null);
  const [knowledge, setKnowledge] = useState<ExperimentKnowledge | null>(null);
  const [loadingKey, setLoadingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const selectedExperiment = useMemo(
    () => experiments.find((experiment) => experiment.id === selectedExperimentId) || null,
    [experiments, selectedExperimentId],
  );

  async function refreshLists(nextExperimentId?: string) {
    const [projectRows, experimentRows] = await Promise.all([listResearchProjects(), listExperiments()]);
    setProjects(projectRows);
    setExperiments(experimentRows);
    if (nextExperimentId) {
      setSelectedExperimentId(nextExperimentId);
    } else if (!selectedExperimentId && experimentRows.length) {
      setSelectedExperimentId(experimentRows[0].id);
    }
  }

  useEffect(() => {
    refreshLists().catch((err) => setError(err instanceof Error ? err.message : "Failed to load lab data"));
  }, []);

  async function runAction<T>(key: string, action: () => Promise<T>, success?: string): Promise<T | null> {
    setLoadingKey(key);
    setError(null);
    setMessage(null);
    try {
      const result = await action();
      if (success) setMessage(success);
      return result;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed");
      return null;
    } finally {
      setLoadingKey(null);
    }
  }

  async function handleDraftDsl() {
    if (!selectedExperimentId) return;
    const result = await runAction("dsl", () => draftDslForExperiment(selectedExperimentId), "DSL draft generated.");
    if (!result) return;
    setDslYaml(result.draft_dsl_yaml);
    setDraftWarnings(result.warnings || []);
    setMissingFields(result.missing_fields || []);
    setValidation(result.validation_result || null);
  }

  async function handleValidateDsl() {
    const result = await runAction("dsl", () => validateDsl(dslYaml), "DSL validated.");
    if (result) setValidation(result);
  }

  async function handleSaveDsl() {
    if (!selectedExperimentId) return;
    const result = await runAction("dsl", () => saveDslToExperiment(selectedExperimentId, dslYaml), "DSL saved to experiment.");
    if (result) await refreshLists(selectedExperimentId);
  }

  async function handleRunPipeline(params: {
    symbols: string[];
    start_date: string;
    end_date: string;
    initial_cash: number;
    force_refresh: boolean;
  }) {
    if (!selectedExperimentId) return;
    const result = await runAction(
      "pipeline",
      () =>
        runPipeline(selectedExperimentId, {
          strategy_version_id: null,
          ...params,
        }),
      "Pipeline completed.",
    );
    if (!result) return;
    setPipelineResult(result);
    await refreshLists(selectedExperimentId);
    const knowledgeResult = await runAction("knowledge", () => getExperimentKnowledge(selectedExperimentId));
    if (knowledgeResult) setKnowledge(knowledgeResult);
  }

  async function loadKnowledge() {
    if (!selectedExperimentId) return;
    const result = await runAction("knowledge", () => getExperimentKnowledge(selectedExperimentId));
    if (result) setKnowledge(result);
  }

  return (
    <div className="lab-grid">
      <aside className="left-rail">
        <ProjectForm
          onCreated={(project) => {
            setProjects((rows) => [project, ...rows]);
            setMessage("Project ready.");
          }}
        />
        <ExperimentForm
          projects={projects}
          onCreated={(experiment) => {
            setExperiments((rows) => [experiment, ...rows]);
            setSelectedExperimentId(experiment.id);
            setDslYaml("");
            setValidation(null);
            setPipelineResult(null);
            setKnowledge(null);
          }}
        />
        <section className="tool-panel">
          <h2>Current Experiment</h2>
          <select
            value={selectedExperimentId}
            onChange={(event) => {
              setSelectedExperimentId(event.target.value);
              setPipelineResult(null);
              setKnowledge(null);
            }}
          >
            <option value="">Select experiment</option>
            {experiments.map((experiment) => (
              <option key={experiment.id} value={experiment.id}>
                {experiment.name}
              </option>
            ))}
          </select>
          {selectedExperiment ? (
            <div className="selected-experiment">
              <div className="item-heading">
                <strong>{selectedExperiment.name}</strong>
                <StatusBadge status={selectedExperiment.status} />
              </div>
              <p>{selectedExperiment.hypothesis}</p>
              <small>{selectedExperiment.id}</small>
            </div>
          ) : (
            <p className="muted-text">Create or select an experiment.</p>
          )}
        </section>
      </aside>

      <section className="center-stage">
        <div className="section-header">
          <div>
            <h2>Experiment Lab</h2>
            <p>Create an experiment, draft/edit DSL, run the pipeline, and inspect results.</p>
          </div>
          <button type="button" onClick={() => refreshLists(selectedExperimentId)}>
            Refresh
          </button>
        </div>
        {message && <div className="success-box">{message}</div>}
        <ErrorBox message={error} />
        <DslEditor
          dslYaml={dslYaml}
          validation={validation}
          draftWarnings={draftWarnings}
          missingFields={missingFields}
          loading={loadingKey === "dsl"}
          disabled={!selectedExperimentId}
          error={loadingKey === "dsl" ? null : null}
          onChange={setDslYaml}
          onDraft={handleDraftDsl}
          onValidate={handleValidateDsl}
          onSave={handleSaveDsl}
        />
      </section>

      <aside className="right-rail">
        <PipelineRunner
          disabled={!selectedExperimentId}
          loading={loadingKey === "pipeline"}
          error={loadingKey === "pipeline" ? null : null}
          result={pipelineResult}
          onRun={handleRunPipeline}
        />
        <MetricsPanel metrics={pipelineResult?.metrics || null} />
        <ScorePanel score={pipelineResult?.score || null} />
        <AnalysisReport report={pipelineResult?.report || null} />
        <section className="tool-panel">
          <div className="section-header compact">
            <h2>Knowledge</h2>
            <button type="button" onClick={loadKnowledge} disabled={!selectedExperimentId || loadingKey === "knowledge"}>
              Load
            </button>
          </div>
        </section>
        <KnowledgePanel knowledge={knowledge} />
      </aside>
    </div>
  );
}

