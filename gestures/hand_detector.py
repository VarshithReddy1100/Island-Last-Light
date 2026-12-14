"""Non-blocking webcam and MediaPipe Tasks hand-landmarker worker.

Includes lighting quality assessment, hand skeleton overlay visualization,
and robust error and disconnection handling.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

HAND_CONNECTIONS = (
    # Thumb
    (0, 1), (1, 2), (2, 3), (3, 4),
    # Index
    (0, 5), (5, 6), (6, 7), (7, 8),
    # Middle
    (5, 9), (9, 10), (10, 11), (11, 12),
    # Ring
    (9, 13), (13, 14), (14, 15), (15, 16),
    # Pinky
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
)


class HandDetector:
    def __init__(self, camera_index: int = 0, model_path: str = "assets/hand_landmarker.task"):
        self.camera_index = camera_index
        self.model_path = Path(model_path)
        self.status = "Not started"
        self.error = ""
        self.camera_available: bool | None = None
        self.lighting_quality: str = "Good"
        self.brightness: float = 120.0
        self.contrast: float = 50.0
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._latest: tuple[list[tuple[float, float]], Any] | None = None
        self._landmarker: Any = None
        self._capture: Any = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="hand-detector", daemon=True)
        self._thread.start()

    def _assess_lighting(self, gray: Any) -> str:
        import numpy as np
        self.brightness = float(np.mean(gray))
        self.contrast = float(np.std(gray))
        if self.brightness < 40:
            return "Poor (Too Dark)"
        if self.brightness > 225:
            return "Poor (Overexposed)"
        if self.contrast < 20:
            return "Poor (Low Contrast)"
        if 75 <= self.brightness <= 180 and self.contrast >= 38:
            return "Excellent"
        return "Good"

    def _draw_hand_overlay(self, frame: Any, points: list[tuple[float, float]]) -> Any:
        import cv2
        h, w = frame.shape[:2]
        pixel_points = [(int(p[0] * w), int(p[1] * h)) for p in points]

        # Draw bones / connections
        for idx1, idx2 in HAND_CONNECTIONS:
            if idx1 < len(pixel_points) and idx2 < len(pixel_points):
                cv2.line(frame, pixel_points[idx1], pixel_points[idx2], (92, 232, 174), 2, cv2.LINE_AA)

        # Draw joints
        for idx, (px, py) in enumerate(pixel_points):
            if idx == 8:
                # Index fingertip - bright gold (aim cursor)
                cv2.circle(frame, (px, py), 7, (0, 215, 255), -1, cv2.LINE_AA)
                cv2.circle(frame, (px, py), 9, (255, 255, 255), 1, cv2.LINE_AA)
            elif idx == 4:
                # Thumb tip - orange
                cv2.circle(frame, (px, py), 6, (0, 140, 255), -1, cv2.LINE_AA)
            elif idx in {12, 16, 20}:
                # Other fingertips - cyan
                cv2.circle(frame, (px, py), 5, (255, 200, 0), -1, cv2.LINE_AA)
            else:
                # Inner joints - mint
                cv2.circle(frame, (px, py), 3, (180, 255, 220), -1, cv2.LINE_AA)
        return frame

    def _run(self) -> None:
        try:
            import cv2
            import numpy as np

            self._capture = cv2.VideoCapture(self.camera_index)
            self.camera_available = bool(self._capture.isOpened())
            if not self.camera_available:
                self.status = f"Camera {self.camera_index} unavailable"
                return
            self.status = "Camera connected"
            mp: Any = None
            if self.model_path.is_file():
                try:
                    import mediapipe as mp_module
                    from mediapipe.tasks import python
                    from mediapipe.tasks.python import vision

                    options = vision.HandLandmarkerOptions(
                        base_options=python.BaseOptions(model_asset_path=str(self.model_path.resolve())),
                        running_mode=vision.RunningMode.VIDEO,
                        num_hands=1,
                        min_hand_detection_confidence=0.50,
                        min_hand_presence_confidence=0.50,
                        min_tracking_confidence=0.50,
                    )
                    self._landmarker = vision.HandLandmarker.create_from_options(options)
                    mp = mp_module
                except Exception as exc:
                    self.error = f"{type(exc).__name__}: {exc}"
                    self.status = "Camera connected; hand tracking unavailable"
            else:
                self.status = "Camera connected; model missing"

            timestamp = 0
            while not self._stop.is_set():
                ok, frame = self._capture.read()
                if not ok:
                    self.status = "Camera disconnected"
                    self.camera_available = False
                    with self._lock:
                        self._latest = None
                    time.sleep(0.1)
                    continue
                self.camera_available = True
                frame = cv2.flip(frame, 1)

                # Assess lighting
                try:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    self.lighting_quality = self._assess_lighting(gray)
                except Exception:
                    self.lighting_quality = "Good"

                points: list[tuple[float, float]] = []
                if self._landmarker is not None and mp is not None:
                    try:
                        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        timestamp = max(timestamp + 1, int(time.monotonic() * 1000))
                        result = self._landmarker.detect_for_video(
                            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp
                        )
                        if result.hand_landmarks:
                            points = [(point.x, point.y) for point in result.hand_landmarks[0]]
                            frame = self._draw_hand_overlay(frame, points)
                    except Exception as exc:
                        self.error = f"{type(exc).__name__}: {exc}"
                        self.status = "Camera connected; hand tracking unavailable"
                        if self._landmarker is not None:
                            try:
                                self._landmarker.close()
                            except Exception:
                                pass
                            self._landmarker = None

                with self._lock:
                    self._latest = (points, frame.copy())
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.status = (
                "Camera connected; hand tracking unavailable"
                if self.camera_available
                else "Hand tracking unavailable"
            )
        finally:
            if self._capture is not None:
                self._capture.release()
            if self._landmarker is not None:
                try:
                    self._landmarker.close()
                except Exception:
                    pass
            if self.status == "Camera connected":
                self.status = "Stopped"

    def read(self) -> tuple[list[tuple[float, float]], Any]:
        with self._lock:
            if self._latest is None:
                return [], None
            points, frame = self._latest
            return list(points), frame.copy()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
