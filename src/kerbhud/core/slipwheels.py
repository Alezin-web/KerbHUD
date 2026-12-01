"""Slip angle de CADA roda (sem Qt, testável) para o módulo SLIP ANGLE. Só o LMU informa as velocidades do contato.

Estimativa: ângulo = atan(velocidade lateral do contato / velocidade longitudinal do chão) por roda. VERIFICAR no jogo
(`mLateralPatchVel`, `mLongitudinalGroundVel`); o sinal diz o lado do deslize, a barra usa o valor absoluto.
`SlipPeaks` guarda o PICO de cada roda por alguns segundos (o número laranja do módulo) e o deixa cair devagar.
"""
from __future__ import annotations

import math
from typing import Optional

MIN_SPEED_MS = 4.0
RANGE_DEG = 12.0  # a barra enche com este ângulo
PEAK_HOLD_S = 2.5
PEAK_DECAY_DEG_S = 4.0
CORNERS = ("fl", "fr", "rl", "rr")


def wheel_slip_deg(lateral_ms: float, longitudinal_ms: float) -> Optional[float]:
    if not (math.isfinite(lateral_ms) and math.isfinite(longitudinal_ms)):
        return None
    if abs(longitudinal_ms) < MIN_SPEED_MS:
        return None
    return math.degrees(math.atan2(lateral_ms, abs(longitudinal_ms)))


def slip_wheels(snap) -> Optional[dict]:
    """{roda: slip em graus} do carro do piloto; None = o simulador não informa o slip por roda."""
    t = getattr(snap, "tires", None) if snap is not None else None
    if t is None:
        return None
    vals = {c: (t.wheels[c].slip_deg if c in t.wheels else None) for c in CORNERS}
    return vals if any(v is not None for v in vals.values()) else None


class SlipPeaks:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._peak: dict[str, float] = {}
        self._at: dict[str, float] = {}
        self._t: Optional[float] = None

    def update(self, vals: Optional[dict], now: float) -> dict:
        """Devolve {roda: pico}. Sem leitura (None) o pico antigo vai caindo até sumir."""
        dt = 0.0 if self._t is None else max(now - self._t, 0.0)
        self._t = now
        for c in CORNERS:
            v = None if vals is None else vals.get(c)
            cur = abs(v) if v is not None else None
            pk = self._peak.get(c, 0.0)
            if cur is not None and cur >= pk:
                self._peak[c], self._at[c] = cur, now
            elif now - self._at.get(c, now) > PEAK_HOLD_S:
                self._peak[c] = max(pk - PEAK_DECAY_DEG_S * dt, cur or 0.0)
        return dict(self._peak)
