import pygame

from game.player import Player


def test_player_moves_smoothly_with_delta_time():
    player = Player((100, 100))
    player.update(0.5, pygame.Vector2(1, 0), [])
    assert player.position.x == 225
    assert player.position.y == 100


def test_damage_consumes_shield_before_health():
    player = Player((100, 100))
    player.take_damage(35)
    assert player.shield == 15
    assert player.health == 100


def test_player_dies_when_health_is_depleted():
    player = Player((100, 100))
    player.shield = 0
    player.take_damage(120)
    assert player.health == 0
    assert not player.alive
