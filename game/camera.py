"""Smooth viewport tracking."""

from __future__ import annotations

import pygame


class Camera:
    def __init__(self, width: int, height: int, world_size: tuple[int, int]):
        self.viewport = pygame.Vector2(width, height)
        self.world_size = pygame.Vector2(world_size)
        self.position = pygame.Vector2()

    def follow(self, target: pygame.Vector2, dt: float) -> None:
        desired = target - self.viewport / 2
        desired.x = max(0.0, min(self.world_size.x - self.viewport.x, desired.x))
        desired.y = max(0.0, min(self.world_size.y - self.viewport.y, desired.y))
        self.position += (desired - self.position) * min(1.0, dt * 7.0)

    def world_to_screen(self, point: pygame.Vector2) -> pygame.Vector2:
        return point - self.position
