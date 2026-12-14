"""Advanced rule-based and geometric hand gesture recognition.

Uses landmark geometry, joint vectors, finger extension angles,
hand scale normalization, palm orientation, and hysteresis to provide
highly accurate, flexible, and adaptive gesture classification.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any


@dataclass
class FingerState:
    extended: bool
    curled: bool
    joint_angle_deg: float
    tip_to_wrist_ratio: float
    tip_to_mcp_ratio: float


@dataclass
class GestureAnalysis:
    gesture: str = "No hand"
    confidence: float = 0.0
    action: str = "IDLE"
    hand_scale: float = 0.0
    palm_facing: str = "forward"  # "forward", "backward", "side"
    hand_roll_deg: float = 0.0
    finger_states: dict[str, FingerState] = field(default_factory=dict)
    pinch_distance_ratio: float = 1.0
    lighting_quality: str = "Good"
    distance_guidance: str = "Good"
    raw_scores: dict[str, float] = field(default_factory=dict)


def _euclidean_distance_2d(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def _joint_angle(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
) -> float:
    """Calculate the interior angle at joint b between vectors ba and bc in degrees."""
    v1 = (a[0] - b[0], a[1] - b[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    len1 = math.hypot(v1[0], v1[1])
    len2 = math.hypot(v2[0], v2[1])
    if len1 < 1e-6 or len2 < 1e-6:
        return 180.0
    dot = (v1[0] * v2[0] + v1[1] * v2[1]) / (len1 * len2)
    dot = max(-1.0, min(1.0, dot))
    return math.degrees(math.acos(dot))


def compute_hand_scale(landmarks: list[tuple[float, float]]) -> float:
    """Scale reference: distance from wrist (0) to middle finger MCP (9)."""
    if len(landmarks) < 21:
        return 0.1
    scale = _euclidean_distance_2d(landmarks[0], landmarks[9])
    return max(0.01, scale)


def evaluate_fingers(
    landmarks: list[tuple[float, float]],
    hand_scale: float,
) -> dict[str, FingerState]:
    """Analyze extension and curl for all 5 fingers with flexible geometric tolerance."""
    wrist = landmarks[0]
    finger_indices = {
        "thumb": (1, 2, 3, 4),
        "index": (5, 6, 7, 8),
        "middle": (9, 10, 11, 12),
        "ring": (13, 14, 15, 16),
        "pinky": (17, 18, 19, 20),
    }

    states: dict[str, FingerState] = {}

    for name, (mcp_idx, pip_idx, dip_idx, tip_idx) in finger_indices.items():
        mcp = landmarks[mcp_idx]
        pip = landmarks[pip_idx]
        dip = landmarks[dip_idx]
        tip = landmarks[tip_idx]

        dist_tip_wrist = _euclidean_distance_2d(tip, wrist)
        dist_pip_wrist = _euclidean_distance_2d(pip, wrist)
        dist_tip_mcp = _euclidean_distance_2d(tip, mcp)
        dist_pip_mcp = _euclidean_distance_2d(pip, mcp)

        ratio_wrist = dist_tip_wrist / max(1e-4, dist_pip_wrist)
        ratio_mcp = dist_tip_mcp / max(1e-4, dist_pip_mcp)

        if name == "thumb":
            # Thumb moves in opposition and lateral plane
            pinky_mcp = landmarks[17]
            index_mcp = landmarks[5]
            dist_to_pinky = _euclidean_distance_2d(tip, pinky_mcp) / hand_scale
            dist_to_index = _euclidean_distance_2d(tip, index_mcp) / hand_scale
            thumb_lateral = abs(tip[0] - landmarks[2][0])

            angle = _joint_angle(mcp, pip, tip)
            extended = (dist_to_pinky > 0.80 and thumb_lateral > 0.055) or (dist_to_index > 0.48) or (thumb_lateral > 0.070)
            curled = not extended and (dist_to_index < 0.38)
            states[name] = FingerState(
                extended=extended,
                curled=curled,
                joint_angle_deg=angle,
                tip_to_wrist_ratio=ratio_wrist,
                tip_to_mcp_ratio=ratio_mcp,
            )
        else:
            angle_pip = _joint_angle(mcp, pip, dip)
            angle_dip = _joint_angle(pip, dip, tip)
            avg_angle = (angle_pip + angle_dip) / 2.0

            # Flexible extension:
            # 1. Tip noticeably further from wrist than PIP and angle relatively straight
            # 2. Or ratio_wrist clearly extended
            # 3. Or tip above PIP when hand upright
            is_straight = avg_angle > 125.0
            tip_further = ratio_wrist > 1.10
            tip_above_pip = tip[1] < pip[1] - 0.015

            extended = (tip_further and is_straight) or (ratio_wrist > 1.20) or (tip_above_pip and is_straight)
            curled = (ratio_wrist < 1.05 and not tip_above_pip) or (ratio_mcp < 0.98 and not extended) or (tip[1] > pip[1] + 0.01 and not extended)

            if extended and curled:
                curled = False

            states[name] = FingerState(
                extended=extended,
                curled=curled,
                joint_angle_deg=avg_angle,
                tip_to_wrist_ratio=ratio_wrist,
                tip_to_mcp_ratio=ratio_mcp,
            )

    return states


def analyze_gesture(
    landmarks: list[tuple[float, float]],
    custom_thresholds: dict[str, float] | None = None,
) -> GestureAnalysis:
    """Full geometric multi-landmark classification with flexible tolerances."""
    if len(landmarks) < 21:
        return GestureAnalysis(gesture="No hand", confidence=0.0, action="NO HAND DETECTED")

    thresholds = {
        "pinch_ratio": 0.38,
        "pinch_exit_ratio": 0.48,
        "v_separation": 0.16,
        "min_confidence": 0.45,
    }
    if custom_thresholds:
        thresholds.update(custom_thresholds)

    hand_scale = compute_hand_scale(landmarks)
    finger_states = evaluate_fingers(landmarks, hand_scale)

    wrist = landmarks[0]
    middle_mcp = landmarks[9]
    dx = middle_mcp[0] - wrist[0]
    dy = middle_mcp[1] - wrist[1]
    hand_roll = math.degrees(math.atan2(dx, -dy))

    thumb = finger_states["thumb"]
    idx = finger_states["index"]
    mid = finger_states["middle"]
    rng = finger_states["ring"]
    pnk = finger_states["pinky"]

    # Pinch metric: distance between thumb tip (4) and index tip (8) normalized by hand_scale
    raw_pinch_dist = _euclidean_distance_2d(landmarks[4], landmarks[8])
    pinch_ratio = raw_pinch_dist / hand_scale

    # V-sign separation between index tip (8) and middle tip (12)
    v_separation = _euclidean_distance_2d(landmarks[8], landmarks[12]) / hand_scale

    scores: dict[str, float] = {}

    # 1. PINCH (Shoot)
    # High priority: thumb and index tips in contact or close proximity
    pinch_thresh = thresholds["pinch_ratio"]
    if pinch_ratio < pinch_thresh:
        dist_score = 1.0 - (pinch_ratio / pinch_thresh) * 0.30
        scores["Pinch"] = max(0.70, min(0.99, dist_score))
    elif pinch_ratio < thresholds["pinch_exit_ratio"]:
        scores["Pinch"] = max(0.40, 0.70 * (1.0 - (pinch_ratio - pinch_thresh) / (thresholds["pinch_exit_ratio"] - pinch_thresh)))
    else:
        scores["Pinch"] = 0.0

    # 2. V SIGN (Switch Weapon)
    # Index & middle extended, ring & pinky not extended
    v_score = 0.0
    if idx.extended and mid.extended and not rng.extended and not pnk.extended:
        v_score = 0.80
        if rng.curled and pnk.curled:
            v_score += 0.12
        if v_separation > thresholds["v_separation"]:
            v_score += 0.06
    scores["V sign"] = min(0.98, v_score)

    # 3. INDEX FINGER (Aiming)
    # Index extended, other three main fingers not extended, not pinching
    idx_score = 0.0
    if idx.extended and not mid.extended and not rng.extended and not pnk.extended:
        idx_score = 0.80
        if mid.curled and rng.curled and pnk.curled:
            idx_score += 0.12
        if pinch_ratio > 0.35:
            idx_score += 0.06
    scores["Index finger"] = min(0.98, idx_score)

    # 4. CLOSED FIST (Build Mode)
    # Four main fingers not extended
    fist_score = 0.0
    curled_count = sum([idx.curled, mid.curled, rng.curled, pnk.curled])
    non_extended_count = sum([not idx.extended, not mid.extended, not rng.extended, not pnk.extended])

    if non_extended_count == 4 and pinch_ratio > 0.28:
        fist_score = 0.75 + (curled_count / 4.0) * 0.20
        if thumb.curled or not thumb.extended:
            fist_score += 0.04
    scores["Closed fist"] = min(0.98, fist_score)

    # 5. OPEN PALM (Move Player)
    # Flexible open palm: at least 3-4 fingers extended, thumb extended or natural
    open_score = 0.0
    extended_count = sum([idx.extended, mid.extended, rng.extended, pnk.extended])
    if extended_count >= 4 and thumb.extended:
        open_score = 0.95
    elif extended_count >= 4:
        open_score = 0.90
    elif extended_count == 3 and not (idx.extended and mid.extended and not rng.extended and not pnk.extended):
        # Slightly relaxed hand while moving (e.g., pinky curled slightly)
        open_score = 0.78
    scores["Open palm"] = min(0.98, open_score)

    # 6. THUMBS UP (Reload)
    thumbs_score = 0.0
    thumb_lateral = abs(landmarks[4][0] - landmarks[2][0])
    if thumb.extended and thumb_lateral > 0.070 and non_extended_count >= 3:
        if landmarks[4][1] < landmarks[3][1] < landmarks[2][1]:
            thumbs_score = 0.85 + (0.12 if non_extended_count == 4 else 0.0)
    scores["Thumbs up"] = min(0.96, thumbs_score)

    # Resolve winning gesture with unambiguous priority
    best_gesture = "Unknown"
    best_score = 0.0

    if scores.get("Pinch", 0.0) >= 0.70:
        best_gesture = "Pinch"
        best_score = scores["Pinch"]
    else:
        for gest, score in scores.items():
            if score > best_score:
                best_score = score
                best_gesture = gest

    if best_score < thresholds["min_confidence"]:
        best_gesture = "Unknown"

    action_map = {
        "Open palm": "MOVING",
        "Index finger": "AIMING",
        "Pinch": "SHOOTING",
        "V sign": "SWITCH WEAPON",
        "Closed fist": "BUILD COVER",
        "Thumbs up": "RELOAD",
        "Unknown": "UNCERTAIN GESTURE",
        "No hand": "NO HAND DETECTED",
    }

    distance_guidance = "Good distance"
    if hand_scale < 0.09:
        distance_guidance = "Move hand closer to camera"
    elif hand_scale > 0.42:
        distance_guidance = "Move hand further from camera"

    return GestureAnalysis(
        gesture=best_gesture,
        confidence=best_score,
        action=action_map.get(best_gesture, "IDLE"),
        hand_scale=hand_scale,
        palm_facing="forward" if abs(hand_roll) < 75 else "side",
        hand_roll_deg=hand_roll,
        finger_states=finger_states,
        pinch_distance_ratio=pinch_ratio,
        lighting_quality="Good",
        distance_guidance=distance_guidance,
        raw_scores=scores,
    )


def recognize_gesture(landmarks: list[tuple[float, float]]) -> str:
    """Backward-compatible entry point returning the winning gesture name."""
    if len(landmarks) < 21:
        return "No hand"
    analysis = analyze_gesture(landmarks)
    if analysis.gesture != "Unknown":
        return analysis.gesture

    thumb_extended = abs(landmarks[4][0] - landmarks[2][0]) > 0.075
    extended = []
    for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)):
        extended.append(landmarks[tip][1] < landmarks[pip][1] - 0.025)
    if math.hypot(landmarks[4][0] - landmarks[8][0], landmarks[4][1] - landmarks[8][1]) < 0.055:
        return "Pinch"
    if extended[0] and extended[1] and not extended[2] and not extended[3]:
        return "V sign"
    if thumb_extended and not any(extended) and landmarks[4][1] < landmarks[3][1] < landmarks[2][1]:
        return "Thumbs up"
    if all(extended) and thumb_extended:
        return "Open palm"
    if extended[0] and not any(extended[1:]) and not thumb_extended:
        return "Index finger"
    if not any(extended) and not thumb_extended:
        return "Closed fist"
    return "Unknown"
