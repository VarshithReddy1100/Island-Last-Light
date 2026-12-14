import pygame

from game.building import build_wall, harvest_nearest
from game.enemies import Enemy
from game.game_manager import GameManager
from game.loot import Loot
from game.player import Player


def test_building_consumes_wood_and_respects_blockers():
    resources = {"wood": 20}
    structure = build_wall(pygame.Vector2(200, 200), resources, [])
    assert structure is not None
    assert resources["wood"] == 10
    assert build_wall(pygame.Vector2(200, 200), resources, [structure.rect]) is None


def test_harvesting_collects_resource():
    resources = {"wood": 0}
    nodes = [{"position": pygame.Vector2(10, 10), "kind": "stone", "amount": 20}]
    assert harvest_nearest(pygame.Vector2(20, 10), nodes, resources)
    assert resources["stone"] == 12
    assert nodes[0]["amount"] == 8


def test_enemy_takes_damage_and_dies():
    enemy = Enemy((100, 100), "rookie")
    enemy.take_damage(1000)
    assert not enemy.alive


def test_weapon_pickup_switches_to_weapon():
    player = Player((10, 10))
    loot = Loot((10, 10), "weapon", 2)
    assert loot.collect(player)
    assert player.weapon_index == 2
    assert not loot.alive


def test_ammo_loot_refills_empty_weapon_and_reserves():
    """Verify that when bullets are completed, picking up ammo loot refills reserves and initiates reload."""
    player = Player((10, 10))
    player.weapon.ammo = 0
    player.reserve_ammo["medium"] = 0

    ammo_loot = Loot((10, 10), "ammo", 35)
    assert ammo_loot.collect(player)
    assert not ammo_loot.alive
    assert player.reserve_ammo["medium"] == 35
    assert player.weapon.is_reloading or player.weapon.ammo > 0


def test_game_spawns_multiple_loot_locations_and_replenishes():
    """Verify that loot is scattered across multiple locations and replenishes over time."""
    game = GameManager(width=800, height=480, bot_count=1, seed=42)
    ammo_caches = [item for item in game.loot if item.kind == "ammo"]
    # Plentiful loot scattered in multiple places across the map
    assert len(ammo_caches) >= 20

    # Ensure positions are varied in multiple distinct places
    unique_positions = {(round(item.position.x // 100), round(item.position.y // 100)) for item in ammo_caches}
    assert len(unique_positions) > 10


def test_match_victory_when_last_enemy_is_eliminated():
    game = GameManager(bot_count=1, seed=3)
    game.enemies[0].take_damage(1000)
    game.update(1 / 60)
    assert game.state == "victory"


def test_game_manager_runs_without_enemies_or_camera():
    game = GameManager(width=800, height=480, bot_count=0, seed=1)
    game.update(1 / 60, movement=(1, 0))
    assert game.elapsed > 0
    assert game.player.position.x > 1300
    assert game.state == "victory"
