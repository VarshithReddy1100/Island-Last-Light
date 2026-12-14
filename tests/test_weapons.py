import pygame

from game.player import Player
from game.weapons import Weapon, WEAPON_SPECS


def test_weapon_stats_and_fire_rate():
    weapon = Weapon(WEAPON_SPECS[0])
    assert weapon.spec.damage > 0
    assert weapon.fire()
    assert weapon.ammo == WEAPON_SPECS[0].magazine - 1
    assert not weapon.fire()


def test_player_shoots_and_reloads_from_reserve():
    player = Player((50, 50))
    bullets = player.shoot(pygame.Vector2(250, 50))
    assert len(bullets) == 1
    assert player.weapon.ammo == 29
    assert player.reload()
    player.update(player.weapon.spec.reload_time + 0.01, (0, 0), [])
    assert player.weapon.ammo == 30
    assert player.reserve_ammo["medium"] == 119


def test_auto_reload_when_magazine_is_exhausted():
    player = Player((50, 50))
    player.weapon.ammo = 1
    player.shoot(pygame.Vector2(250, 50))
    assert player.weapon.ammo == 0
    assert player.weapon.is_reloading


def test_weapon_profiles_are_distinct():
    assert len({spec.damage for spec in WEAPON_SPECS}) == 4
    assert WEAPON_SPECS[1].pellets > 1
    assert WEAPON_SPECS[2].range > WEAPON_SPECS[0].range
