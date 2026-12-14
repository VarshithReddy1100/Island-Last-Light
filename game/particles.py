"""Bounded cosmetic particles."""

from __future__ import annotations

import random

import pygame


class Particle:
    def __init__(self, position: pygame.Vector2, color: tuple[int, int, int], velocity: pygame.Vector2):
        self.position = position.copy()
        self.color = color
        self.velocity = velocity
        self.life = 0.35


class ParticleSystem:
    def __init__(self, limit: int = 180):
        self.limit = limit
        self.particles: list[Particle] = []

    def burst(self, position: pygame.Vector2, color: tuple[int, int, int], count: int = 8) -> None:
        for _ in range(min(count, max(0, self.limit - len(self.particles)))):
            angle = random.random() * 6.283
            speed = random.uniform(35, 155)
            velocity = pygame.Vector2(speed, 0).rotate_rad(angle)
            self.particles.append(Particle(position, color, velocity))

    def update(self, dt: float) -> None:
        for particle in self.particles:
            particle.life -= dt
            particle.position += particle.velocity * dt
            particle.velocity *= max(0.0, 1.0 - dt * 3)
        self.particles = [particle for particle in self.particles if particle.life > 0]

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        for particle in self.particles:
            point = particle.position - camera
            pygame.draw.circle(surface, particle.color, (round(point.x), round(point.y)), max(1, round(4 * particle.life / 0.35)))
