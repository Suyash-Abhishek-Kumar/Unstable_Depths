"""Run metrics logging to JSONL format."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def log_run(metrics: Dict[str, Any], filepath: str = "runs.jsonl") -> None:
    """Append a standardized run record to the runs.jsonl file."""
    path = Path(filepath)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(metrics) + "\n")
