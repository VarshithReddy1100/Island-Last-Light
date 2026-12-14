"""Weapon definitions and magazine/reload state."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WeaponSpec:
    name: str
    damage: float
    fire_rate: float
    magazine: int
    reload_time: float
    projectile_speed: float
    range: float
    spread: float
    pellets: int = 1
    ammo_type: str = "light"


WEAPON_SPECS = (
    WeaponSpec("ASSAULT RIFLE", 18, 0.12, 30, 1.65, 720, 760, 0.045, ammo_type="medium"),
    WeaponSpec("TACTICAL SHOTGUN", 11, 0.72, 8, 1.8, 520, 390, 0.22, pellets=7, ammo_type="shells"),
    WeaponSpec("SCOUT SNIPER", 72, 1.15, 5, 2.1, 1050, 1120, 0.008, ammo_type="heavy"),
    WeaponSpec("SIDEARM", 24, 0.28, 12, 1.25, 660, 540, 0.03, ammo_type="light"),
)


class Weapon:
    """Mutable state for an immutable weapon specification."""

    def __init__(self, spec: WeaponSpec):
        self.spec = spec
        self.ammo = spec.magazine
        self.cooldown = 0.0
        self.reload_remaining = 0.0

    @property
    def is_reloading(self) -> bool:
        return self.reload_remaining > 0

    def update(self, dt: float) -> None:
        self.cooldown = max(0.0, self.cooldown - dt)
        if self.reload_remaining > 0:
            self.reload_remaining = max(0.0, self.reload_remaining - dt)

    def can_fire(self) -> bool:
        return self.ammo > 0 and self.cooldown <= 0 and not self.is_reloading

    def fire(self) -> bool:
        if not self.can_fire():
            return False
        self.ammo -= 1
        self.cooldown = self.spec.fire_rate
        return True

    def reload(self) -> bool:
        if self.is_reloading or self.ammo == self.spec.magazine:
            return False
        self.reload_remaining = self.spec.reload_time
        return True
