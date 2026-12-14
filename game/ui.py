"""Original-shape game screens, HUD, and interactive gesture calibration."""

from __future__ import annotations

from typing import Any

import pygame

from game.settings import COLORS
from gestures.calibration import Calibration, TEST_GESTURES_LIST, PRESETS


class UI:
    def __init__(self):
        self.fonts: dict[tuple[int, bool], pygame.font.Font] = {}

    def font(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key not in self.fonts:
            font = pygame.font.Font(None, size)
            font.set_bold(bold)
            self.fonts[key] = font
        return self.fonts[key]

    def text(
        self,
        surface: pygame.Surface,
        value: str,
        position: tuple[int, int],
        size: int = 24,
        color: tuple[int, int, int] = COLORS["white"],
        bold: bool = False,
        center: bool = False,
    ) -> pygame.Rect:
        image = self.font(size, bold).render(value, True, color)
        rect = image.get_rect()
        if center:
            rect.center = position
        else:
            rect.topleft = position
        surface.blit(image, rect)
        return rect

    def panel(self, surface: pygame.Surface, rect: pygame.Rect, alpha: int = 225) -> None:
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((*COLORS["panel"], alpha))
        surface.blit(panel, rect.topleft)
        pygame.draw.rect(surface, (105, 142, 147), rect, 1, border_radius=8)

    def draw_menu(self, surface: pygame.Surface, mode: str) -> dict[str, pygame.Rect]:
        width, height = surface.get_size()
        surface.fill((17, 40, 50))
        for i in range(8):
            radius = 130 + i * 75
            pygame.draw.circle(surface, (22 + i * 2, 55 + i * 2, 60 + i), (width // 2, height // 2), radius, 1)
        self.text(surface, "ISLAND", (width // 2, 120), 92, COLORS["mint"], True, True)
        self.text(surface, "LAST LIGHT", (width // 2, 186), 43, COLORS["white"], True, True)
        self.text(surface, "AI Gesture-Controlled Battle Royale", (width // 2, 222), 22, COLORS["muted"], center=True)
        buttons: dict[str, pygame.Rect] = {}
        labels = (
            ("play", "DROP INTO BATTLE ROYALE"),
            ("practice", "PRACTICE RANGE (TRAINING)"),
            ("calibrate", "GESTURE CALIBRATION"),
            ("settings", "SETTINGS"),
            ("quit", "EXIT"),
        )
        start_y = height // 2 - 60
        for index, (key, label) in enumerate(labels):
            rect = pygame.Rect(width // 2 - 200, start_y + index * 54, 400, 44)
            bg_col = (41, 126, 100) if key == "play" else ((33, 95, 110) if key == "practice" else (39, 72, 81))
            border_col = (101, 193, 159) if key in {"play", "practice"} else (74, 112, 121)
            pygame.draw.rect(surface, bg_col, rect, border_radius=8)
            pygame.draw.rect(surface, border_col, rect, 1, border_radius=8)
            self.text(surface, label, rect.center, 20, COLORS["white"], True, True)
            buttons[key] = rect
        self.text(surface, f"CONTROL MODE  /  {mode.upper()}  (click to cycle)", (width // 2, height - 88), 18, COLORS["gold"], center=True)
        buttons["mode"] = pygame.Rect(width // 2 - 190, height - 110, 380, 44)
        self.text(surface, "WASD move  |  Mouse aim & fire  |  Q build  |  E harvest  |  M mode  |  C camera toggle", (width // 2, height - 36), 18, COLORS["muted"], center=True)
        return buttons

    def draw_settings(self, surface: pygame.Surface, config: dict[str, Any], selected: int = 0) -> dict[str, pygame.Rect]:
        width, height = surface.get_size()
        surface.fill((17, 40, 50))
        self.text(surface, "SETTINGS & PRESETS", (width // 2, 95), 56, COLORS["mint"], True, True)
        preset = config.get("preset", "Balanced")
        lines = [
            f"Control mode: {str(config['control_mode']).upper()}",
            f"Sensitivity Preset: {preset.upper()}",
            f"Camera index: {config['camera_index']}",
            f"Camera preview: {'ON' if config['show_camera_preview'] else 'OFF'}",
            f"Gesture dead zone: {float(config['gesture_dead_zone']):.2f}",
            "LEFT / RIGHT change value   |   UP / DOWN navigate",
        ]
        for index, value in enumerate(lines):
            color = COLORS["gold"] if index == selected else COLORS["white"]
            self.text(surface, value, (width // 2, 185 + index * 48), 24, color if index < 5 else COLORS["muted"], center=True)
        back = pygame.Rect(width // 2 - 130, height - 90, 260, 44)
        pygame.draw.rect(surface, (39, 72, 81), back, border_radius=8)
        self.text(surface, "BACK   (ESC)", back.center, 21, COLORS["white"], True, True)
        return {"back": back}

    def draw_calibration(
        self,
        surface: pygame.Surface,
        gesture: str,
        status: str,
        calibration: Calibration | None = None,
        confidence: float = 0.0,
        lighting: str = "Good",
        distance: str = "Good distance",
        test_progress: float = 0.0,
    ) -> None:
        width, height = surface.get_size()
        surface.fill((17, 40, 50))
        step = calibration.step if calibration else 0

        step_titles = [
            "STEP 1 / 4: CAMERA & ENVIRONMENT CHECK",
            "STEP 2 / 4: NEUTRAL REST POSITION",
            "STEP 3 / 4: INTERACTIVE GESTURE TESTING",
            "STEP 4 / 4: CALIBRATION COMPLETE",
        ]
        self.text(surface, "AI GESTURE CALIBRATION", (width // 2, 50), 44, COLORS["mint"], True, True)
        self.text(surface, step_titles[min(step, 3)], (width // 2, 92), 22, COLORS["gold"], True, True)

        # Ambient indicators card
        info_panel = pygame.Rect(width // 2 - 380, 125, 760, 68)
        self.panel(surface, info_panel, 230)

        # Lighting badge
        light_color = COLORS["health"] if "Good" in lighting or "Excellent" in lighting else ((255, 201, 88) if "Fair" in lighting else COLORS["red"])
        self.text(surface, f"LIGHTING: {lighting.upper()}", (width // 2 - 350, 142), 17, light_color, True)

        # Distance badge
        dist_color = COLORS["health"] if "Good" in distance else (255, 201, 88)
        self.text(surface, f"DISTANCE: {distance.upper()}", (width // 2 - 60, 142), 17, dist_color, True)

        # Tracking badge
        track_color = COLORS["health"] if gesture not in {"No hand", "Unknown"} else ((255, 201, 88) if gesture == "Unknown" else COLORS["red"])
        self.text(surface, f"TRACKING: {gesture.upper()}", (width // 2 + 180, 142), 17, track_color, True)

        # Step content
        content_rect = pygame.Rect(width // 2 - 380, 210, 760, 360)
        self.panel(surface, content_rect, 210)

        if step == 0:
            self.text(surface, "Position your hand comfortably inside the camera view.", (width // 2, 245), 23, COLORS["white"], center=True)
            self.text(surface, "Check the camera preview on the right. Keep your palm facing the webcam.", (width // 2, 280), 19, COLORS["muted"], center=True)
            self.text(surface, "Ensure your room is well lit without strong direct backlight.", (width // 2, 310), 18, COLORS["muted"], center=True)

            # Center target box
            target_box = pygame.Rect(width // 2 - 80, 345, 160, 120)
            pygame.draw.rect(surface, (60, 120, 110), target_box, 2, border_radius=10)
            self.text(surface, "REST AREA", target_box.center, 16, COLORS["mint"], center=True)

            self.text(surface, "Press SPACE to lock neutral center   |   ESC to return", (width // 2, 510), 20, COLORS["gold"], True, True)

        elif step == 1:
            self.text(surface, "Neutral Center Position", (width // 2, 245), 26, COLORS["mint"], True, True)
            self.text(surface, "Rest your hand at your natural, comfortable center position.", (width // 2, 285), 20, COLORS["white"], center=True)
            self.text(surface, "Moving your hand away from this center will move your player.", (width // 2, 315), 18, COLORS["muted"], center=True)

            if calibration and calibration.samples:
                c = calibration.center
                self.text(surface, f"Calibrated Neutral Center: ({c[0]:.2f}, {c[1]:.2f})", (width // 2, 370), 22, COLORS["health"], True, True)
            else:
                self.text(surface, f"Current Hand Position Detected: {gesture}", (width // 2, 370), 20, COLORS["gold"], center=True)

            self.text(surface, "Press SPACE to save neutral center & proceed   |   ESC to cancel", (width // 2, 510), 20, COLORS["gold"], True, True)

        elif step == 2:
            test_idx = calibration.test_index if calibration else 0
            if test_idx < len(TEST_GESTURES_LIST):
                t_name, t_action, t_hint = TEST_GESTURES_LIST[test_idx]
                self.text(surface, f"PRACTISE GESTURE {test_idx + 1} OF {len(TEST_GESTURES_LIST)}: {t_name.upper()}", (width // 2, 240), 24, COLORS["gold"], True, True)
                self.text(surface, f"Action: {t_action}", (width // 2, 275), 22, COLORS["mint"], True, True)
                self.text(surface, f"How to pose: {t_hint}", (width // 2, 310), 19, COLORS["white"], center=True)

                # Detection feedback
                is_matching = (gesture == t_name and confidence >= 0.55)
                fb_color = COLORS["health"] if is_matching else ((255, 201, 88) if gesture != "No hand" else COLORS["red"])
                fb_text = f"Detected: {gesture.upper()} ({int(confidence * 100)}%)" if gesture != "No hand" else "No hand detected"
                self.text(surface, fb_text, (width // 2, 360), 22, fb_color, True, True)

                # Progress bar for holding gesture
                bar_rect = pygame.Rect(width // 2 - 160, 400, 320, 20)
                pygame.draw.rect(surface, (38, 53, 58), bar_rect, border_radius=6)
                pygame.draw.rect(surface, COLORS["health"], (bar_rect.x, bar_rect.y, int(bar_rect.width * test_progress), bar_rect.height), border_radius=6)
                pygame.draw.rect(surface, (105, 142, 147), bar_rect, 1, border_radius=6)
                self.text(surface, "Hold steady to confirm" if not is_matching else "Great! Hold steady...", (width // 2, 435), 17, COLORS["muted"], center=True)

                self.text(surface, "Press N to skip to next gesture   |   ESC to return", (width // 2, 510), 18, COLORS["muted"], center=True)

        elif step >= 3:
            self.text(surface, "SUCCESS! GESTURES CALIBRATED", (width // 2, 250), 30, COLORS["mint"], True, True)
            self.text(surface, "All controls are tuned to your hand size, distance, and lighting.", (width // 2, 295), 20, COLORS["white"], center=True)

            preset_name = calibration.profile.preset_name if calibration else "Balanced"
            self.text(surface, f"Active Sensitivity Preset: {preset_name.upper()}", (width // 2, 340), 22, COLORS["gold"], True, True)
            self.text(surface, "Press LEFT / RIGHT to switch preset (Beginner / Balanced / Advanced)", (width // 2, 375), 17, COLORS["muted"], center=True)

            self.text(surface, "Press SPACE or ENTER to enter Practice Range   |   ESC for Menu", (width // 2, 510), 22, COLORS["health"], True, True)

        self.text(surface, f"CAMERA: {status}", (width // 2, height - 30), 16, COLORS["muted"], center=True)

    def draw_hud(
        self,
        surface: pygame.Surface,
        manager: Any,
        gesture: str,
        camera_status: str,
        mode: str,
        confidence: float = 1.0,
        action: str = "IDLE",
        lighting: str = "Good",
        distance: str = "Good distance",
    ) -> None:
        player = manager.player
        width, height = surface.get_size()

        # Vitals
        self.panel(surface, pygame.Rect(18, height - 105, 285, 84))
        self.text(surface, "VITALS", (32, height - 94), 17, COLORS["muted"], True)
        self._bar(surface, 32, height - 69, 246, 15, player.health / player.max_health, COLORS["health"])
        self._bar(surface, 32, height - 47, 246, 12, player.shield / player.max_shield, COLORS["shield"])
        self.text(surface, f"{int(player.health):03d}", (236, height - 88), 19, COLORS["white"], True)

        # Weapon & Resources
        self.panel(surface, pygame.Rect(width - 296, height - 105, 278, 84))
        self.text(surface, player.weapon.spec.name, (width - 280, height - 94), 19, COLORS["gold"], True)
        reserve = player.reserve_ammo.get(player.weapon.spec.ammo_type, 0)
        if player.weapon.is_reloading:
            ammo_str = "RELOADING..."
            ammo_col = COLORS["gold"]
        elif player.weapon.ammo == 0 and reserve == 0:
            ammo_str = "EMPTY (FIND LOOT)"
            ammo_col = (255, 90, 90)
        else:
            ammo_str = f"{player.weapon.ammo:02d} / {reserve}"
            ammo_col = COLORS["white"]
        self.text(surface, ammo_str, (width - 280, height - 61), 22, ammo_col, True)
        self.text(surface, "  ".join(f"{key[:1].upper()} {value}" for key, value in player.resources.items()), (width - 280, height - 34), 16, COLORS["muted"])

        # Notification banner for ammo refilled or alert
        if getattr(manager, "last_message", ""):
            msg = manager.last_message
            msg_col = (255, 215, 80) if "REFILL" in msg else ((255, 110, 110) if "OUT OF AMMO" in msg else COLORS["mint"])
            msg_panel = pygame.Rect(width // 2 - 240, height - 76, 480, 28)
            self.panel(surface, msg_panel, 225)
            self.text(surface, msg, msg_panel.center, 15, msg_col, True, True)

        # Nearest ammo pointer if active weapon is completely dry
        if player.weapon.ammo == 0 and reserve == 0:
            ammo_items = [it for it in getattr(manager, "loot", []) if it.alive and it.kind == "ammo"]
            if ammo_items:
                nearest = min(ammo_items, key=lambda it: player.position.distance_to(it.position))
                dist = player.position.distance_to(nearest.position)
                direction = (nearest.position - player.position).normalize() if dist > 0 else pygame.Vector2()
                hint_str = f"NEAREST AMMO LOOT: {int(dist)}m"
                arrow_center = pygame.Vector2(width // 2, height - 105)
                self.text(surface, hint_str, (int(arrow_center.x), int(arrow_center.y - 12)), 15, (255, 215, 80), True, True)
                arrow_tip = arrow_center + direction * 16
                pygame.draw.line(surface, (255, 215, 80), (int(arrow_center.x), int(arrow_center.y)), (int(arrow_tip.x), int(arrow_tip.y)), 3)

        # Center Match Status
        self.panel(surface, pygame.Rect(width // 2 - 150, 16, 300, 58), 210)
        self.text(surface, f"PLAYERS LEFT   {manager.enemies_remaining + 1}", (width // 2, 34), 24, COLORS["white"], True, True)
        self.text(surface, f"ZONE {manager.storm.time_to_shrink:04.1f}s  |  PHASE {manager.storm.phase + 1}", (width // 2, 58), 16, (217, 180, 255), True, True)

        # Gesture Status HUD Badge (Top-Left)
        hud_h = 100 if mode != "keyboard" else 74
        self.panel(surface, pygame.Rect(18, 18, 290, hud_h), 220)
        self.text(surface, f"MODE  {mode.upper()}", (31, 25), 15, COLORS["gold"], True)

        if mode != "keyboard":
            # Color-coded hand status
            is_valid = gesture not in {"No hand", "Unknown"}
            if not is_valid and gesture == "No hand":
                dot_col = COLORS["red"]
                badge_text = "NO HAND DETECTED"
            elif not is_valid:
                dot_col = (255, 201, 88)
                badge_text = f"UNCERTAIN ({int(confidence * 100)}%)"
            elif confidence >= 0.70:
                dot_col = COLORS["health"]
                badge_text = f"{gesture.upper()} ({int(confidence * 100)}%)"
            else:
                dot_col = (255, 201, 88)
                badge_text = f"{gesture.upper()} ({int(confidence * 100)}%)"

            # Indicator dot
            pygame.draw.circle(surface, dot_col, (36, 52), 5)
            self.text(surface, badge_text, (48, 44), 17, COLORS["white"], True)

            # Confidence bar
            conf_bar = pygame.Rect(32, 67, 130, 6)
            pygame.draw.rect(surface, (38, 53, 58), conf_bar, border_radius=3)
            pygame.draw.rect(surface, dot_col, (conf_bar.x, conf_bar.y, int(conf_bar.width * max(0.0, min(1.0, confidence))), conf_bar.height), border_radius=3)

            # Action label
            self.text(surface, f"ACTION: {action[:14]}", (172, 64), 13, COLORS["mint"], True)

            # Advisory if lighting or distance poor
            if "Poor" in lighting:
                self.text(surface, f"! {lighting}", (31, 80), 12, (255, 100, 100))
            elif "Move" in distance:
                self.text(surface, f"! {distance}", (31, 80), 12, (255, 201, 88))
            else:
                camera_label = camera_status if len(camera_status) <= 28 else camera_status[:25] + "..."
                self.text(surface, f"CAM: {camera_label}", (31, 80), 12, COLORS["muted"])
        else:
            self.text(surface, "KEYBOARD & MOUSE ACTIVE", (31, 50), 16, COLORS["white"])

        self._draw_minimap(surface, manager)

    def draw_practice_banner(self, surface: pygame.Surface, feedback_msg: str, completed_tasks: list[str]) -> None:
        """Render a helpful beginner training banner in Practice Mode."""
        width, _ = surface.get_size()
        panel_rect = pygame.Rect(width // 2 - 260, 84, 520, 64)
        self.panel(surface, panel_rect, 220)
        self.text(surface, "PRACTICE RANGE - GESTURE TRAINING", (width // 2, 98), 17, COLORS["gold"], True, True)
        self.text(surface, feedback_msg, (width // 2, 126), 20, COLORS["mint"], True, True)

    def _bar(self, surface: pygame.Surface, x: int, y: int, width: int, height: int, fraction: float, color: tuple[int, int, int]) -> None:
        pygame.draw.rect(surface, (38, 53, 58), (x, y, width, height), border_radius=5)
        pygame.draw.rect(surface, color, (x, y, round(width * max(0, min(1, fraction))), height), border_radius=5)

    def _draw_minimap(self, surface: pygame.Surface, manager: Any) -> None:
        width, _ = surface.get_size()
        rect = pygame.Rect(width - 150, 18, 132, 104)
        self.panel(surface, rect, 215)
        inner = rect.inflate(-10, -10)
        pygame.draw.rect(surface, (48, 96, 76), inner)
        scale_x = inner.width / manager.world.size[0]
        scale_y = inner.height / manager.world.size[1]
        previous_clip = surface.get_clip()
        surface.set_clip(inner)
        center = (round(inner.x + manager.storm.center.x * scale_x), round(inner.y + manager.storm.center.y * scale_y))
        pygame.draw.circle(surface, (205, 162, 255), center, round(manager.storm.radius * scale_x), 1)
        for item in getattr(manager, "loot", []):
            if item.alive and item.kind == "ammo":
                point = (round(inner.x + item.position.x * scale_x), round(inner.y + item.position.y * scale_y))
                pygame.draw.circle(surface, (247, 193, 81), point, 2)
        player = (round(inner.x + manager.player.position.x * scale_x), round(inner.y + manager.player.position.y * scale_y))
        pygame.draw.circle(surface, COLORS["white"], player, 3)
        for enemy in manager.living_enemies:
            point = (round(inner.x + enemy.position.x * scale_x), round(inner.y + enemy.position.y * scale_y))
            pygame.draw.circle(surface, COLORS["red"], point, 2)
        surface.set_clip(previous_clip)

    def draw_overlay(self, surface: pygame.Surface, title: str, subtitle: str, accent: tuple[int, int, int]) -> None:
        width, height = surface.get_size()
        shade = pygame.Surface((width, height), pygame.SRCALPHA)
        shade.fill((5, 14, 21, 190))
        surface.blit(shade, (0, 0))
        self.text(surface, title, (width // 2, height // 2 - 50), 66, accent, True, True)
        self.text(surface, subtitle, (width // 2, height // 2 + 5), 24, COLORS["white"], center=True)
        self.text(surface, "ENTER  continue     |     ESC  menu", (width // 2, height // 2 + 64), 20, COLORS["muted"], center=True)

    def draw_camera_preview(
        self,
        surface: pygame.Surface,
        frame: Any,
        connected: bool | None,
        gesture: str = "",
        confidence: float = 0.0,
    ) -> None:
        width, _ = surface.get_size()
        preview_rect = pygame.Rect(width - 180, 130, 162, 122)
        pygame.draw.rect(surface, (19, 31, 37), preview_rect, border_radius=6)
        if frame is not None:
            try:
                rgb = frame[:, :, ::-1].copy()
                image = pygame.image.frombuffer(rgb.tobytes(), (rgb.shape[1], rgb.shape[0]), "RGB")
                image = pygame.transform.smoothscale(image, preview_rect.size)
                surface.blit(image, preview_rect)
            except (ValueError, pygame.error):
                pass
        else:
            self.text(surface, "NO VIDEO", preview_rect.center, 18, COLORS["muted"], center=True)

        border_col = (101, 193, 159) if connected and gesture not in {"No hand", "Unknown"} else ((255, 201, 88) if connected else COLORS["red"])
        pygame.draw.rect(surface, border_col, preview_rect, 2, border_radius=6)
        dot_color = COLORS["health"] if connected else COLORS["red"]
        pygame.draw.circle(surface, dot_color, (preview_rect.x + 10, preview_rect.y + 10), 4)

        if gesture and gesture != "No hand":
            # Tiny badge at bottom of preview
            badge_surf = pygame.Surface((preview_rect.width - 4, 18), pygame.SRCALPHA)
            badge_surf.fill((10, 20, 25, 200))
            surface.blit(badge_surf, (preview_rect.x + 2, preview_rect.bottom - 20))
            self.text(surface, f"{gesture[:8]} {int(confidence*100)}%", (preview_rect.centerx, preview_rect.bottom - 11), 12, COLORS["mint"], center=True)
