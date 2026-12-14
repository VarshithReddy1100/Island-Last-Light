"""Lightweight projectile simulation shared by players and bots."""

from __future__ import annotations

from dataclasses import dataclass

import pygame


@dataclass
class Bullet:
    position: pygame.Vector2
    velocity: pygame.Vector2
    damage: float
    max_range: float
    owner: str
    radius: int = 4
    traveled: float = 0.0
    alive: bool = True

    def update(self, dt: float) -> None:
        step = self.velocity * dt
        self.position += step
        self.traveled += step.length()
        if self.traveled >= self.max_range:
            self.alive = False

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        point = self.position - camera
        pygame.draw.circle(surface, (255, 226, 130), (round(point.x), round(point.y)), self.radius)
