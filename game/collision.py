"""Small geometry helpers used by actors and structures."""

from __future__ import annotations

import pygame


def circle_rect_collision(center: pygame.Vector2, radius: float, rect: pygame.Rect) -> bool:
    nearest_x = max(rect.left, min(center.x, rect.right))
    nearest_y = max(rect.top, min(center.y, rect.bottom))
    dx, dy = center.x - nearest_x, center.y - nearest_y
    return dx * dx + dy * dy < radius * radius


def move_circle(
    position: pygame.Vector2,
    movement: pygame.Vector2,
    radius: float,
    blockers: list[pygame.Rect],
) -> pygame.Vector2:
    """Resolve each axis separately so actors slide along obstacles."""
    result = position.copy()
    result.x += movement.x
    for rect in blockers:
        if circle_rect_collision(result, radius, rect):
            result.x = position.x
            break
    result.y += movement.y
    for rect in blockers:
        if circle_rect_collision(result, radius, rect):
            result.y = position.y
            break
    return result
