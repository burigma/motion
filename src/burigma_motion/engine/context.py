"""Per-render context shared by scenes and components."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..brand import tones as brand_tones
from ..formats import Layout
from .fonts import Fonts


@dataclass
class Ctx:
    L: Layout
    brand: dict
    lang: str = "en"
    fps: int = 30
    style: dict = field(default_factory=dict)
    seed: int = 0
    envelope: np.ndarray | None = None   # voice loudness 0..1 sampled at env_rate, in video time
    env_rate: float = 100.0
    enable_3d: bool = True
    mascot: bool = True                  # project switch (visual.mascot); the brand can also disable it

    def __post_init__(self):
        self.fonts = Fonts(self.brand.get("fonts"))
        self.tones = brand_tones(self.brand)

    def tone(self, name: str) -> dict:
        return self.tones.get(name, self.tones["dark"])

    def voice(self, t: float) -> float:
        """Smoothed voice level at video time t (0 when silent). Drives lip sync and audio-reactive accents."""
        e = self.envelope
        if e is None or len(e) == 0:
            return 0.0
        i = t * self.env_rate
        if i < 0 or i >= len(e) - 1:
            return 0.0
        i0 = int(i)
        k = i - i0
        return float(e[i0] * (1 - k) + e[i0 + 1] * k)

    @property
    def u(self) -> float:
        return self.L.u
