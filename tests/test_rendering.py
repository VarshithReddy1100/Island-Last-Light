import pygame

from game.game_manager import GameManager
from game.ui import UI


def test_world_storm_and_hud_render_to_offscreen_surface():
    pygame.font.init()
    surface = pygame.Surface((800, 600))
    manager = GameManager(800, 600, bot_count=2, seed=9)
    ui = UI()

    manager.world.draw(surface, manager.camera.position, surface.get_size())
    manager.storm.draw(surface, manager.camera.position, surface.get_size())
    manager.player.draw(surface, manager.camera.position)
    ui.draw_hud(surface, manager, "Open palm", "Camera unavailable", "hybrid")

    assert surface.get_at((400, 300)).a == 255
