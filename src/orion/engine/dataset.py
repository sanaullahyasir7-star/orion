"""Dataset loading with strict public/hidden separation.

The hidden split may only be loaded with allow_hidden=True, which the
Orchestrator will use exclusively for final validation (Phase 7).
"""
import json
from pathlib import Path
from typing import Literal

from orion.engine.schemas import EvalItem

REPO_ROOT = Path(__file__).resolve().parents[3]
EVAL_ROOT = REPO_ROOT / "evaluation"


def load_dataset(split: Literal["public", "hidden"], allow_hidden: bool = False) -> list[EvalItem]:
    """Load an evaluation split. Hidden data is protected by default."""
    if split == "hidden" and not allow_hidden:
        raise PermissionError(
            "Hidden dataset is reserved for final validation. Pass allow_hidden=True."
        )
    path = EVAL_ROOT / split / f"eval_{split}.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [EvalItem(**item) for item in raw]
