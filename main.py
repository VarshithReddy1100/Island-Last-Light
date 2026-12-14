"""Launch the standalone Island: Last Light battle royale with AI Gesture Controls."""

from __future__ import annotations

import importlib.metadata
import sys
from dataclasses import dataclass
from typing import Any

import pygame

from game.game_manager import GameManager
from game.settings import ROOT, load_config, save_config, COLORS
from game.ui import UI
from gestures.calibration import PRESETS
from gestures.gesture_controller import GestureController
from gestures.gesture_mapping import GestureInput


@dataclass
class GameControls:
    movement: pygame.Vector2
    aim: pygame.Vector2 | None
    shooting: bool
    reload: bool
    build: bool
    harvest: bool
    switch_weapon: bool
    pause: bool


def resolve_game_controls(
    mode: str,
    gesture: GestureInput,
    keyboard_movement: pygame.Vector2,
    mouse_aim: pygame.Vector2,
    mouse_shoot: bool,
    screen_size: tuple[int, int],
    camera_position: pygame.Vector2,
    harvest_key: bool = False,
) -> GameControls:
    """Resolve actor controls while keeping Gesture mode independent of mouse/keyboard."""
    gesture_movement = gesture.movement or pygame.Vector2()
    gesture_aim = None
    if gesture.aim is not None:
        gesture_aim = pygame.Vector2(
            gesture.aim[0] * screen_size[0] + camera_position.x,
            gesture.aim[1] * screen_size[1] + camera_position.y,
        )
    if mode == "gesture":
        return GameControls(
            gesture_movement,
            gesture_aim,
            gesture.shoot,
            gesture.reload,
            gesture.build,
            gesture.gesture == "Open palm",
            gesture.switch_weapon,
            False,
        )
    if mode == "keyboard":
        return GameControls(
            keyboard_movement,
            mouse_aim,
            mouse_shoot,
            False,
            False,
            harvest_key,
            False,
            False,
        )
    return GameControls(
        keyboard_movement + gesture_movement,
        gesture_aim or mouse_aim,
        mouse_shoot or gesture.shoot,
        gesture.reload,
        gesture.build,
        harvest_key or gesture.gesture == "Open palm",
        gesture.switch_weapon,
        False,
    )


def startup_check(config: dict[str, object]) -> list[str]:
    """Report runtime prerequisites without making webcam/model failures fatal."""
    messages = [f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"]
    for package in ("pygame", "opencv-contrib-python", "mediapipe", "numpy", "pytest"):
        try:
            messages.append(f"{package}: {importlib.metadata.version(package)}")
        except importlib.metadata.PackageNotFoundError:
            messages.append(f"{package}: MISSING")
    model_path = ROOT / str(config.get("hand_model_path", "assets/hand_landmarker.task"))
    messages.append(f"Hand model: {'available' if model_path.is_file() else 'not installed'} ({model_path})")
    messages.append(f"Webcam: camera {config.get('camera_index', 0)} check runs asynchronously")
    return messages


def main() -> int:
    config = load_config()
    if "preset" not in config:
        config["preset"] = "Balanced"
    for message in startup_check(config):
        print(f"[startup] {message}")

    pygame.init()
    pygame.display.set_caption("Island: Last Light - AI Gesture Edition")
    size = int(config["width"]), int(config["height"])
    screen = pygame.display.set_mode(size, pygame.DOUBLEBUF)
    clock = pygame.time.Clock()
    ui = UI()

    preset_name = str(config.get("preset", "Balanced"))
    controller = GestureController(
        int(config["camera_index"]),
        str(ROOT / str(config["hand_model_path"])),
        float(config["gesture_dead_zone"]),
        float(config["gesture_smoothing"]),
        preset=preset_name,
    )
    controller.start()

    scene = "menu"
    manager: GameManager | None = None
    practice_manager: GameManager | None = None
    practice_feedback = "Practise gestures: Open Palm = Move | Index = Aim | Pinch = Shoot | V Sign = Switch | Fist = Build"
    settings_row = 0
    test_progress = 0.0
    running = True

    try:
        while running:
            dt = min(clock.tick(int(config["fps"])) / 1000.0, 0.05)
            gesture_input = controller.update()
            mouse_position = pygame.mouse.get_pos()
            buttons = ui.draw_menu(screen, str(config["control_mode"])) if scene == "menu" else {}

            # Handle interactive calibration progress
            if scene == "calibration" and controller.calibration.step == 2:
                completed_step, test_progress = controller.calibration.update_test(
                    gesture_input.gesture, gesture_input.confidence
                )
                if completed_step:
                    print(f"[calibration] Gesture verified: {gesture_input.gesture}")

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif scene == "menu":
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            manager = GameManager(*size, bot_count=int(config["bot_count"]))
                            scene = "game"
                        elif event.key == pygame.K_p:
                            practice_manager = _init_practice_manager(size)
                            scene = "practice"
                        elif event.key == pygame.K_s:
                            scene = "settings"
                        elif event.key == pygame.K_c:
                            controller.calibration.reset()
                            scene = "calibration"
                        elif event.key == pygame.K_m:
                            _cycle_mode(config)
                        elif event.key == pygame.K_ESCAPE:
                            running = False
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        for key, rect in buttons.items():
                            if rect.collidepoint(event.pos):
                                if key == "play":
                                    manager = GameManager(*size, bot_count=int(config["bot_count"]))
                                    scene = "game"
                                elif key == "practice":
                                    practice_manager = _init_practice_manager(size)
                                    scene = "practice"
                                elif key == "settings":
                                    scene = "settings"
                                elif key == "calibrate":
                                    controller.calibration.reset()
                                    scene = "calibration"
                                elif key == "mode":
                                    _cycle_mode(config)
                                elif key == "quit":
                                    running = False

                elif scene == "settings":
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                            scene = "menu"
                        elif event.key in (pygame.K_UP, pygame.K_DOWN):
                            settings_row = (settings_row + (1 if event.key == pygame.K_DOWN else -1)) % 5
                        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                            _adjust_setting(config, controller, settings_row, 1 if event.key == pygame.K_RIGHT else -1)
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        if pygame.Rect(size[0] // 2 - 130, size[1] - 90, 260, 44).collidepoint(event.pos):
                            scene = "menu"

                elif scene == "calibration":
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            scene = "menu"
                        elif event.key == pygame.K_SPACE:
                            cal = controller.calibration
                            if cal.step == 0:
                                cal.advance_step()
                            elif cal.step == 1:
                                center = controller.calibrate()
                                if center is not None:
                                    config["gesture_dead_zone"] = controller.dead_zone
                                    print(f"[calibration] Neutral center saved: ({center[0]:.3f}, {center[1]:.3f})")
                                cal.advance_step()
                            elif cal.step == 2:
                                cal.advance_step()
                            elif cal.step >= 3:
                                practice_manager = _init_practice_manager(size)
                                scene = "practice"
                        elif event.key == pygame.K_n and controller.calibration.step == 2:
                            # Skip to next test gesture
                            controller.calibration.test_index = min(
                                len(PRESETS), controller.calibration.test_index + 1
                            )
                            if controller.calibration.test_index >= 5:
                                controller.calibration.step = 3
                        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT) and controller.calibration.step >= 3:
                            _cycle_preset(config, controller, 1 if event.key == pygame.K_RIGHT else -1)
                        elif event.key == pygame.K_RETURN and controller.calibration.step >= 3:
                            manager = GameManager(*size, bot_count=int(config["bot_count"]))
                            scene = "game"

                elif scene in {"game", "practice", "pause"}:
                    active_mgr = practice_manager if scene == "practice" else manager
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_ESCAPE, pygame.K_p):
                            if scene == "pause":
                                scene = "practice" if practice_manager is not None and active_mgr == practice_manager else "game"
                            else:
                                scene = "pause"
                        elif scene == "pause" and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            scene = "practice" if practice_manager is not None and active_mgr == practice_manager else "game"
                        elif scene == "pause" and event.key == pygame.K_m:
                            scene = "menu"
                        elif event.key == pygame.K_c:
                            config["show_camera_preview"] = not bool(config["show_camera_preview"])
                        elif event.key == pygame.K_m:
                            _cycle_mode(config)
                        elif active_mgr is not None and config["control_mode"] != "gesture":
                            if event.key == pygame.K_q:
                                active_mgr.build_cover()
                            elif event.key == pygame.K_r:
                                active_mgr.player.reload()
                            elif pygame.K_1 <= event.key <= pygame.K_4:
                                active_mgr.player.switch_weapon(event.key - pygame.K_1)
                    if scene in {"game", "practice"} and active_mgr and active_mgr.state in {"victory", "defeat"}:
                        if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            scene = "menu"

            # Render scenes
            if scene == "menu":
                ui.draw_menu(screen, str(config["control_mode"]))
            elif scene == "settings":
                ui.draw_settings(screen, config, settings_row)
            elif scene == "calibration":
                ui.draw_calibration(
                    screen,
                    gesture_input.gesture,
                    controller.status,
                    calibration=controller.calibration,
                    confidence=gesture_input.confidence,
                    lighting=controller.lighting_quality,
                    distance=controller.distance_status,
                    test_progress=test_progress,
                )
                if bool(config["show_camera_preview"]):
                    ui.draw_camera_preview(
                        screen,
                        controller.preview,
                        controller.detector.camera_available,
                        gesture=gesture_input.gesture,
                        confidence=gesture_input.confidence,
                    )
            elif scene in {"game", "practice", "pause"}:
                active_mgr = practice_manager if scene == "practice" else manager
                if active_mgr is not None:
                    if scene in {"game", "practice"} and active_mgr.state == "playing":
                        mode = str(config["control_mode"])
                        keyboard_move = pygame.Vector2()
                        harvest_key = False
                        if mode != "gesture":
                            keys = pygame.key.get_pressed()
                            keyboard_move = pygame.Vector2(
                                float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT]),
                                float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP]),
                            )
                            harvest_key = bool(keys[pygame.K_e])
                            mouse_aim = pygame.Vector2(mouse_position) + active_mgr.camera.position
                            mouse_shoot = pygame.mouse.get_pressed()[0]
                        else:
                            mouse_aim = pygame.Vector2()
                            mouse_shoot = False

                        controls = resolve_game_controls(
                            mode,
                            gesture_input,
                            keyboard_move,
                            mouse_aim,
                            mouse_shoot,
                            size,
                            active_mgr.camera.position,
                            harvest_key,
                        )

                        if controls.switch_weapon:
                            active_mgr.player.switch_weapon()
                            if scene == "practice":
                                practice_feedback = "Great! Weapon switched using V Sign."
                        if controls.build:
                            if scene == "practice":
                                practice_feedback = "Great! Cover wall placed using Closed Fist."
                        if controls.shooting and scene == "practice":
                            practice_feedback = "Great! Weapon fired using Pinch gesture."
                        if controls.movement.length_squared() > 0 and scene == "practice":
                            practice_feedback = "Great! Moving player using Open Palm."
                        if controls.pause:
                            scene = "pause"

                        active_mgr.update(
                            dt,
                            controls.movement,
                            controls.aim,
                            controls.shooting,
                            controls.reload,
                            controls.build,
                            controls.harvest,
                        )
                        active_mgr.camera.follow(active_mgr.player.position, dt)

                    _draw_world(
                        screen,
                        active_mgr,
                        ui,
                        controller,
                        config,
                        str(config["control_mode"]),
                        gesture_input=gesture_input,
                    )

                    if scene == "practice":
                        ui.draw_practice_banner(screen, practice_feedback, [])
                    elif scene == "pause":
                        ui.draw_overlay(screen, "PAUSED", "Press ESC, P, or SPACE to continue  |  M for Menu", (255, 201, 88))
                    elif active_mgr.state == "victory":
                        ui.draw_overlay(screen, "VICTORY", f"You survived with {active_mgr.player.kills} eliminations.", (92, 232, 174))
                    elif active_mgr.state == "defeat":
                        ui.draw_overlay(screen, "ELIMINATED", f"Eliminations: {active_mgr.player.kills}", (244, 103, 91))

            pygame.display.flip()

            if controller.detector.camera_index != int(config["camera_index"]):
                controller.stop()
                controller = GestureController(
                    int(config["camera_index"]),
                    str(ROOT / str(config["hand_model_path"])),
                    float(config["gesture_dead_zone"]),
                    float(config["gesture_smoothing"]),
                    preset=str(config.get("preset", "Balanced")),
                )
                controller.start()
            controller.dead_zone = float(config["gesture_dead_zone"])

    finally:
        save_config(config)
        controller.stop()
        pygame.quit()
    return 0


def _init_practice_manager(size: tuple[int, int]) -> GameManager:
    mgr = GameManager(*size, bot_count=2)
    mgr.player.resources["wood"] = 999
    mgr.player.resources["stone"] = 999
    mgr.player.shield = 100
    mgr.storm.time_to_shrink = 9999.0
    return mgr


def _cycle_mode(config: dict[str, object]) -> None:
    modes = ("hybrid", "gesture", "keyboard")
    current = str(config["control_mode"])
    config["control_mode"] = modes[(modes.index(current) + 1) % len(modes)]


def _cycle_preset(config: dict[str, object], controller: GestureController, step: int) -> None:
    presets = ("Beginner", "Balanced", "Advanced")
    current = str(config.get("preset", "Balanced"))
    new_preset = presets[(presets.index(current) + step) % len(presets)]
    config["preset"] = new_preset
    controller.apply_preset(new_preset)
    config["gesture_dead_zone"] = controller.dead_zone
    config["gesture_smoothing"] = controller.smoothing
    print(f"[settings] Preset set to {new_preset}: dead_zone={controller.dead_zone}, smoothing={controller.smoothing}")


def _adjust_setting(config: dict[str, object], controller: GestureController, row: int, step: int) -> None:
    if row == 0:
        _cycle_mode(config) if step > 0 else config.update(
            control_mode={"hybrid": "keyboard", "keyboard": "gesture", "gesture": "hybrid"}[str(config["control_mode"])]
        )
    elif row == 1:
        _cycle_preset(config, controller, step)
    elif row == 2:
        config["camera_index"] = max(0, int(config["camera_index"]) + step)
    elif row == 3:
        config["show_camera_preview"] = not bool(config["show_camera_preview"])
    else:
        config["gesture_dead_zone"] = max(0.04, min(0.3, float(config["gesture_dead_zone"]) + step * 0.02))
        controller.dead_zone = float(config["gesture_dead_zone"])


def _draw_world(
    screen: pygame.Surface,
    manager: GameManager,
    ui: UI,
    controller: GestureController,
    config: dict[str, object],
    mode: str,
    gesture_input: GestureInput | None = None,
) -> None:
    camera = manager.camera.position
    manager.world.draw(screen, camera, screen.get_size())
    manager.storm.draw(screen, camera, screen.get_size())
    for item in manager.loot:
        item.draw(screen, camera)
    for structure in manager.structures:
        structure.draw(screen, camera)
    for enemy in manager.living_enemies:
        enemy.draw(screen, camera)
    for bullet in manager.bullets:
        bullet.draw(screen, camera)
    manager.player.draw(screen, camera)
    manager.particles.draw(screen, camera)

    # Draw gesture aim reticle if available
    if gesture_input and gesture_input.aim is not None and mode != "keyboard":
        aim_scr_x = int(gesture_input.aim[0] * screen.get_width())
        aim_scr_y = int(gesture_input.aim[1] * screen.get_height())
        reticle_col = (0, 255, 200) if not gesture_input.shoot else (255, 80, 80)
        pygame.draw.circle(screen, reticle_col, (aim_scr_x, aim_scr_y), 12, 2)
        pygame.draw.line(screen, reticle_col, (aim_scr_x - 16, aim_scr_y), (aim_scr_x - 4, aim_scr_y), 2)
        pygame.draw.line(screen, reticle_col, (aim_scr_x + 4, aim_scr_y), (aim_scr_x + 16, aim_scr_y), 2)
        pygame.draw.line(screen, reticle_col, (aim_scr_x, aim_scr_y - 16), (aim_scr_x, aim_scr_y - 4), 2)
        pygame.draw.line(screen, reticle_col, (aim_scr_x, aim_scr_y + 4), (aim_scr_x, aim_scr_y + 16), 2)

    confidence = gesture_input.confidence if gesture_input else controller.confidence
    action = gesture_input.action if gesture_input else controller.action
    lighting = gesture_input.lighting_quality if gesture_input else controller.lighting_quality
    distance = gesture_input.distance_status if gesture_input else controller.distance_status

    ui.draw_hud(
        screen,
        manager,
        controller.last_gesture,
        controller.status,
        mode,
        confidence=confidence,
        action=action,
        lighting=lighting,
        distance=distance,
    )

    if bool(config["show_camera_preview"]) and mode != "keyboard":
        ui.draw_camera_preview(
            screen,
            controller.preview,
            controller.detector.camera_available,
            gesture=controller.last_gesture,
            confidence=confidence,
        )


if __name__ == "__main__":
    raise SystemExit(main())
