import hashlib
import json
from typing import Any

import yaml

from core.dsl.dsl_schema import StrategyDSL


def compute_dsl_hash(dsl_yaml: str) -> str:
    canonical = canonicalize_dsl(dsl_yaml)
    payload = json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def canonicalize_dsl(dsl_yaml: str) -> dict[str, Any]:
    data = yaml.safe_load(dsl_yaml)
    if not isinstance(data, dict):
        raise ValueError("DSL root must be a mapping/object")
    dsl = StrategyDSL.model_validate(data)
    return dsl.model_dump(mode="json", exclude_none=True)

