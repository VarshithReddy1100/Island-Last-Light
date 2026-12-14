"""Collectible supplies and ammo caches dropped across the island."""

from __future__ import annotations

import math
import random

import pygame


class Loot:
    COLORS = {
        "ammo": (247, 193, 81),
        "health": (82, 222, 138),
        "shield": (70, 166, 255),
        "weapon": (218, 112, 255),
    }

    def __init__(
        self,
        position: pygame.Vector2 | tuple[float, float],
        kind: str = "ammo",
        amount: int = 30,
    ):
        self.position = pygame.Vector2(position)
        self.kind = kind
        self.amount = amount
        self.alive = True
        self.phase = random.random() * 6.28

    def update(self, dt: float) -> None:
        self.phase += dt * 3.0

    def collect(self, player: object) -> bool:
        if not self.alive or player.position.distance_to(self.position) > 36:
            return False

        if self.kind == "health":
            before = player.health
            player.health = min(player.max_health, player.health + self.amount)
            self.alive = player.health <= before
        elif self.kind == "shield":
            before = player.shield
            player.shield = min(player.max_shield, player.shield + self.amount)
            self.alive = player.shield <= before
        elif self.kind == "weapon":
            player.switch_weapon(self.amount)
            self.alive = False
        else:  # ammo cache
            active_type = player.weapon.spec.ammo_type
            refilled = False

            # Generously refill active weapon reserve
            current = player.reserve_ammo.get(active_type, 0)
            added = min(self.amount, 300 - current)
            if added > 0:
                player.reserve_ammo[active_type] = current + added
                refilled = True

            # Also refill a portion for all other weapon types on the island
            ammo_boosts = {"light": 32, "medium": 30, "shells": 14, "heavy": 8}
            for atype, default_boost in ammo_boosts.items():
                if atype != active_type:
                    c = player.reserve_ammo.get(atype, 0)
                    bonus = min(default_boost, 300 - c)
                    if bonus > 0:
                        player.reserve_ammo[atype] = c + bonus
                        refilled = True

            # If current weapon magazine was completely empty, auto-reload immediately!
            if player.weapon.ammo == 0 and not player.weapon.is_reloading:
                player.reload()

            self.alive = not refilled

        return not self.alive

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        point = self.position - camera
        # Don't draw if completely off-screen
        w, h = surface.get_size()
        if not (-40 <= point.x <= w + 40 and -40 <= point.y <= h + 40):
            return

        bob = 3.5 * math.sin(self.phase)
        y = round(point.y + bob)
        px = round(point.x)
        color = self.COLORS.get(self.kind, (247, 193, 81))

        if self.kind == "ammo":
            # Golden pulsing beacon circle so players easily spot ammo on the ground
            pulse_r = 13 + int(2.5 * math.sin(self.phase * 1.5))
            pygame.draw.circle(surface, (255, 215, 80), (px, y), pulse_r, 1)

            # Outer ammo crate box
            pygame.draw.rect(surface, (36, 42, 30), (px - 10, y - 9, 20, 18), border_radius=4)
            pygame.draw.rect(surface, color, (px - 9, y - 8, 18, 16), border_radius=3)
            # Inner ammo markings (cartridge icons)
            pygame.draw.line(surface, (30, 25, 10), (px - 4, y - 4), (px - 4, y + 4), 2)
            pygame.draw.line(surface, (30, 25, 10), (px, y - 4), (px, y + 4), 2)
            pygame.draw.line(surface, (30, 25, 10), (px + 4, y - 4), (px + 4, y + 4), 2)
        elif self.kind == "weapon":
            pygame.draw.circle(surface, (218, 112, 255), (px, y), 14, 1)
            pygame.draw.polygon(
                surface,
                color,
                ((px, y - 9), (px + 9, y), (px, y + 9), (px - 9, y)),
            )
        else:
            # Health / shield pack
            pygame.draw.rect(surface, (24, 35, 40), (px - 9, y - 9, 18, 18), border_radius=4)
            pygame.draw.rect(surface, color, (px - 6, y - 6, 12, 12), border_radius=3)
            # Cross icon for health
            if self.kind == "health":
                pygame.draw.line(surface, (255, 255, 255), (px, y - 4), (px, y + 4), 2)
                pygame.draw.line(surface, (255, 255, 255), (px - 4, y), (px + 4, y), 2)
