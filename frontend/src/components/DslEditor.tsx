import type { DslValidationResult } from "../api/types";
import { ErrorBox } from "./ErrorBox";
import { Loading } from "./Loading";

type DslEditorProps = {
  dslYaml: string;
  validation: DslValidationResult | null;
  draftWarnings: string[];
  missingFields: string[];
  loading: boolean;
  error?: string | null;
  disabled: boolean;
  onChange: (value: string) => void;
  onDraft: () => void;
  onValidate: () => void;
  onSave: () => void;
};

export function DslEditor({
  dslYaml,
  validation,
  draftWarnings,
  missingFields,
  loading,
  error,
  disabled,
  onChange,
  onDraft,
  onValidate,
  onSave,
}: DslEditorProps) {
  return (
    <section className="workspace-panel">
      <div className="section-header">
        <div>
          <h2>DSL Workspace</h2>
          <p>Generate, edit, validate, and save the strategy YAML.</p>
        </div>
        <div className="button-row">
          <button type="button" onClick={onDraft} disabled={disabled || loading}>
            {loading ? <Loading label="Working" /> : "Draft DSL"}
          </button>
          <button type="button" onClick={onValidate} disabled={!dslYaml.trim() || loading}>
            Validate DSL
          </button>
          <button type="button" onClick={onSave} disabled={disabled || !dslYaml.trim() || loading || validation?.valid === false}>
            Save DSL
          </button>
        </div>
      </div>
      <textarea className="dsl-editor" value={dslYaml} onChange={(event) => onChange(event.target.value)} />
      <ErrorBox message={error} />
      <div className="result-grid">
        <div>
          <h3>Validation</h3>
          {validation ? (
            <div>
              <div className={validation.valid ? "success-text" : "danger-text"}>
                {validation.valid ? "Valid DSL" : "Invalid DSL"}
              </div>
              <ListBlock title="Errors" items={validation.errors} />
              <ListBlock title="Warnings" items={validation.warnings} />
            </div>
          ) : (
            <p className="muted-text">No validation result yet.</p>
          )}
        </div>
        <div>
          <h3>Draft Notes</h3>
          <ListBlock title="Missing fields" items={missingFields} />
          <ListBlock title="Warnings" items={draftWarnings} />
        </div>
      </div>
    </section>
  );
}

function ListBlock({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="list-block">
      <strong>{title}</strong>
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

