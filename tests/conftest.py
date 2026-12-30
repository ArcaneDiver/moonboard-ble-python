from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VECTORS = Path(__file__).parent.parent / "spec" / "vectors"

if not VECTORS.is_dir():
    raise RuntimeError("spec/ is empty: run `git submodule update --init`")


def load_vectors(name: str) -> dict[str, Any]:
    """Read a file of test vectors from the protocol specification."""
    data: dict[str, Any] = json.loads((VECTORS / f"{name}.json").read_text("utf-8"))
    return data


def case_id(case: dict[str, Any]) -> str:
    return str(case.get("id", case))
