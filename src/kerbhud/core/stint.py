"""STINT (sem Qt, testável): como está o trecho desde a última saída dos boxes (ou do início).

Só usa o que o jogo informa: voltas completadas, tempos de volta, nível de combustível e desgaste dos pneus. O stint
começa quando o carro sai dos boxes (ou na primeira vez que o vemos na pista) e zera a cada nova saída.
Voltas de entrada/saída dos boxes e voltas MUITO mais lentas que a melhor do stint ficam fora da média.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .model import CarStatus, Snapshot

LAST_CHOICES = (3, 5, 8)
DEFAULT_LAST = 5
SLOW_FACTOR = 1.12  # volta >12% mais lenta que a melhor do stint não entra na média


def get_last_laps(options: dict) -> int:
    try:
        v = int(options.get("last_laps", DEFAULT_LAST))
    except (TypeError, ValueError, AttributeError):
        return DEFAULT_LAST
    return v if v in LAST_CHOICES or v == 0 else DEFAULT_LAST


@dataclass
class LapRow:
    number: int
    time_s: float
    delta_s: Optional[float]  # contra a melhor volta válida do stint (None = é a melhor ou não há base)
    valid: bool  # False = volta de box (entrada/saída)
    best: bool = False
    fuel_l: Optional[float] = None  # combustível gasto NA volta (None = abasteceu ou não informa)
    wear_pct: Optional[float] = None  # desgaste médio dos pneus NA volta (pontos %)


@dataclass
class StintView:
    active: bool = False
    laps: int = 0  # voltas completadas no stint
    time_s: float = 0.0
    fuel_used_l: Optional[float] = None
    avg_s: Optional[float] = None
    best_s: Optional[float] = None
    consistency_s: Optional[float] = None  # desvio padrão das voltas boas (menor = mais regular); precisa de 3+ voltas
    wear_used_pct: Optional[float] = None  # quanto o desgaste médio dos pneus subiu no stint (pontos %)
    stint_no: int = 1
    rows: list = field(default_factory=list)  # LapRow, da mais recente para a mais antiga


def _wear(snap: Snapshot) -> Optional[float]:
    t = snap.tires
    if t is None:
        return None
    vals = [w.wear_pct for w in t.wheels.values() if w is not None and w.wear_pct is not None and not w.stale]
    return sum(vals) / len(vals) if vals else None


class StintTracker:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._on_track = False
        self._t0 = 0.0
        self._laps0 = 0
        self._fuel0: Optional[float] = None
        self._wear0: Optional[float] = None
        self._laps: list[tuple] = []  # (volta, tempo, válida, combustível da volta, desgaste da volta)
        self._fuel_mark: Optional[float] = None
        self._wear_mark: Optional[float] = None
        self._last_done: Optional[int] = None
        self._pitted_this_lap = False
        self._stint_no = 0
        self._view = StintView()

    def _start(self, snap: Snapshot, me, now: float) -> None:
        self._on_track = True
        self._stint_no += 1
        self._t0 = now
        self._laps0 = me.laps_completed or 0
        self._last_done = self._laps0
        self._fuel0 = snap.fuel.level_l if snap.fuel is not None else None
        self._wear0 = _wear(snap)
        self._laps = []
        self._fuel_mark, self._wear_mark = self._fuel0, self._wear0
        self._pitted_this_lap = False

    def update(self, snap: Optional[Snapshot], now: float, keep: int = DEFAULT_LAST) -> StintView:
        me = snap.player() if snap is not None and snap.connected else None
        if me is None:
            return self._view
        if me.status == CarStatus.RUNNING:
            if not self._on_track:
                self._start(snap, me, now)
        else:
            if me.status in (CarStatus.PITS, CarStatus.GARAGE):
                self._pitted_this_lap = True
            if self._on_track and me.status in (CarStatus.PITS, CarStatus.GARAGE):
                self._on_track = False  # entrou nos boxes: o próximo RUNNING abre um stint novo (mantém o último visível)
            return self._build(snap, me, now, keep)
        done = me.laps_completed
        if done is not None and self._last_done is not None and done > self._last_done:
            if me.last_lap and me.last_lap > 0 and done == self._last_done + 1:
                fuel = snap.fuel.level_l if snap.fuel is not None else None
                wear = _wear(snap)
                dfuel = self._fuel_mark - fuel if fuel is not None and self._fuel_mark is not None and self._fuel_mark >= fuel else None
                dwear = max(0.0, self._wear_mark - wear) if wear is not None and self._wear_mark is not None else None
                self._laps.append((done, me.last_lap, not self._pitted_this_lap, dfuel, dwear))
                self._fuel_mark, self._wear_mark = fuel, wear
            self._last_done, self._pitted_this_lap = done, False
        elif done is not None and self._last_done is not None and done < self._last_done:  # reinício da sessão
            self._start(snap, me, now)
        return self._build(snap, me, now, keep)

    def _build(self, snap: Snapshot, me, now: float, keep: int) -> StintView:
        v = StintView(active=self._on_track or bool(self._laps), stint_no=max(self._stint_no, 1))
        done = me.laps_completed if me.laps_completed is not None else self._laps0
        v.laps = max(0, (done or 0) - self._laps0)
        v.time_s = max(0.0, now - self._t0) if self._on_track else self._view.time_s
        if snap.fuel is not None and snap.fuel.level_l is not None and self._fuel0 is not None and self._on_track:
            used = self._fuel0 - snap.fuel.level_l
            v.fuel_used_l = used if used >= 0 else None  # abastecer durante o stint: não dá para somar
        w = _wear(snap)
        if w is not None and self._wear0 is not None and self._on_track:
            v.wear_used_pct = max(0.0, self._wear0 - w)
        good = [x[1] for x in self._laps if x[2]]
        if good:
            v.best_s = min(good)
            ok = [t for t in good if t <= v.best_s * SLOW_FACTOR]
            v.avg_s = sum(ok) / len(ok)
            if len(ok) >= 3:
                v.consistency_s = (sum((t - v.avg_s) ** 2 for t in ok) / len(ok)) ** 0.5
        for n, t, ok, df, dw in reversed(self._laps[-keep:] if keep > 0 else []):
            is_best = ok and v.best_s is not None and abs(t - v.best_s) < 1e-6
            v.rows.append(LapRow(n, t, (t - v.best_s) if (ok and v.best_s is not None and not is_best) else None, ok, is_best, df, dw))
        if not self._on_track:
            v.laps = self._view.laps
        self._view = v
        return v


HEAD_H, STAT_H, COLS_H, ROW_H, DESIGN_W = 30.0, 38.0, 16.0, 21.0, 340.0


def stint_design_size(options: dict) -> tuple[float, float]:
    n = get_last_laps(options)
    return DESIGN_W, HEAD_H + 2 * STAT_H + 4 + ((COLS_H + n * ROW_H + 4) if n else 0)
