"""Thread-safe, smoothed gesture input with edge-triggered cooldowns.

Features:
- Adaptive exponential smoothing for low jitter and fast response.
- Temporal hysteresis and consecutive-frame gesture confirmation.
- Ambient lighting and hand distance guidance.
- Adaptive calibration profile integration (dead zone, pinch ratio, center).
- Configurable gesture-action mappings.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Any

import pygame

from gestures.calibration import Calibration, PRESETS
from gestures.gesture_mapping import GestureInput, map_gesture
from gestures.gesture_recognition import analyze_gesture, GestureAnalysis
from gestures.hand_detector import HandDetector


class GestureController:
    def __init__(
        self,
        camera_index: int = 0,
        model_path: str = "assets/hand_landmarker.task",
        dead_zone: float | None = None,
        smoothing: float | None = None,
        preset: str = "Balanced",
        enable_gesture_pause: bool = False,
    ):
        self.detector = HandDetector(camera_index, model_path)
        self.calibration = Calibration()
        self.preset_name = preset
        self.enable_gesture_pause = enable_gesture_pause
        preset_cfg = PRESETS.get(preset, PRESETS["Balanced"])

        self.dead_zone = dead_zone if dead_zone is not None else float(preset_cfg["dead_zone"])
        raw_smoothing = smoothing if smoothing is not None else float(preset_cfg["smoothing"])
        self.smoothing = max(0.05, min(1.0, raw_smoothing))
        self.confirmation_frames = int(preset_cfg["confirmation_frames"])
        self.cooldown = float(preset_cfg["cooldown"])

        self.position = pygame.Vector2(0.5, 0.5)
        self.aim_position = pygame.Vector2(0.5, 0.5)
        self.center = (0.5, 0.5)
        self.last_actions = {
            "switch": float("-inf"),
            "build": float("-inf"),
            "reload": float("-inf"),
            "pause": float("-inf"),
        }
        self.open_since: float | None = None
        self.pause_sent = False
        self.last_gesture = "No hand"
        self.last_analysis: GestureAnalysis = GestureAnalysis()
        self.hand_detected = False
        self.preview = None
        self._last_frame_time = 0.0

        # Confirmation hysteresis buffer
        self._recent_gestures: deque[str] = deque(maxlen=5)
        self._confirmed_gesture = "No hand"
        self.custom_mapping: dict[str, str] | None = None

    @property
    def status(self) -> str:
        if self.detector.error:
            return f"{self.detector.status}: {self.detector.error}"
        return self.detector.status

    @property
    def error(self) -> str:
        return self.detector.error

    @property
    def confidence(self) -> float:
        return self.last_analysis.confidence

    @property
    def action(self) -> str:
        return self.last_analysis.action

    @property
    def lighting_quality(self) -> str:
        return self.detector.lighting_quality

    @property
    def distance_status(self) -> str:
        return self.last_analysis.distance_guidance

    def apply_preset(self, preset_name: str) -> None:
        if preset_name in PRESETS:
            self.preset_name = preset_name
            cfg = PRESETS[preset_name]
            self.dead_zone = float(cfg["dead_zone"])
            self.smoothing = float(cfg["smoothing"])
            self.confirmation_frames = int(cfg["confirmation_frames"])
            self.cooldown = float(cfg["cooldown"])

    def start(self) -> None:
        self.detector.start()

    def update(self, now: float | None = None) -> GestureInput:
        timestamp = time.monotonic() if now is None else now
        previous_gesture = self.last_gesture
        landmarks, self.preview = self.detector.read()
        self.hand_detected = bool(landmarks)

        if landmarks:
            # Palm center (landmark 9)
            raw_point = pygame.Vector2(landmarks[9])
            # Adaptive smoothing: scale alpha by distance for fast flick responsiveness
            dist = (raw_point - self.position).length()
            dynamic_alpha = min(1.0, self.smoothing * (1.0 + dist * 2.0))
            self.position += (raw_point - self.position) * dynamic_alpha

            # Aim position (landmark 8)
            raw_aim = pygame.Vector2(landmarks[8])
            aim_dist = (raw_aim - self.aim_position).length()
            dynamic_aim_alpha = min(1.0, self.smoothing * (1.0 + aim_dist * 2.0))
            self.aim_position += (raw_aim - self.aim_position) * dynamic_aim_alpha

            # Analyze gesture
            if timestamp - self._last_frame_time > 0.05:
                custom_thresh = {
                    "pinch_ratio": float(PRESETS.get(self.preset_name, PRESETS["Balanced"])["pinch_ratio"]),
                    "pinch_exit_ratio": float(PRESETS.get(self.preset_name, PRESETS["Balanced"])["pinch_exit_ratio"]),
                }
                analysis = analyze_gesture(landmarks, custom_thresh)
                analysis.lighting_quality = self.detector.lighting_quality
                self.last_analysis = analysis

                # Hysteresis confirmation: require consecutive agreement
                raw_gest = analysis.gesture
                self._recent_gestures.append(raw_gest)

                # For single-turn calls or fast switches (e.g. Pinch), immediate response
                if raw_gest == "Pinch" or len(self._recent_gestures) == 1:
                    self._confirmed_gesture = raw_gest
                else:
                    # Check if candidate has appeared in majority of recent frames
                    recent_list = list(self._recent_gestures)
                    if recent_list.count(raw_gest) >= min(len(recent_list), max(1, self.confirmation_frames)):
                        self._confirmed_gesture = raw_gest

                self.last_gesture = self._confirmed_gesture
                self._last_frame_time = timestamp
        else:
            self.last_gesture = "No hand"
            self.last_analysis = GestureAnalysis(gesture="No hand", confidence=0.0, action="NO HAND DETECTED")
            self._recent_gestures.clear()
            self._confirmed_gesture = "No hand"
            self.open_since = None
            self.pause_sent = False

        mapped = map_gesture(
            self.last_gesture,
            tuple(self.position),
            self.dead_zone,
            self.center,
            tuple(self.aim_position),
            analysis=self.last_analysis,
            custom_mapping=self.custom_mapping,
        )

        # Trigger edge-detected discrete actions with cooldown
        mapped.switch_weapon = self._cooldown_action(
            "switch", mapped.switch_weapon and previous_gesture != "V sign", timestamp
        )
        mapped.build = self._cooldown_action(
            "build", mapped.build and previous_gesture != "Closed fist", timestamp
        )
        mapped.reload = self._cooldown_action(
            "reload", mapped.reload and previous_gesture != "Thumbs up", timestamp
        )

        # Optional 2-second hold of Open Palm for Pause (disabled by default in favor of keys)
        if self.enable_gesture_pause and self.last_gesture == "Open palm":
            if self.open_since is None:
                self.open_since = timestamp
            elif timestamp - self.open_since >= 2.0 and not self.pause_sent:
                mapped.pause = self._cooldown_action("pause", True, timestamp)
                self.pause_sent = mapped.pause
        else:
            self.open_since = None
            self.pause_sent = False

        return mapped

    def _cooldown_action(self, name: str, active: bool, timestamp: float) -> bool:
        if not active or timestamp - self.last_actions[name] < self.cooldown:
            return False
        self.last_actions[name] = timestamp
        return True

    def calibrate(self) -> tuple[float, float] | None:
        if not self.hand_detected:
            return None
        self.center = tuple(self.position)
        self.calibration.add_sample(self.center, self.last_analysis.hand_scale)
        self.calibration.profile.neutral_center = self.center
        return self.center

    def stop(self) -> None:
        self.detector.stop()
