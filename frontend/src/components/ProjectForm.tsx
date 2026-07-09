import { useState, type FormEvent } from "react";

import { createResearchProject } from "../api/client";
import type { ResearchProject } from "../api/types";
import { ErrorBox } from "./ErrorBox";
import { Loading } from "./Loading";

type ProjectFormProps = {
  onCreated: (project: ResearchProject) => void;
};

export function ProjectForm({ onCreated }: ProjectFormProps) {
  const [name, setName] = useState("A-share Strategy Research");
  const [description, setDescription] = useState("Local AI quant experiments");
  const [domain, setDomain] = useState("A_SHARE_DAILY");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setMessage(null);
    try {
      const project = await createResearchProject({ name, description, domain });
      onCreated(project);
      setMessage("Project created.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Project creation failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form className="tool-panel" onSubmit={submit}>
      <h2>Create Project</h2>
      <label>
        Name
        <input value={name} onChange={(event) => setName(event.target.value)} required />
      </label>
      <label>
        Description
        <textarea rows={2} value={description} onChange={(event) => setDescription(event.target.value)} />
      </label>
      <label>
        Domain
        <input value={domain} onChange={(event) => setDomain(event.target.value)} />
      </label>
      <button type="submit" disabled={loading || !name.trim()}>
        {loading ? <Loading label="Creating" /> : "Create Project"}
      </button>
      {message && <div className="success-text">{message}</div>}
      <ErrorBox message={error} />
    </form>
  );
}
