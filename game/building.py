"""Harvestable resources and destructible player-built cover."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from game.settings import STRUCTURE_COST


@dataclass
class Structure:
    rect: pygame.Rect
    health: float = 120.0
    material: str = "wood"
    alive: bool = True

    def take_damage(self, damage: float) -> None:
        self.health -= max(0.0, damage)
        if self.health <= 0:
            self.alive = False

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        rect = self.rect.move(-round(camera.x), -round(camera.y))
        pygame.draw.rect(surface, (142, 104, 67), rect, border_radius=4)
        pygame.draw.rect(surface, (211, 170, 114), rect, 2, border_radius=4)
        pygame.draw.line(surface, (105, 78, 51), rect.topleft, rect.bottomright, 2)
        pygame.draw.line(surface, (105, 78, 51), rect.topright, rect.bottomleft, 2)


def build_wall(position: pygame.Vector2, resources: dict[str, int], blockers: list[pygame.Rect]) -> Structure | None:
    cost = STRUCTURE_COST["wood"]
    if resources.get("wood", 0) < cost:
        return None
    rect = pygame.Rect(round(position.x - 26), round(position.y - 9), 52, 18)
    if any(rect.colliderect(other.inflate(6, 6)) for other in blockers):
        return None
    resources["wood"] -= cost
    return Structure(rect)


def harvest_nearest(
    position: pygame.Vector2,
    nodes: list[dict[str, object]],
    resources: dict[str, int],
    reach: float = 78.0,
) -> bool:
    candidates = [
        node for node in nodes
        if node["amount"] > 0 and pygame.Vector2(node["position"]).distance_to(position) <= reach
    ]
    if not candidates:
        return False
    node = min(candidates, key=lambda item: pygame.Vector2(item["position"]).distance_squared_to(position))
    amount = min(12, int(node["amount"]))
    node["amount"] = int(node["amount"]) - amount
    kind = str(node["kind"])
    resources[kind] = min(999, resources.get(kind, 0) + amount)
    return amount > 0
