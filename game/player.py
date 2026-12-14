"""Player movement, combat, and survivability."""

from __future__ import annotations

import math
import random

import pygame

from game.bullets import Bullet
from game.collision import move_circle
from game.settings import PLAYER_RADIUS, RESOURCE_CAPACITY, WORLD_SIZE
from game.weapons import WEAPON_SPECS, Weapon


class Player:
    def __init__(self, position: pygame.Vector2 | tuple[float, float]):
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2()
        self.radius = PLAYER_RADIUS
        self.speed = 250.0
        self.health = 100.0
        self.shield = 50.0
        self.max_health = 100.0
        self.max_shield = 100.0
        self.weapons = [Weapon(spec) for spec in WEAPON_SPECS]
        self.weapon_index = 0
        self.reserve_ammo = {"light": 72, "medium": 120, "shells": 32, "heavy": 20}
        self.resources = {"wood": 40, "stone": 0, "metal": 0}
        self.facing = pygame.Vector2(1, 0)
        self.invulnerability = 0.0
        self.hit_flash = 0.0
        self.animation_time = 0.0
        self.alive = True
        self.kills = 0

    @property
    def weapon(self) -> Weapon:
        return self.weapons[self.weapon_index]

    def update(self, dt: float, direction: pygame.Vector2, blockers: list[pygame.Rect]) -> None:
        self.animation_time += dt
        self.invulnerability = max(0.0, self.invulnerability - dt)
        self.hit_flash = max(0.0, self.hit_flash - dt)
        for weapon in self.weapons:
            was_reloading = weapon.is_reloading
            weapon.update(dt)
            if was_reloading and not weapon.is_reloading:
                ammo_type = weapon.spec.ammo_type
                needed = weapon.spec.magazine - weapon.ammo
                amount = min(needed, self.reserve_ammo.get(ammo_type, 0))
                weapon.ammo += amount
                self.reserve_ammo[ammo_type] -= amount
        move = pygame.Vector2(direction)
        if move.length_squared() > 1:
            move = move.normalize()
        self.velocity = move * self.speed
        self.position = move_circle(self.position, self.velocity * dt, self.radius, blockers)
        self.position.x = max(self.radius, min(WORLD_SIZE[0] - self.radius, self.position.x))
        self.position.y = max(self.radius, min(WORLD_SIZE[1] - self.radius, self.position.y))

    def aim_at(self, target: pygame.Vector2) -> None:
        direction = pygame.Vector2(target) - self.position
        if direction.length_squared() > 1:
            self.facing = direction.normalize()

    def shoot(self, target: pygame.Vector2, rng: random.Random | None = None) -> list[Bullet]:
        if not self.weapon.fire():
            if self.weapon.ammo == 0 and not self.weapon.is_reloading:
                self.reload()
            return []
        randomizer = rng or random
        aim = pygame.Vector2(target) - self.position
        if aim.length_squared() == 0:
            aim = self.facing.copy()
        base_angle = math.atan2(aim.y, aim.x)
        spec = self.weapon.spec
        result = []
        for _ in range(spec.pellets):
            angle = base_angle + randomizer.uniform(-spec.spread, spec.spread)
            velocity = pygame.Vector2(math.cos(angle), math.sin(angle)) * spec.projectile_speed
            result.append(Bullet(self.position.copy(), velocity, spec.damage, spec.range, "player"))
        self.aim_at(target)
        if self.weapon.ammo == 0 and not self.weapon.is_reloading:
            self.reload()
        return result

    def switch_weapon(self, index: int | None = None) -> None:
        self.weapon_index = (self.weapon_index + 1) % len(self.weapons) if index is None else index % len(self.weapons)

    def reload(self) -> bool:
        weapon = self.weapon
        ammo_type = weapon.spec.ammo_type
        if self.reserve_ammo.get(ammo_type, 0) <= 0 or weapon.ammo == weapon.spec.magazine:
            return False
        return weapon.reload()

    def complete_reload(self) -> None:
        weapon = self.weapon
        if not weapon.is_reloading:
            return
        ammo_type = weapon.spec.ammo_type
        needed = weapon.spec.magazine - weapon.ammo
        amount = min(needed, self.reserve_ammo.get(ammo_type, 0))
        weapon.ammo += amount
        self.reserve_ammo[ammo_type] -= amount
        weapon.reload_remaining = 0

    def take_damage(self, amount: float) -> None:
        if not self.alive or self.invulnerability > 0:
            return
        remaining = max(0.0, amount)
        absorbed = min(self.shield, remaining)
        self.shield -= absorbed
        self.health = max(0.0, self.health - (remaining - absorbed))
        self.hit_flash = 0.18
        self.invulnerability = 0.22
        if self.health <= 0:
            self.alive = False

    def add_resource(self, kind: str, amount: int) -> None:
        if kind in self.resources:
            self.resources[kind] = min(RESOURCE_CAPACITY, self.resources[kind] + amount)

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        point = self.position - camera
        bob = 2.0 * math.sin(self.animation_time * 12.0) if self.velocity.length_squared() else 0.0
        point.y += bob
        color = (255, 255, 255) if self.hit_flash else (56, 209, 157)
        center = (round(point.x), round(point.y))
        pygame.draw.circle(surface, (13, 30, 37), center, self.radius + 3)
        pygame.draw.circle(surface, color, center, self.radius)
        end = point + self.facing * 27
        pygame.draw.line(surface, (255, 222, 133), center, (round(end.x), round(end.y)), 5)
        pygame.draw.circle(surface, (17, 47, 49), (round(point.x - 4), round(point.y - 3)), 2)
