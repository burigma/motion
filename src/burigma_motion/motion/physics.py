"""Physical motion for type and objects: gravity drops with bounces, squash & stretch, impulses.

Analytic (closed form) so any frame can be evaluated independently.
"""

from __future__ import annotations

import math


def drop(t: float, t0: float, height: float, g: float = 5200.0, restitution: float = 0.42, bounces: int = 4):
    """Fall from `height` px above the floor starting at t0, then bounce.

    Returns (lift, velocity, impact_time) — lift ≥ 0 is the distance above the floor, velocity is
    signed (+ down), impact_time is the most recent floor contact (or None)."""
    if t < t0:
        return height, 0.0, None
    dt = t - t0
    t_hit = math.sqrt(2 * height / g)
    if dt < t_hit:
        return height - 0.5 * g * dt * dt, g * dt, None
    v = g * t_hit * restitution
    start = t0 + t_hit
    last = start
    for _ in range(bounces):
        dur = 2 * v / g
        if t < start + dur:
            u = t - start
            return max(0.0, v * u - 0.5 * g * u * u), -v + g * u, last
        start += dur
        last = start
        v *= restitution
    return 0.0, 0.0, last


def squash(velocity: float, impact_age: float | None, k_stretch: float = 0.00011, k_squash: float = 0.32,
           freq: float = 3.2, decay: float = 9.0, impact_speed: float = 1.0):
    """(sx, sy) for a body: stretched along fast vertical motion, squashed (then wobbling) after an impact.
    Volume is roughly preserved (sx ≈ 1/sy)."""
    sy = 1.0 + min(0.35, abs(velocity) * k_stretch)
    if impact_age is not None and impact_age >= 0:
        w = math.exp(-decay * impact_age) * math.cos(2 * math.pi * freq * impact_age)
        sy *= 1.0 - k_squash * impact_speed * w
    sy = max(0.35, sy)
    return 1.0 / math.sqrt(sy), sy


def impulse(t: float, t_hit: float, amount: float = 1.0, freq: float = 2.6, decay: float = 6.5) -> float:
    """Displacement after a hit: jumps to `amount`, rings back to 0 (springy collision response)."""
    if t < t_hit:
        return 0.0
    x = t - t_hit
    return amount * math.exp(-decay * x) * math.sin(2 * math.pi * freq * x + math.pi / 2) if x > 0 else amount


def ballistic(t: float, t0: float, x0: float, y0: float, vx: float, vy: float, g: float = 3000.0):
    """Projectile position (x, y) at time t (y down)."""
    u = max(0.0, t - t0)
    return x0 + vx * u, y0 + vy * u + 0.5 * g * u * u
