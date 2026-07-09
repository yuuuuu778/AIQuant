import type { ExperimentKnowledge } from "../api/types";

export function KnowledgePanel({ knowledge }: { knowledge?: ExperimentKnowledge | null }) {
  return (
    <section className="result-panel">
      <h2>Knowledge And DNA</h2>
      {knowledge ? (
        <div className="knowledge-layout">
          <div>
            <h3>Knowledge Nodes</h3>
            {knowledge.knowledge_nodes.length ? (
              <div className="item-list">
                {knowledge.knowledge_nodes.slice(0, 12).map((node) => (
                  <article className="list-item" key={node.id}>
                    <div className="item-heading">
                      <strong>{node.title}</strong>
                      <span>{node.type}</span>
                    </div>
                    <p>{node.content}</p>
                    <small>Confidence {(node.confidence * 100).toFixed(0)}%</small>
                  </article>
                ))}
              </div>
            ) : (
              <p className="muted-text">No knowledge nodes yet.</p>
            )}
          </div>
          <div>
            <h3>Strategy DNA</h3>
            {knowledge.strategy_dna.length ? (
              <div className="dna-grid">
                {knowledge.strategy_dna.map((item) => (
                  <div className="dna-chip" key={item.id}>
                    <strong>{item.factor}</strong>
                    <span>{item.factor_type}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="muted-text">No DNA items yet.</p>
            )}
          </div>
        </div>
      ) : (
        <p className="muted-text">Run the pipeline or load experiment knowledge to see results.</p>
      )}
    </section>
  );
}

