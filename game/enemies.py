"""Bots with lightweight roam, chase, and combat behavior."""

from __future__ import annotations

import math
import random

import pygame

from game.bullets import Bullet
from game.collision import move_circle
from game.settings import BOT_RADIUS, WORLD_SIZE


class Enemy:
    DIFFICULTIES = {
        "rookie": (52.0, 82.0, 10.0, 0.75),
        "scout": (72.0, 115.0, 13.0, 0.52),
        "veteran": (100.0, 145.0, 17.0, 0.34),
    }

    def __init__(self, position: pygame.Vector2 | tuple[float, float], difficulty: str = "scout"):
        self.position = pygame.Vector2(position)
        self.difficulty = difficulty if difficulty in self.DIFFICULTIES else "scout"
        self.health, self.speed, self.damage, self.fire_interval = self.DIFFICULTIES[self.difficulty]
        self.max_health = self.health
        self.radius = BOT_RADIUS
        self.alive = True
        self.direction = pygame.Vector2(1, 0)
        self.target = self.position.copy()
        self.roam_timer = random.uniform(0.2, 2.0)
        self.fire_timer = random.uniform(0.2, 1.0)
        self.flash = 0.0
        self.kills = 0
        self.facing = pygame.Vector2(-1, 0)
        self.stuck_time = 0.0
        self.evade_time = 0.0
        self.evade_direction = pygame.Vector2()

    def take_damage(self, amount: float) -> None:
        if not self.alive:
            return
        self.health -= amount
        self.flash = 0.15
        if self.health <= 0:
            self.alive = False

    def update(
        self,
        dt: float,
        player_position: pygame.Vector2,
        blockers: list[pygame.Rect],
        storm_center: pygame.Vector2,
        storm_radius: float,
    ) -> list[Bullet]:
        if not self.alive:
            return []
        self.flash = max(0.0, self.flash - dt)
        distance = self.position.distance_to(player_position)
        sees_player = distance < 560
        if sees_player:
            toward = player_position - self.position
            if distance > 0:
                self.facing = toward.normalize()
            direction = self.facing if distance > 175 else -self.facing
        else:
            self.roam_timer -= dt
            if self.position.distance_to(self.target) < 30 or self.roam_timer <= 0:
                self.roam_timer = random.uniform(1.0, 3.0)
                self.target = pygame.Vector2(
                    random.uniform(50, WORLD_SIZE[0] - 50),
                    random.uniform(50, WORLD_SIZE[1] - 50),
                )
            direction = self.target - self.position
            if direction.length_squared() > 0:
                direction = direction.normalize()
        if self.position.distance_to(storm_center) > storm_radius - 80:
            escape = storm_center - self.position
            if escape.length_squared() > 0:
                direction = escape.normalize()
        if self.evade_time > 0:
            direction = self.evade_direction
            self.evade_time = max(0.0, self.evade_time - dt)
        if direction.length_squared() > 0:
            previous = self.position.copy()
            self.position = move_circle(self.position, direction * self.speed * dt, self.radius, blockers)
            if self.position.distance_squared_to(previous) < max(0.01, (self.speed * dt * 0.08) ** 2):
                self.stuck_time += dt
                if self.stuck_time >= 0.55:
                    self.evade_direction = direction.rotate(random.choice((-90, 90)))
                    self.evade_time = 0.55
                    self.stuck_time = 0.0
            else:
                self.stuck_time = 0.0
        self.position.x = max(self.radius, min(WORLD_SIZE[0] - self.radius, self.position.x))
        self.position.y = max(self.radius, min(WORLD_SIZE[1] - self.radius, self.position.y))
        self.fire_timer -= dt
        if sees_player and distance < 460 and self.fire_timer <= 0:
            self.fire_timer = self.fire_interval
            aim = player_position - self.position
            spread = random.uniform(-0.09, 0.09) * (1.7 if self.difficulty == "rookie" else 1.0)
            angle = math.atan2(aim.y, aim.x) + spread
            velocity = pygame.Vector2(math.cos(angle), math.sin(angle)) * 500
            return [Bullet(self.position.copy(), velocity, self.damage, 520, "enemy")]
        return []

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        point = self.position - camera
        center = (round(point.x), round(point.y))
        color = (255, 255, 245) if self.flash else (229, 94, 82)
        pygame.draw.circle(surface, (37, 31, 35), center, self.radius + 3)
        pygame.draw.circle(surface, color, center, self.radius)
        bar_width = 34
        rect = pygame.Rect(center[0] - bar_width // 2, center[1] - 25, bar_width, 4)
        pygame.draw.rect(surface, (47, 42, 43), rect)
        pygame.draw.rect(surface, (108, 225, 133), (rect.x, rect.y, round(rect.width * max(0, self.health / self.max_health)), 4))
