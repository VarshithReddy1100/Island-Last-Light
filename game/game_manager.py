"""Owns and updates one battle royale match."""

from __future__ import annotations

import random

import pygame

from game.building import Structure, build_wall, harvest_nearest
from game.bullets import Bullet
from game.camera import Camera
from game.enemies import Enemy
from game.loot import Loot
from game.particles import ParticleSystem
from game.player import Player
from game.settings import WORLD_SIZE
from game.storm import Storm
from game.world import World


class GameManager:
    def __init__(
        self,
        width: int = 1280,
        height: int = 720,
        bot_count: int = 12,
        seed: int | None = None,
    ):
        self.rng = random.Random(seed)
        self.world = World(seed)
        self.player = Player((WORLD_SIZE[0] / 2, WORLD_SIZE[1] / 2))
        self.enemies: list[Enemy] = []
        difficulties = ("rookie", "scout", "veteran")
        for index in range(bot_count):
            position = self._spawn_position(min_distance=390)
            self.enemies.append(Enemy(position, difficulties[index % len(difficulties)]))
        self.structures: list[Structure] = []
        # Abundant loot and ammo crates distributed in multiple places across the island
        initial_loot = []
        for _ in range(24):
            initial_loot.append(Loot(self._spawn_position(120), "ammo", self.rng.randint(24, 40)))
        for _ in range(8):
            initial_loot.append(Loot(self._spawn_position(120), "health", 25))
        for _ in range(8):
            initial_loot.append(Loot(self._spawn_position(120), "shield", 25))
        for w_idx in (1, 2, 3):
            initial_loot.append(Loot(self._spawn_position(150), "weapon", w_idx))
        self.loot = initial_loot

        self.bullets: list[Bullet] = []
        self.storm = Storm(WORLD_SIZE)
        self.camera = Camera(width, height, WORLD_SIZE)
        self.camera.follow(self.player.position, 1.0)
        self.particles = ParticleSystem()
        self.elapsed = 0.0
        self.harvest_cooldown = 0.0
        self.loot_replenish_timer = 20.0
        self.state = "playing"
        self.last_message = ""

    def _spawn_position(self, min_distance: float = 0.0) -> pygame.Vector2:
        for _ in range(100):
            candidate = pygame.Vector2(
                self.rng.randint(70, WORLD_SIZE[0] - 70),
                self.rng.randint(70, WORLD_SIZE[1] - 70),
            )
            if candidate.distance_to((WORLD_SIZE[0] / 2, WORLD_SIZE[1] / 2)) >= min_distance:
                if not any(rect.collidepoint(candidate) for rect in self.world.obstacles):
                    return candidate
        return pygame.Vector2(WORLD_SIZE[0] * 0.72, WORLD_SIZE[1] * 0.72)

    @property
    def living_enemies(self) -> list[Enemy]:
        return [enemy for enemy in self.enemies if enemy.alive]

    @property
    def enemies_remaining(self) -> int:
        return len(self.living_enemies)

    @property
    def blockers(self) -> list[pygame.Rect]:
        return self.world.obstacles + [structure.rect for structure in self.structures if structure.alive]

    def update(
        self,
        dt: float,
        movement: pygame.Vector2 | tuple[float, float] = (0, 0),
        aim: pygame.Vector2 | tuple[float, float] | None = None,
        shooting: bool = False,
        reload_weapon: bool = False,
        build: bool = False,
        harvest: bool = False,
    ) -> None:
        if self.state != "playing":
            return
        dt = min(max(dt, 0.0), 0.05)
        self.elapsed += dt
        self.storm.update(dt, WORLD_SIZE)
        blockers = self.blockers
        self.player.update(dt, pygame.Vector2(movement), blockers)
        self.camera.follow(self.player.position, dt)
        if aim is not None:
            self.player.aim_at(pygame.Vector2(aim))
        if shooting and aim is not None:
            self.bullets.extend(self.player.shoot(pygame.Vector2(aim), self.rng))
        if reload_weapon:
            self.player.reload()
        if build:
            self.build_cover()
        self.harvest_cooldown = max(0.0, self.harvest_cooldown - dt)
        if harvest and self.harvest_cooldown <= 0:
            harvest_nearest(self.player.position, self.world.resource_nodes, self.player.resources)
            self.harvest_cooldown = 0.45
        for enemy in self.living_enemies:
            self.bullets.extend(
                enemy.update(dt, self.player.position, self.blockers, self.storm.center, self.storm.radius)
            )
            damage = self.storm.damage_at(enemy.position, dt)
            if damage > 0:
                enemy.take_damage(damage)
        if len(self.bullets) > 300:
            self.bullets = self.bullets[-300:]
        self.player.take_damage(self.storm.damage_at(self.player.position, dt))
        self._update_bullets(dt)
        # Periodic loot replenishment: replenish ammo caches across the safe zone
        self.loot_replenish_timer -= dt
        if self.loot_replenish_timer <= 0.0:
            self.loot_replenish_timer = 22.0
            ammo_count = sum(1 for item in self.loot if item.alive and item.kind == "ammo")
            if ammo_count < 18:
                for _ in range(6):
                    offset = pygame.Vector2(
                        self.rng.uniform(-self.storm.radius * 0.7, self.storm.radius * 0.7),
                        self.rng.uniform(-self.storm.radius * 0.7, self.storm.radius * 0.7),
                    )
                    pos = self.storm.center + offset
                    pos.x = max(80.0, min(WORLD_SIZE[0] - 80.0, pos.x))
                    pos.y = max(80.0, min(WORLD_SIZE[1] - 80.0, pos.y))
                    self.loot.append(Loot(pos, "ammo", self.rng.randint(28, 45)))

        for item in self.loot:
            item.update(dt)
            if item.alive and item.collect(self.player):
                if item.kind == "ammo":
                    self.last_message = "AMMO REFILLED!"
                elif item.kind in {"health", "shield"}:
                    self.last_message = f"{item.kind.upper()} RECOVERED!"

        active_type = self.player.weapon.spec.ammo_type
        if self.player.weapon.ammo == 0 and self.player.reserve_ammo.get(active_type, 0) == 0:
            if not self.last_message or "REFILLED" not in self.last_message:
                self.last_message = "OUT OF AMMO! Refill by collecting ammo crates on the ground!"

        self.loot = [item for item in self.loot if item.alive]
        self.structures = [structure for structure in self.structures if structure.alive]
        self.particles.update(dt)
        if not self.player.alive:
            self.state = "defeat"
        elif not self.living_enemies:
            self.state = "victory"

    def build_cover(self) -> bool:
        target = self.player.position + self.player.facing * 52
        structure = build_wall(target, self.player.resources, self.blockers)
        if structure is None:
            self.last_message = "Need 10 wood or clear space"
            return False
        self.structures.append(structure)
        self.last_message = "Wall built"
        return True

    def _update_bullets(self, dt: float) -> None:
        for bullet in self.bullets:
            bullet.update(dt)
            if not bullet.alive:
                continue
            if any(rect.collidepoint(bullet.position.x, bullet.position.y) for rect in self.world.obstacles):
                bullet.alive = False
                continue
            hit_structure = next(
                (structure for structure in self.structures if structure.alive and structure.rect.collidepoint(bullet.position.x, bullet.position.y)),
                None,
            )
            if hit_structure is not None:
                hit_structure.take_damage(bullet.damage)
                bullet.alive = False
                self.particles.burst(bullet.position, (199, 157, 105), 3)
                continue
            if bullet.owner == "player":
                for enemy in self.living_enemies:
                    if enemy.position.distance_squared_to(bullet.position) <= (enemy.radius + bullet.radius) ** 2:
                        enemy.take_damage(bullet.damage)
                        bullet.alive = False
                        self.particles.burst(bullet.position, (239, 103, 87), 5)
                        if not enemy.alive:
                            self.player.kills += 1
                            self.loot.append(Loot(enemy.position, "ammo", 36))
                            self.loot.append(Loot(enemy.position + pygame.Vector2(self.rng.uniform(-18, 18), self.rng.uniform(-18, 18)), self.rng.choice(("ammo", "shield", "health")), 25))
                        break
            elif self.player.position.distance_squared_to(bullet.position) <= (self.player.radius + bullet.radius) ** 2:
                self.player.take_damage(bullet.damage)
                bullet.alive = False
                self.particles.burst(bullet.position, (255, 206, 93), 6)
        self.bullets = [bullet for bullet in self.bullets if bullet.alive]
