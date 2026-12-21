"""Scene registry: `make(ctx, spec)` builds the scene for a plan entry."""

from . import library  # noqa: F401  (registers scene types)
from .base import REGISTRY, Scene


def make(ctx, spec: dict) -> Scene:
    cls = REGISTRY.get(spec.get("type", "statement"), REGISTRY["statement"])
    return cls(ctx, spec)


def catalog() -> dict[str, list[str]]:
    return {k: list(v.variants) for k, v in REGISTRY.items()}
