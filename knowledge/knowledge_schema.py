from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class DNAItem:
    factor: str
    factor_type: str
    weight: float
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "factor": self.factor,
            "factor_type": self.factor_type,
            "weight": self.weight,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class DNAExtractionResult:
    dna_items: list[DNAItem]

    def to_dict(self) -> dict[str, Any]:
        return {"dna_items": [item.to_dict() for item in self.dna_items]}


@dataclass(frozen=True)
class KnowledgeNodeDraft:
    type: str
    title: str
    content: str
    confidence: float
    tags: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "title": self.title,
            "content": self.content,
            "confidence": self.confidence,
            "tags": self.tags,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class KnowledgeExtractionResult:
    experiment_id: str
    dna_items: list[dict[str, Any]]
    knowledge_nodes: list[dict[str, Any]]
    dna_count: int
    knowledge_count: int
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "dna_count": self.dna_count,
            "knowledge_count": self.knowledge_count,
            "knowledge_nodes": self.knowledge_nodes,
            "dna_items": self.dna_items,
            "warnings": self.warnings,
        }

