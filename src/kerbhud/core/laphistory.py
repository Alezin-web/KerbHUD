"""Memória das últimas voltas de cada carro: melhor volta recente e variação em N voltas. Sem Qt.

Só aritmética sobre os tempos que o jogo publica (a última volta de cada carro); nada é inventado. A memória vale por
sessão: troca de pista/sessão ou de simulador zera tudo. Voltas em que o carro não completou (sem tempo) não entram.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional

from .model import Snapshot

MAX_LAPS = 30
RECENT_CHOICES = (3, 5, 10)
DEFAULT_RECENT = 5


class LapHistory:
    def __init__(self) -> None:
        self._sig: Optional[tuple] = None
        self._last: dict[int, Optional[float]] = {}
        self._laps: dict[int, deque] = {}

    def reset(self) -> None:
        self._sig, self._last, self._laps = None, {}, {}

    def update(self, snap: Snapshot) -> "LapHistory":
        sig = (snap.sim, snap.session.track_name, snap.session.session_type)
        if sig != self._sig:
            self.reset()
            self._sig = sig
        for c in snap.cars:
            last = c.last_lap if (c.last_lap and c.last_lap > 0) else None
            if last is not None and last != self._last.get(c.idx):  # volta nova completada
                self._laps.setdefault(c.idx, deque(maxlen=MAX_LAPS)).append(last)
            if last is not None:
                self._last[c.idx] = last
        return self

    def laps(self, idx: int) -> list:
        return list(self._laps.get(idx, ()))

    def recent_best(self, idx: int, n: int) -> Optional[float]:
        """Melhor tempo entre as últimas n voltas (None sem voltas)."""
        window = self.laps(idx)[-max(1, n):]
        return min(window) if window else None

    def change(self, idx: int, n: int) -> Optional[float]:
        """Última volta menos a volta de n voltas antes dela (negativo = ficou mais rápido). Precisa de n+1 voltas."""
        laps = self.laps(idx)
        n = max(1, n)
        if len(laps) < n + 1:
            return None
        return laps[-1] - laps[-1 - n]


BEST_STYLES = ("pill", "text", "off")  # melhor volta da classe: pílula roxa | só o texto roxo | sem destaque


@dataclass(frozen=True)
class LapStyle:
    recent_laps: int = DEFAULT_RECENT  # N das colunas "melhor recente" e "variação"
    last_colors: bool = False  # última volta colorida: roxa = a melhor da classe, verde = bateu a própria melhor
    best_style: str = "pill"

    @property
    def is_default(self) -> bool:
        return self == LapStyle()


def get_lap_style(options: dict) -> LapStyle:
    o = options if isinstance(options, dict) else {}
    try:
        n = int(o.get("recent_laps", DEFAULT_RECENT))
    except (TypeError, ValueError):
        n = DEFAULT_RECENT
    best = o.get("best_style")
    return LapStyle(n if n in RECENT_CHOICES else DEFAULT_RECENT, o.get("last_colors") is True,
                    best if best in BEST_STYLES else "pill")
