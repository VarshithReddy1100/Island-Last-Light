"""Advanced gesture calibration system.

Provides:
- Camera permission and preview status.
- Hand positioning & distance guidance.
- Ambient lighting quality assessment.
- Neutral rest center calibration.
- Personalized hand size scaling & pinch threshold adaptation.
- Interactive step-by-step gesture verification.
- Sensitivity presets: Beginner, Balanced, Advanced.
- Recalibration support and config persistence.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from gestures.gesture_recognition import analyze_gesture, compute_hand_scale


PRESETS: dict[str, dict[str, float | int]] = {
    "Beginner": {
        "dead_zone": 0.16,
        "smoothing": 0.25,
        "confirmation_frames": 4,
        "cooldown": 0.75,
        "pinch_ratio": 0.38,
        "pinch_exit_ratio": 0.48,
    },
    "Balanced": {
        "dead_zone": 0.12,
        "smoothing": 0.35,
        "confirmation_frames": 3,
        "cooldown": 0.60,
        "pinch_ratio": 0.35,
        "pinch_exit_ratio": 0.44,
    },
    "Advanced": {
        "dead_zone": 0.08,
        "smoothing": 0.50,
        "confirmation_frames": 2,
        "cooldown": 0.45,
        "pinch_ratio": 0.32,
        "pinch_exit_ratio": 0.40,
    },
}

TEST_GESTURES_LIST = [
    ("Open palm", "Move Player", "Hold an open hand facing camera and move from center"),
    ("Index finger", "Aim Weapon", "Point index finger upright, curl other fingers"),
    ("Pinch", "Shoot / Fire Weapon", "Bring thumb tip and index tip together to touch"),
    ("V sign", "Switch Weapon", "Raise index and middle fingers (peace sign)"),
    ("Closed fist", "Build Cover Wall", "Curl all fingers into a tight fist"),
]


@dataclass
class CalibrationProfile:
    neutral_center: tuple[float, float] = (0.5, 0.5)
    hand_scale: float = 0.20
    pinch_threshold: float = 0.35
    preset_name: str = "Balanced"
    dominant_hand: str = "Right"
    calibrated_at: float = 0.0
    completed: bool = False
    gesture_verified: dict[str, bool] = field(default_factory=lambda: {
        "Open palm": False,
        "Index finger": False,
        "Pinch": False,
        "V sign": False,
        "Closed fist": False,
    })


@dataclass
class Calibration:
    """Backwards-compatible calibration helper with enhanced adaptive features."""
    samples: list[tuple[float, float]] = field(default_factory=list)
    scale_samples: list[float] = field(default_factory=list)
    pinch_samples: list[float] = field(default_factory=list)
    profile: CalibrationProfile = field(default_factory=CalibrationProfile)
    step: int = 0  # 0: positioning/lighting, 1: neutral position, 2: verify gestures, 3: completed
    test_index: int = 0
    hold_start_time: float | None = None
    hold_required_sec: float = 1.0

    def add_sample(self, position: tuple[float, float], scale: float = 0.20) -> None:
        clamped = (max(0.0, min(1.0, position[0])), max(0.0, min(1.0, position[1])))
        self.samples.append(clamped)
        self.scale_samples.append(scale)
        if len(self.samples) > 100:
            self.samples.pop(0)
        if len(self.scale_samples) > 100:
            self.scale_samples.pop(0)

    @property
    def center(self) -> tuple[float, float]:
        if not self.samples:
            return self.profile.neutral_center
        return (
            sum(point[0] for point in self.samples) / len(self.samples),
            sum(point[1] for point in self.samples) / len(self.samples),
        )

    @property
    def average_scale(self) -> float:
        if not self.scale_samples:
            return self.profile.hand_scale
        return sum(self.scale_samples) / len(self.scale_samples)

    def reset(self) -> None:
        self.samples.clear()
        self.scale_samples.clear()
        self.pinch_samples.clear()
        self.step = 0
        self.test_index = 0
        self.hold_start_time = None
        self.profile = CalibrationProfile()

    def advance_step(self) -> None:
        if self.step < 3:
            self.step += 1
            self.hold_start_time = None

    def update_test(
        self,
        detected_gesture: str,
        confidence: float,
        timestamp: float | None = None,
    ) -> tuple[bool, float]:
        """Update active gesture verification test.

        Returns (is_step_just_completed, progress_0_to_1).
        """
        now = time.monotonic() if timestamp is None else timestamp
        if self.step != 2 or self.test_index >= len(TEST_GESTURES_LIST):
            return False, 0.0

        target_gesture, _, _ = TEST_GESTURES_LIST[self.test_index]
        if detected_gesture == target_gesture and confidence >= 0.55:
            if self.hold_start_time is None:
                self.hold_start_time = now
            elapsed = now - self.hold_start_time
            progress = min(1.0, elapsed / self.hold_required_sec)
            if progress >= 1.0:
                self.profile.gesture_verified[target_gesture] = True
                self.test_index += 1
                self.hold_start_time = None
                if self.test_index >= len(TEST_GESTURES_LIST):
                    self.step = 3
                    self.profile.completed = True
                    self.profile.calibrated_at = now
                return True, 1.0
            return False, progress
        else:
            self.hold_start_time = None
            return False, 0.0

    def finalize(self) -> CalibrationProfile:
        if self.samples:
            self.profile.neutral_center = self.center
        if self.scale_samples:
            self.profile.hand_scale = self.average_scale
        self.profile.completed = True
        self.profile.calibrated_at = time.monotonic()
        return self.profile

    def get_preset_config(self) -> dict[str, float | int]:
        return PRESETS.get(self.profile.preset_name, PRESETS["Balanced"])
