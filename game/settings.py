"""Configuration and shared game constants."""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG: dict[str, Any] = {
    "width": 1280,
    "height": 720,
    "fps": 60,
    "camera_index": 0,
    "control_mode": "hybrid",
    "gesture_dead_zone": 0.12,
    "gesture_smoothing": 0.35,
    "hand_model_path": "assets/hand_landmarker.task",
    "bot_count": 12,
    "show_camera_preview": True,
    "music_volume": 0.0,
    "effects_volume": 0.5,
}

WORLD_SIZE = (2600, 2100)
PLAYER_RADIUS = 15
BOT_RADIUS = 14
STRUCTURE_COST = {"wood": 10, "stone": 0, "metal": 0}
RESOURCE_CAPACITY = 999
COLORS = {
    "ink": (15, 25, 34),
    "panel": (22, 38, 48),
    "mint": (75, 220, 166),
    "gold": (255, 197, 78),
    "red": (239, 84, 79),
    "white": (240, 246, 245),
    "muted": (160, 181, 184),
    "health": (78, 218, 132),
    "shield": (63, 168, 255),
    "storm": (159, 94, 238),
}


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load settings while retaining safe defaults for missing/invalid keys."""
    config = DEFAULT_CONFIG.copy()
    source = path or ROOT / "config.json"
    try:
        loaded = json.loads(source.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            config.update(loaded)
    except (OSError, json.JSONDecodeError) as exc:
        warnings.warn(f"Unable to load settings from {source}: {exc}; using defaults.", RuntimeWarning, stacklevel=2)
    config["width"] = max(800, int(config["width"]))
    config["height"] = max(600, int(config["height"]))
    config["fps"] = max(30, min(144, int(config["fps"])))
    if config["control_mode"] not in {"gesture", "keyboard", "hybrid"}:
        config["control_mode"] = "hybrid"
    return config


def save_config(config: dict[str, Any], path: Path | None = None) -> None:
    target = path or ROOT / "config.json"
    target.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
