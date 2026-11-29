"""Ritmo de quem está à frente e atrás (na minha classe), sem Qt e testável.

Registra cada volta que os outros carros completam (`last_lap` muda quando `laps_completed` sobe) e compara a MÉDIA das
últimas N voltas deles com a minha. Voltas muito mais lentas que a melhor do próprio carro (box, bandeira amarela,
rodada) ficam fora da média. Só usa o que o jogo informa; sem dado o campo fica em branco.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .model import CarState, Snapshot

AVG_CHOICES = (3, 5)
SLOW_FACTOR = 1.12  # volta mais de 12% mais lenta que a melhor do carro não entra na média
KEEP_LAPS = 12


def get_avg_laps(options: dict) -> int:
    try:
        v = int(options.get("avg_laps", 3))
    except (TypeError, ValueError):
        return 3
    return v if v in AVG_CHOICES else 3


@dataclass
class PaceRow:
    car: CarState
    last: Optional[float] = None
    avg: Optional[float] = None
    best: Optional[float] = None
    diff_avg: Optional[float] = None  # média dele menos a minha (negativo = ele está mais rápido)
    gap: Optional[float] = None  # distância em segundos (do jogo); positivo
    closing: Optional[float] = None  # s/volta que a distância entre nós diminui (+) ou aumenta (-)


@dataclass
class PaceView:
    me: Optional[PaceRow] = None
    ahead: Optional[PaceRow] = None
    behind: Optional[PaceRow] = None
    laps: int = 3
    message: str = ""


class PaceTracker:
    def __init__(self) -> None:
        self._laps: dict[int, list[tuple[int, float]]] = {}  # idx -> [(volta, tempo)]
        self._seen: dict[int, int] = {}  # idx -> laps_completed visto por último

    def reset(self) -> None:
        self._laps.clear()
        self._seen.clear()

    def _record(self, c: CarState) -> None:
        n = c.laps_completed
        if n is None:
            return
        prev = self._seen.get(c.idx)
        if prev is not None and n < prev:  # contagem voltou (nova sessão): recomeça
            self._laps.pop(c.idx, None)
        elif prev is not None and n > prev and c.last_lap and c.last_lap > 0:
            lst = self._laps.setdefault(c.idx, [])
            if not lst or lst[-1][0] != n:
                lst.append((n, float(c.last_lap)))
                del lst[:-KEEP_LAPS]
        self._seen[c.idx] = n

    def _avg(self, c: CarState, count: int) -> Optional[float]:
        lst = [t for _n, t in self._laps.get(c.idx, [])]
        if not lst:
            return None
        ref = c.best_lap if c.best_lap and c.best_lap > 0 else min(lst)
        ok = [t for t in lst if t <= ref * SLOW_FACTOR][-count:]
        return sum(ok) / len(ok) if ok else None

    def _row(self, c: CarState, count: int) -> PaceRow:
        return PaceRow(car=c, last=c.last_lap if c.last_lap and c.last_lap > 0 else None,
                       avg=self._avg(c, count), best=c.best_lap if c.best_lap and c.best_lap > 0 else None)

    def update(self, snap: Snapshot, avg_laps: int = 3) -> PaceView:
        view = PaceView(laps=avg_laps)
        me = snap.player()
        if not snap.connected or me is None:
            view.message = "Aguardando dados"
            return view
        for c in snap.cars:
            if c.in_session:
                self._record(c)
        view.me = self._row(me, avg_laps)
        mates = [c for c in snap.cars if c.in_session and c.class_name == me.class_name and c.class_position]
        if me.class_position and mates:
            by = {c.class_position: c for c in mates}
            for attr, pos in (("ahead", me.class_position - 1), ("behind", me.class_position + 1)):
                c = by.get(pos)
                if c is None:
                    continue
                row = self._row(c, avg_laps)
                if row.avg is not None and view.me.avg is not None:
                    row.diff_avg = row.avg - view.me.avg
                    row.closing = row.diff_avg if attr == "ahead" else -row.diff_avg  # à frente mais lento / atrás mais rápido = fecha
                row.gap = me.gap_ahead if attr == "ahead" else c.gap_ahead
                setattr(view, attr, row)
        return view
