import { useState, type FormEvent } from "react";

import { createExperiment } from "../api/client";
import type { Experiment, ResearchProject } from "../api/types";
import { ErrorBox } from "./ErrorBox";
import { Loading } from "./Loading";

type ExperimentFormProps = {
  projects: ResearchProject[];
  onCreated: (experiment: Experiment) => void;
};

const DEFAULT_PROMPT =
  "5 day moving average crosses above 20 day moving average, volume is greater than 1.5 times 20 day average volume, stop loss 5%, take profit 15%, max 5 positions.";

export function ExperimentForm({ projects, onCreated }: ExperimentFormProps) {
  const [projectId, setProjectId] = useState("");
  const [name, setName] = useState("MA Volume Breakout Experiment");
  const [hypothesis, setHypothesis] = useState("Volume-confirmed MA cross may capture short trend moves.");
  const [rawPrompt, setRawPrompt] = useState(DEFAULT_PROMPT);
  const [rawResponse, setRawResponse] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const selectedProjectId = projectId || projects[0]?.id || "";

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    setLoading(true);
    setError(null);
    setMessage(null);
    try {
      const experiment = await createExperiment({
        project_id: selectedProjectId,
        name,
        hypothesis,
        source_type: "manual",
        raw_prompt: rawPrompt,
        raw_response: rawResponse,
      });
      onCreated(experiment);
      setMessage("Experiment created.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Experiment creation failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form className="tool-panel" onSubmit={submit}>
      <h2>Create Experiment</h2>
      <label>
        Project
        <select value={selectedProjectId} onChange={(event) => setProjectId(event.target.value)} disabled={!projects.length}>
          {projects.map((project) => (
            <option key={project.id} value={project.id}>
              {project.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Name
        <input value={name} onChange={(event) => setName(event.target.value)} required />
      </label>
      <label>
        Hypothesis
        <textarea rows={2} value={hypothesis} onChange={(event) => setHypothesis(event.target.value)} />
      </label>
      <label>
        Raw Strategy Prompt
        <textarea rows={6} value={rawPrompt} onChange={(event) => setRawPrompt(event.target.value)} />
      </label>
      <label>
        External AI Response
        <textarea rows={3} value={rawResponse} onChange={(event) => setRawResponse(event.target.value)} />
      </label>
      <button type="submit" disabled={loading || !selectedProjectId || !name.trim()}>
        {loading ? <Loading label="Creating" /> : "Create Experiment"}
      </button>
      {message && <div className="success-text">{message}</div>}
      <ErrorBox message={error} />
    </form>
  );
}
