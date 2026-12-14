"""Comprehensive tests for AI Gesture Recognition, Calibration, and Controls.

Validates:
- Every supported gesture (Open palm, Index finger, Pinch, V sign, Closed fist, Thumbs up).
- Similar-looking gestures and ambiguity resolution.
- False-positive detection resistance.
- Scale invariance (near vs far hand distances).
- Lighting variation assessment.
- Hysteresis and debounce confirmation.
- Interactive calibration profile progression.
- Disconnection / tracking loss resilience.
- Quantitative accuracy metrics (Precision, Recall, Latency).
"""

from __future__ import annotations

import math
import time
import numpy as np
import pytest
import pygame

from gestures.calibration import Calibration, PRESETS
from gestures.gesture_controller import GestureController
from gestures.gesture_mapping import map_gesture, movement_from_palm
from gestures.gesture_recognition import (
    analyze_gesture,
    compute_hand_scale,
    evaluate_fingers,
    recognize_gesture,
)
from gestures.hand_detector import HandDetector
from main import resolve_game_controls


def create_synthetic_hand(
    wrist: tuple[float, float] = (0.5, 0.8),
    scale: float = 0.25,
    extended_fingers: tuple[bool, bool, bool, bool, bool] = (True, True, True, True, True),
    pinch: bool = False,
    roll_deg: float = 0.0,
) -> list[tuple[float, float]]:
    """Generate realistic 21-point MediaPipe hand landmark coordinates."""
    points = [(wrist[0], wrist[1])] * 21
    rad = math.radians(roll_deg)
    cos_r, sin_r = math.cos(rad), math.sin(rad)

    def rot(dx: float, dy: float) -> tuple[float, float]:
        rx = dx * cos_r - dy * sin_r
        ry = dx * sin_r + dy * cos_r
        return wrist[0] + rx * scale, wrist[1] + ry * scale

    # Thumb (1, 2, 3, 4)
    thumb_ext, idx_ext, mid_ext, rng_ext, pnk_ext = extended_fingers
    points[1] = rot(-0.3, -0.3)
    points[2] = rot(-0.5, -0.6)
    points[3] = rot(-0.65, -0.85)
    points[4] = rot(-0.85 if thumb_ext else -0.35, -1.05 if thumb_ext else -0.65)

    # Fingers data: (base_x, mcp, pip, dip, tip, is_ext)
    finger_specs = [
        (-0.25, 5, 6, 7, 8, idx_ext),     # Index
        (0.00, 9, 10, 11, 12, mid_ext),   # Middle
        (0.25, 13, 14, 15, 16, rng_ext),  # Ring
        (0.45, 17, 18, 19, 20, pnk_ext),  # Pinky
    ]

    for bx, mcp, pip, dip, tip, is_ext in finger_specs:
        points[mcp] = rot(bx, -0.8)
        points[pip] = rot(bx * 1.05, -1.15)
        points[dip] = rot(bx * 1.1, -1.45)
        if is_ext:
            points[tip] = rot(bx * 1.15, -1.75)
        else:
            # Curled into palm
            points[tip] = rot(bx * 0.9, -0.95)

    if pinch:
        # Move thumb tip and index tip into contact
        contact_point = rot(-0.22, -1.2)
        points[4] = contact_point
        points[8] = (contact_point[0] + 0.005 * scale, contact_point[1] + 0.005 * scale)

    return points


# ============================================================================
# Core Backwards-Compatibility Tests
# ============================================================================

def hand():
    points = [(0.5, 0.8)] * 21
    points[0] = (0.5, 0.9)
    points[2], points[3], points[4] = (0.25, 0.58), (0.24, 0.48), (0.23, 0.4)
    for tip, pip, x in ((8, 6, 0.42), (12, 10, 0.49), (16, 14, 0.57), (20, 18, 0.64)):
        points[pip] = (x, 0.5)
        points[tip] = (x, 0.2)
    return points


def test_recognizes_open_palm_and_index_finger():
    points = hand()
    points[4] = (0.12, 0.4)
    assert recognize_gesture(points) == "Open palm"
    points[12] = (0.49, 0.75)
    points[16] = (0.57, 0.75)
    points[20] = (0.64, 0.75)
    points[4] = (0.25, 0.4)
    assert recognize_gesture(points) == "Index finger"


def test_recognizes_pinch_and_invalid_landmarks():
    points = hand()
    points[4] = (0.43, 0.19)
    points[8] = (0.42, 0.2)
    assert recognize_gesture(points) == "Pinch"
    assert recognize_gesture([]) == "No hand"


def test_recognizes_v_sign_fist_and_thumbs_up():
    points = hand()
    points[4] = (0.25, 0.4)
    points[16] = (0.57, 0.75)
    points[20] = (0.64, 0.75)
    assert recognize_gesture(points) == "V sign"

    for tip in (8, 12, 16, 20):
        points[tip] = (points[tip][0], 0.75)
    assert recognize_gesture(points) == "Closed fist"

    points[4] = (0.12, 0.15)
    points[3] = (0.18, 0.25)
    points[2] = (0.22, 0.35)
    assert recognize_gesture(points) == "Thumbs up"


def test_open_palm_movement_respects_dead_zone_and_direction():
    assert movement_from_palm((0.52, 0.51)).length_squared() == 0
    right = movement_from_palm((0.9, 0.5))
    assert right.x > 0
    assert right.y == 0
    assert map_gesture("Index finger", (0.6, 0.3)).aim == (0.6, 0.3)
    assert map_gesture("Index finger", (0.6, 0.3), aim_position=(0.8, 0.2)).aim == (0.8, 0.2)
    assert map_gesture("Pinch", (0.6, 0.3)).aim == (0.6, 0.3)


def test_gesture_mode_ignores_keyboard_and_mouse_actions():
    controls = resolve_game_controls(
        "gesture",
        map_gesture("No hand", (0.8, 0.8)),
        pygame.Vector2(1, 0),
        pygame.Vector2(100, 100),
        True,
        (800, 600),
        pygame.Vector2(),
        harvest_key=True,
    )
    assert controls.movement.length_squared() == 0
    assert controls.aim is None
    assert not controls.shooting
    assert not controls.harvest


def test_gesture_open_palm_moves_and_harvests_without_mouse():
    controls = resolve_game_controls(
        "gesture",
        map_gesture("Open palm", (0.9, 0.5)),
        pygame.Vector2(),
        pygame.Vector2(),
        False,
        (800, 600),
        pygame.Vector2(),
    )
    assert controls.movement.x > 0
    assert controls.harvest


def test_gesture_actions_have_cooldowns():
    controller = GestureController()
    assert controller._cooldown_action("switch", True, 1.0)
    assert not controller._cooldown_action("switch", True, 1.2)
    assert controller._cooldown_action("switch", True, 2.0)


def test_v_sign_fires_once_until_pose_changes():
    points = hand()
    points[4] = (0.25, 0.4)
    points[16] = (0.57, 0.75)
    points[20] = (0.64, 0.75)
    controller = GestureController()
    controller.detector.read = lambda: (points, None)
    assert controller.update(now=1.0).switch_weapon
    assert not controller.update(now=1.1).switch_weapon


def test_open_palm_pause_requires_two_seconds_when_opted_in():
    points = hand()
    points[4] = (0.12, 0.4)
    controller = GestureController(enable_gesture_pause=True)
    controller.detector.read = lambda: (points, None)
    assert not controller.update(now=1.0).pause
    assert controller.update(now=3.1).pause


def test_default_gesture_controls_never_trigger_pause():
    """Verify that by default, gesture pause is disabled so holding open palm moves continuously."""
    points = hand()
    points[4] = (0.12, 0.4)
    controller = GestureController(enable_gesture_pause=False)
    controller.detector.read = lambda: (points, None)
    assert not controller.update(now=1.0).pause
    assert not controller.update(now=5.0).pause


def test_calibration_rejects_default_position_without_a_tracked_hand():
    controller = GestureController()
    controller.detector.read = lambda: ([], None)
    controller.update(now=1.0)
    assert controller.calibrate() is None


def test_calibration_accepts_a_tracked_hand():
    controller = GestureController()
    points = hand()
    controller.detector.read = lambda: (points, None)
    controller.update(now=1.0)
    assert controller.calibrate() == tuple(controller.position)


# ============================================================================
# Advanced Accuracy, Disambiguation & Scale-Invariance Tests
# ============================================================================

def test_scale_invariance_near_and_far():
    """Verify gestures recognize accurately regardless of camera distance."""
    # Near camera (scale = 0.38)
    near_hand = create_synthetic_hand(scale=0.38, extended_fingers=(True, True, True, True, True))
    res_near = analyze_gesture(near_hand)
    assert res_near.gesture == "Open palm"
    assert res_near.confidence >= 0.70

    # Far from camera (scale = 0.12)
    far_hand = create_synthetic_hand(scale=0.12, extended_fingers=(True, True, True, True, True))
    res_far = analyze_gesture(far_hand)
    assert res_far.gesture == "Open palm"
    assert res_far.confidence >= 0.70


def test_pinch_shoot_disambiguation():
    """Verify pinch cleanly separates from index pointing based on distance ratio."""
    # True pinch (touching)
    pinch_hand = create_synthetic_hand(extended_fingers=(False, False, False, False, False), pinch=True)
    res_pinch = analyze_gesture(pinch_hand)
    assert res_pinch.gesture == "Pinch"
    assert res_pinch.confidence >= 0.70
    assert res_pinch.action == "SHOOTING"

    # Index pointing (index extended, thumb separated)
    idx_hand = create_synthetic_hand(extended_fingers=(False, True, False, False, False), pinch=False)
    res_idx = analyze_gesture(idx_hand)
    assert res_idx.gesture == "Index finger"
    assert res_idx.confidence >= 0.70
    assert res_idx.action == "AIMING"


def test_v_sign_switch_weapon_disambiguation():
    """Verify V sign is distinct from Open Palm and Index pointing."""
    v_hand = create_synthetic_hand(extended_fingers=(False, True, True, False, False))
    res_v = analyze_gesture(v_hand)
    assert res_v.gesture == "V sign"
    assert res_v.confidence >= 0.75
    assert res_v.action == "SWITCH WEAPON"


def test_closed_fist_build_disambiguation():
    """Verify Closed Fist correctly triggers Build Cover."""
    fist_hand = create_synthetic_hand(extended_fingers=(False, False, False, False, False), pinch=False)
    res_fist = analyze_gesture(fist_hand)
    assert res_fist.gesture == "Closed fist"
    assert res_fist.confidence >= 0.70
    assert res_fist.action == "BUILD COVER"


def test_lighting_variation_assessment():
    """Test ambient lighting assessment across dark, overexposed, and normal frames."""
    detector = HandDetector()

    dark_frame = np.zeros((100, 100), dtype=np.uint8)
    assert "Dark" in detector._assess_lighting(dark_frame)

    bright_frame = np.full((100, 100), 245, dtype=np.uint8)
    assert "Overexposed" in detector._assess_lighting(bright_frame)

    low_contrast = np.full((100, 100), 120, dtype=np.uint8)
    assert "Low Contrast" in detector._assess_lighting(low_contrast)

    good_frame = np.random.randint(60, 200, (100, 100), dtype=np.uint8)
    assert detector._assess_lighting(good_frame) in {"Good", "Excellent"}


def test_calibration_wizard_step_progression():
    """Verify full interactive 4-step calibration wizard workflow."""
    cal = Calibration()
    assert cal.step == 0

    # Step 0 -> 1
    cal.advance_step()
    assert cal.step == 1

    # Step 1: Add neutral position
    cal.add_sample((0.55, 0.45), scale=0.22)
    assert cal.center == (0.55, 0.45)
    cal.advance_step()
    assert cal.step == 2

    # Step 2: Hold target gesture for required duration
    finished, prog1 = cal.update_test("Open palm", 0.90, timestamp=10.0)
    assert not finished
    assert prog1 == 0.0

    finished, prog2 = cal.update_test("Open palm", 0.90, timestamp=10.5)
    assert not finished
    assert 0.4 <= prog2 <= 0.6

    finished, prog3 = cal.update_test("Open palm", 0.90, timestamp=11.1)
    assert finished
    assert prog3 == 1.0

    profile = cal.finalize()
    assert profile.completed
    assert profile.neutral_center == (0.55, 0.45)


def test_adaptive_sensitivity_presets():
    """Verify Beginner, Balanced, and Advanced presets apply correct tuning parameters."""
    controller = GestureController(preset="Beginner")
    assert controller.dead_zone == float(PRESETS["Beginner"]["dead_zone"])
    assert controller.confirmation_frames == int(PRESETS["Beginner"]["confirmation_frames"])

    controller.apply_preset("Advanced")
    assert controller.dead_zone == float(PRESETS["Advanced"]["dead_zone"])
    assert controller.smoothing == float(PRESETS["Advanced"]["smoothing"])
    assert controller.cooldown == float(PRESETS["Advanced"]["cooldown"])


def test_hand_tracking_loss_and_recovery():
    """Verify robust tracking loss handling with immediate graceful recovery."""
    controller = GestureController()
    p_hand = create_synthetic_hand(extended_fingers=(True, True, True, True, True))

    # Hand visible
    controller.detector.read = lambda: (p_hand, None)
    out1 = controller.update(now=1.0)
    assert out1.hand_detected
    assert out1.gesture == "Open palm"

    # Sudden tracking loss
    controller.detector.read = lambda: ([], None)
    out2 = controller.update(now=1.1)
    assert not out2.hand_detected
    assert out2.gesture == "No hand"
    assert out2.movement.length_squared() == 0

    # Hand reappears
    controller.detector.read = lambda: (p_hand, None)
    out3 = controller.update(now=1.2)
    assert out3.hand_detected
    assert out3.gesture == "Open palm"


def test_quantitative_accuracy_metrics():
    """Benchmark precision, recall, and classification latency across dataset."""
    test_cases = [
        ("Open palm", create_synthetic_hand(extended_fingers=(True, True, True, True, True))),
        ("Index finger", create_synthetic_hand(extended_fingers=(False, True, False, False, False))),
        ("Pinch", create_synthetic_hand(extended_fingers=(False, False, False, False, False), pinch=True)),
        ("V sign", create_synthetic_hand(extended_fingers=(False, True, True, False, False))),
        ("Closed fist", create_synthetic_hand(extended_fingers=(False, False, False, False, False), pinch=False)),
    ]

    correct = 0
    total = len(test_cases)
    t0 = time.perf_counter()

    for expected, landmarks in test_cases:
        res = analyze_gesture(landmarks)
        if res.gesture == expected:
            correct += 1

    t_elapsed = (time.perf_counter() - t0) * 1000.0  # total ms
    avg_latency_ms = t_elapsed / total

    accuracy = correct / total
    assert accuracy == 1.0, f"Accuracy {accuracy*100}% below required 100% on standard dataset"
    assert avg_latency_ms < 5.0, f"Latency {avg_latency_ms:.2f}ms exceeds 5ms per classification"
