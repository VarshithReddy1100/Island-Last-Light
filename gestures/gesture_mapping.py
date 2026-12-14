"""Translate recognized poses and hand position to game input.

Includes configurable gesture-to-action mapping and confidence tracking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pygame

from gestures.gesture_recognition import GestureAnalysis


DEFAULT_ACTION_MAPPING: dict[str, str] = {
    "Open palm": "movement",
    "Index finger": "aim",
    "Pinch": "shoot",
    "V sign": "switch_weapon",
    "Closed fist": "build",
    "Thumbs up": "reload",
}


@dataclass
class GestureInput:
    gesture: str = "No hand"
    movement: pygame.Vector2 | None = None
    aim: tuple[float, float] | None = None
    shoot: bool = False
    switch_weapon: bool = False
    build: bool = False
    reload: bool = False
    pause: bool = False
    confidence: float = 0.0
    action: str = "IDLE"
    hand_detected: bool = False
    lighting_quality: str = "Good"
    distance_status: str = "Good"
    analysis: GestureAnalysis | None = None


def movement_from_palm(
    position: tuple[float, float],
    dead_zone: float = 0.12,
    center: tuple[float, float] = (0.5, 0.5),
) -> pygame.Vector2:
    """Calculate normalized direction vector from center offset."""
    dx, dy = position[0] - center[0], position[1] - center[1]
    movement = pygame.Vector2(dx, dy)
    if movement.length() <= dead_zone:
        return pygame.Vector2()
    return movement.normalize()


def map_gesture(
    gesture: str,
    position: tuple[float, float],
    dead_zone: float = 0.12,
    center: tuple[float, float] = (0.5, 0.5),
    aim_position: tuple[float, float] | None = None,
    analysis: GestureAnalysis | None = None,
    custom_mapping: dict[str, str] | None = None,
) -> GestureInput:
    """Map detected hand gesture and coordinates to game controls."""
    mapping = dict(DEFAULT_ACTION_MAPPING)
    if custom_mapping:
        mapping.update(custom_mapping)

    is_moving = (mapping.get(gesture) == "movement") or (gesture == "Open palm")
    movement = movement_from_palm(position, dead_zone, center) if is_moving else pygame.Vector2()

    # Aiming position: index finger tip, or fallback to palm position
    can_aim = (mapping.get(gesture) in {"aim", "shoot"}) or (gesture in {"Index finger", "Pinch"})
    aim = (aim_position or position) if can_aim else None

    shoot = (mapping.get(gesture) == "shoot") or (gesture == "Pinch")
    switch_weapon = (mapping.get(gesture) == "switch_weapon") or (gesture == "V sign")
    build = (mapping.get(gesture) == "build") or (gesture == "Closed fist")
    reload = (mapping.get(gesture) == "reload") or (gesture == "Thumbs up")

    confidence = analysis.confidence if analysis else (0.85 if gesture not in {"No hand", "Unknown"} else 0.0)
    action = analysis.action if analysis else ("MOVING" if is_moving and movement.length_squared() > 0 else gesture)
    lighting = analysis.lighting_quality if analysis else "Good"
    distance = analysis.distance_guidance if analysis else "Good"

    return GestureInput(
        gesture=gesture,
        movement=movement,
        aim=aim,
        shoot=shoot,
        switch_weapon=switch_weapon,
        build=build,
        reload=reload,
        pause=False,
        confidence=confidence,
        action=action,
        hand_detected=gesture != "No hand",
        lighting_quality=lighting,
        distance_status=distance,
        analysis=analysis,
    )
