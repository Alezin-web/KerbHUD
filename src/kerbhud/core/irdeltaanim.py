"""Animação do ganho/perda projetado de iRating (Qt-free).

Quando a projeção de um carro muda (ex.: +30 vira +42), o número "rola" suavemente até o valor novo e a pílula dá um
pulso de cor (verde se subiu, vermelho se caiu) que some em ~1 s. Carro que aparece pela primeira vez entra sem pulso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Optional

ROLL_TAU_S = 0.28  # constante de tempo da rolagem do número
PULSE_S = 1.0  # duração do pulso de cor


@dataclass
class _St:
    target: int
    shown: float
    pulse_t: float = -1e9
    pulse_dir: int = 0


class IrDeltaAnimator:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._st: dict[int, _St] = {}
        self._t: Optional[float] = None

    def update(self, deltas: Mapping[int, int], now: float) -> None:
        dt = 0.0 if self._t is None else max(0.0, now - self._t)
        self._t = now
        k = 1.0 - math.exp(-dt / ROLL_TAU_S) if dt > 0 else 0.0
        for idx, d in deltas.items():
            st = self._st.get(idx)
            if st is None:
                self._st[idx] = _St(d, float(d))
                continue
            if d != st.target:
                st.pulse_t, st.pulse_dir = now, (1 if d > st.target else -1)
                st.target = d
            st.shown += (st.target - st.shown) * k
            if abs(st.target - st.shown) < 0.5:
                st.shown = float(st.target)
        for idx in [i for i in self._st if i not in deltas]:
            del self._st[idx]

    def value(self, idx: int, fallback: Optional[int] = None) -> Optional[int]:
        """Valor a mostrar agora (inteiro, em rolagem). Sem estado (animação desligada/carro novo) devolve `fallback`."""
        st = self._st.get(idx)
        return fallback if st is None else int(round(st.shown))

    def pulse(self, idx: int, now: float) -> tuple[float, int]:
        """(intensidade 0..1, direção +1/-1) do pulso de cor; (0, 0) quando não há."""
        st = self._st.get(idx)
        if st is None:
            return 0.0, 0
        s = 1.0 - (now - st.pulse_t) / PULSE_S
        return (s, st.pulse_dir) if s > 0 else (0.0, 0)
