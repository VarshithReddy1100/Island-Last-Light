"""Procedurally dressed island, resource nodes, and collision geometry."""

from __future__ import annotations

import random

import pygame

from game.settings import WORLD_SIZE


class World:
    def __init__(self, seed: int | None = None):
        rng = random.Random(seed)
        self.size = WORLD_SIZE
        self.obstacles: list[pygame.Rect] = []
        self.trees: list[tuple[pygame.Vector2, int]] = []
        self.rocks: list[tuple[pygame.Vector2, int]] = []
        self.buildings: list[pygame.Rect] = []
        self.resource_nodes: list[dict[str, object]] = []
        for _ in range(72):
            position = pygame.Vector2(rng.randint(80, self.size[0] - 80), rng.randint(80, self.size[1] - 80))
            if position.distance_to((self.size[0] / 2, self.size[1] / 2)) < 100:
                continue
            radius = rng.randint(16, 25)
            self.trees.append((position, radius))
            self.obstacles.append(pygame.Rect(round(position.x - radius * 0.45), round(position.y - radius * 0.2), round(radius * 0.9), round(radius * 1.4)))
            self.resource_nodes.append({"position": position, "kind": "wood", "amount": 36})
        for _ in range(32):
            position = pygame.Vector2(rng.randint(100, self.size[0] - 100), rng.randint(100, self.size[1] - 100))
            radius = rng.randint(15, 23)
            self.rocks.append((position, radius))
            self.obstacles.append(pygame.Rect(round(position.x - radius), round(position.y - radius * 0.6), radius * 2, round(radius * 1.2)))
            resource = "metal" if len(self.rocks) % 5 == 0 else "stone"
            self.resource_nodes.append({"position": position, "kind": resource, "amount": 48})
        for _ in range(9):
            rect = pygame.Rect(rng.randint(100, self.size[0] - 220), rng.randint(100, self.size[1] - 180), rng.randint(100, 160), rng.randint(72, 115))
            self.buildings.append(rect)
            self.obstacles.append(rect)
        self.grass = [
            (rng.randrange(self.size[0]), rng.randrange(self.size[1]), rng.choice([(68, 139, 102), (73, 145, 105), (80, 151, 110)]))
            for _ in range(1150)
        ]

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2, viewport: tuple[int, int]) -> None:
        surface.fill((69, 137, 96))
        for x, y, color in self.grass:
            sx, sy = x - camera.x, y - camera.y
            if 0 <= sx < viewport[0] and 0 <= sy < viewport[1]:
                surface.set_at((int(sx), int(sy)), color)
        bounds = pygame.Rect(-round(camera.x), -round(camera.y), *self.size)
        pygame.draw.rect(surface, (48, 96, 82), bounds, 7)
        for rect in self.buildings:
            screen = rect.move(-round(camera.x), -round(camera.y))
            pygame.draw.rect(surface, (135, 120, 99), screen, border_radius=5)
            pygame.draw.rect(surface, (201, 188, 156), screen, 3, border_radius=5)
            pygame.draw.rect(surface, (91, 77, 65), screen.inflate(-30, -24), border_radius=3)
        for position, radius in self.trees:
            p = position - camera
            if -40 < p.x < viewport[0] + 40 and -40 < p.y < viewport[1] + 40:
                pygame.draw.ellipse(surface, (53, 89, 62), (round(p.x - radius), round(p.y - radius * 0.5), radius * 2, radius))
                pygame.draw.circle(surface, (42, 113, 75), (round(p.x), round(p.y - radius * 0.25)), radius)
                pygame.draw.circle(surface, (73, 145, 90), (round(p.x - 5), round(p.y - radius * 0.6)), round(radius * 0.58))
        for position, radius in self.rocks:
            p = position - camera
            pygame.draw.ellipse(surface, (110, 125, 124), (round(p.x - radius), round(p.y - radius * 0.6), radius * 2, round(radius * 1.2)))
            pygame.draw.ellipse(surface, (151, 161, 154), (round(p.x - radius * 0.5), round(p.y - radius * 0.5), radius, round(radius * 0.55)))
