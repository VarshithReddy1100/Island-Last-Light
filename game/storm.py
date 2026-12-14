"""Time-based safe-zone phases and storm damage."""

from __future__ import annotations

import math

import pygame


class Storm:
    def __init__(self, world_size: tuple[int, int], phase_duration: float = 32.0):
        self.center = pygame.Vector2(world_size[0] / 2, world_size[1] / 2)
        self.radius = min(world_size) * 0.49
        self.phase_duration = phase_duration
        self.phase_time = 0.0
        self.phase = 0
        self.next_center = pygame.Vector2(world_size[0] * 0.52, world_size[1] * 0.48)
        self.next_radius = self.radius
        self.damage_per_second = 5.0
        self._choose_next(world_size)

    def _choose_next(self, world_size: tuple[int, int]) -> None:
        self.next_radius = max(90.0, self.radius * 0.72)
        max_offset = max(0.0, self.radius - self.next_radius) * 0.55
        angle = self.phase * 2.399
        offset = pygame.Vector2(math.cos(angle), math.sin(angle)) * max_offset
        self.next_center = self.center + offset
        self.next_center.x = max(self.next_radius, min(world_size[0] - self.next_radius, self.next_center.x))
        self.next_center.y = max(self.next_radius, min(world_size[1] - self.next_radius, self.next_center.y))

    @property
    def time_to_shrink(self) -> float:
        return max(0.0, self.phase_duration - self.phase_time)

    def update(self, dt: float, world_size: tuple[int, int]) -> None:
        self.phase_time += dt
        if self.phase_time < self.phase_duration:
            return
        self.phase_time -= self.phase_duration
        self.phase += 1
        self.center = self.next_center.copy()
        self.radius = self.next_radius
        self.damage_per_second = min(32.0, 5.0 + self.phase * 3.2)
        self.phase_duration = max(15.0, self.phase_duration * 0.88)
        self._choose_next(world_size)

    def contains(self, position: pygame.Vector2) -> bool:
        return self.center.distance_squared_to(position) <= self.radius * self.radius

    def damage_at(self, position: pygame.Vector2, dt: float) -> float:
        return 0.0 if self.contains(position) else self.damage_per_second * dt

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2, viewport: tuple[int, int]) -> None:
        c = self.center - camera
        center = (round(c.x), round(c.y))
        radius = round(self.radius)
        overlay = pygame.Surface(viewport, pygame.SRCALPHA)
        overlay.fill((113, 53, 164, 58))
        pygame.draw.circle(overlay, (0, 0, 0, 0), center, radius)
        surface.blit(overlay, (0, 0))
        pygame.draw.circle(surface, (197, 138, 255), center, radius, 3)
        target = self.next_center - camera
        pygame.draw.circle(surface, (210, 178, 255), (round(target.x), round(target.y)), round(self.next_radius), 1)
