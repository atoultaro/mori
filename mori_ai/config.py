"""
Config loader utilities.
"""
from __future__ import annotations

import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from pydantic import BaseModel, ValidationError


class AppConfig(BaseModel):
    """Lightweight wrapper to validate that YAML is a dict-like structure."""

    raw: Dict[str, Any]


def load_config(path: str = "configs/mori.yaml") -> Dict[str, Any]:
    """Load config YAML and return a dict. Raises ValidationError if structure is invalid."""
    cfg_path = Path(path)
    with cfg_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    try:
        validated = AppConfig(raw=data)
    except ValidationError as e:
        raise RuntimeError(f"Invalid config at {cfg_path}") from e
    return validated.raw


def maybe_load_config(path: Optional[str]) -> Dict[str, Any]:
    """Load from path if provided, else default."""
    if path:
        return load_config(path)
    return load_config()
