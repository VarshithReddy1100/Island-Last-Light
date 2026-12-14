import pygame

from game.storm import Storm


def test_storm_damages_outside_safe_zone_only():
    storm = Storm((1000, 1000), phase_duration=20)
    assert storm.damage_at(pygame.Vector2(500, 500), 2) == 0
    assert storm.damage_at(pygame.Vector2(0, 0), 2) > 0


def test_storm_shrinks_and_escalates():
    storm = Storm((1000, 1000), phase_duration=2)
    old_radius = storm.radius
    storm.update(2.1, (1000, 1000))
    assert storm.phase == 1
    assert storm.radius < old_radius
    assert storm.damage_per_second > 5


def test_storm_exposes_shrink_countdown():
    storm = Storm((1000, 1000), phase_duration=10)
    storm.update(3, (1000, 1000))
    assert storm.time_to_shrink == 7
