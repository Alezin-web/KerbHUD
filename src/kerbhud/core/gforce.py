"""Círculo de atrito (G lateral x longitudinal), sem Qt e testável.

Guarda um rastro curto das últimas leituras e o pico de G da volta/da janela. Sem G no jogo (campos None) nada é
desenhado: nada é inventado.
"""
from __future__ import annotations

import math
from collections import deque
from typing import Optional

TRAIL_CHOICES = (0.0, 1.0, 2.0, 4.0)  # segundos de rastro
RANGE_CHOICES = (1.5, 2.0, 3.0, 4.0)  # G no raio externo do círculo
PEAK_HOLD_S = 6.0  # o pico de G fica marcado por esse tempo


def get_trail(options: dict) -> float:
    try:
        v = float(options.get("trail_s", 2.0))
    except (TypeError, ValueError):
        return 2.0
    return v if v in TRAIL_CHOICES else 2.0


def get_range(options: dict) -> float:
    try:
        v = float(options.get("g_range", 3.0))
    except (TypeError, ValueError):
        return 3.0
    return v if v in RANGE_CHOICES else 3.0


class GForceTrail:
    def __init__(self) -> None:
        self._pts: deque = deque()  # (t, lat, long)
        self._peak: Optional[tuple[float, float, float, float]] = None  # (t, lat, long, módulo)

    def reset(self) -> None:
        self._pts.clear()
        self._peak = None

    def update(self, lat: Optional[float], lon: Optional[float], now: float, keep_s: float = 4.0) -> None:
        if lat is None or lon is None or not (math.isfinite(lat) and math.isfinite(lon)):
            self.reset()
            return
        self._pts.append((now, lat, lon))
        while self._pts and now - self._pts[0][0] > keep_s:
            self._pts.popleft()
        mag = math.hypot(lat, lon)
        if self._peak is None or mag >= self._peak[3] or now - self._peak[0] > PEAK_HOLD_S:
            self._peak = (now, lat, lon, mag)

    def trail(self, now: float, seconds: float) -> list[tuple[float, float, float]]:
        """[(idade_s, lat, long)] do mais antigo ao mais novo, só dentro de `seconds`."""
        return [(now - t, la, lo) for t, la, lo in self._pts if now - t <= seconds]

    def peak(self, now: float) -> Optional[tuple[float, float, float]]:
        p = self._peak
        if p is None or now - p[0] > PEAK_HOLD_S:
            return None
        return p[1], p[2], p[3]
