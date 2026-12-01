"""Setores no Track Map (sem Qt, testável): onde cada setor começa e quais trechos estão sob amarela.

* iRacing informa o início dos setores (`SessionState.sector_starts`), mas não qual está amarelo.
* LMU informa a amarela por setor (`sector_yellow`, ver `core/sectorflags.py`) mas não onde os setores começam: aprendemos
  vendo em que ponto da volta o setor do piloto muda (`timing.sector`). Só desenha quando os dois são conhecidos.
"""
from __future__ import annotations

from statistics import median
from typing import Optional


def yellow_spans(starts: Optional[list], flags: Optional[list]) -> list[tuple[float, float]]:
    """Trechos (início, fim) em fração da volta dos setores sob amarela."""
    if not starts or not flags:
        return []
    out = []
    for i, on in enumerate(flags):
        if not on or i >= len(starts):
            continue
        a = starts[i]
        b = starts[i + 1] if i + 1 < len(starts) else 1.0
        if b > a:
            out.append((a, b))
    return out


class SectorLearner:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._seen: dict[int, list[float]] = {}
        self._last: Optional[int] = None
        self._n = 0

    def update(self, snap) -> Optional[list]:
        """Início dos setores (o primeiro é 0.0) ou None enquanto não aprendeu todos."""
        s = snap.session if snap is not None else None
        if s is not None and s.sector_starts:
            return list(s.sector_starts)
        me = snap.player() if snap is not None and snap.connected else None
        t = getattr(snap, "timing", None) if snap is not None else None
        sec = getattr(t, "sector", None)
        n = len(s.sector_yellow) if s is not None and s.sector_yellow else 0
        self._n = max(self._n, n)
        if me is None or sec is None or me.lap_dist_pct is None:
            return self._starts()
        if self._last is not None and sec != self._last and sec == (self._last + 1) % max(self._n, 3) and sec != 0:
            self._seen.setdefault(sec, []).append(me.lap_dist_pct)
            for k in self._seen:
                self._seen[k] = self._seen[k][-8:]
        self._last = sec
        return self._starts()

    def _starts(self) -> Optional[list]:
        if self._n < 2 or any(k not in self._seen for k in range(1, self._n)):
            return None
        return [0.0] + [median(self._seen[k]) for k in range(1, self._n)]
