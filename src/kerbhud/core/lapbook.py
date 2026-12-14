"""Módulo HISTÓRICO DE VOLTAS (sem Qt, testável): todas as minhas voltas da sessão, com setores, combustível gasto,
velocidade máxima e o destaque da melhor (roxo = melhor da classe na sessão, verde = minha melhor).

Só usa o que o jogo publica (tempo da volta, setores, combustível, velocidade); a troca de sessão/pista zera tudo.
Voltas com passagem pelos boxes ficam marcadas e fora da média.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .model import CarStatus, Snapshot

SLOW_FACTOR = 1.07  # para a média e a consistência: voltas até 7% mais lentas que a melhor
MAX_KEEP = 200


@dataclass
class LapRec:
    number: int
    time_s: float
    sectors: tuple = ()  # (S1, S2, S3) em segundos; vazio = o jogo não deu os setores
    fuel_l: Optional[float] = None
    vmax_kmh: Optional[float] = None
    pit: bool = False  # passou pelos boxes nesta volta (entrada/saída)


class LapBook:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.laps: list[LapRec] = []
        self._sid = None
        self._done: Optional[int] = None
        self._fuel_mark: Optional[float] = None
        self._vmax = 0.0
        self._sectors: list = []
        self._pit = False
        self._partial = True  # a 1ª volta que vemos começou antes de nós: só o tempo dela vale

    def update(self, snap: Optional[Snapshot]) -> None:
        me = snap.player() if snap is not None and snap.connected else None
        if me is None:
            return
        sid = (snap.sim, snap.session.track_name, snap.session.session_type, getattr(snap.session, "session_num", None))
        if sid != self._sid:
            self.reset()
            self._sid = sid
        if snap.inputs is not None:
            self._vmax = max(self._vmax, snap.inputs.speed_kmh)
        if me.status in (CarStatus.PITS, CarStatus.GARAGE) or getattr(me, "in_pit_lane", False):
            self._pit = True
        t = snap.timing
        if t is not None and t.sectors:
            self._sectors = list(t.sectors)  # setores já concluídos desta volta (o último da volta vem pela diferença)
        fuel = snap.fuel.level_l if snap.fuel is not None else None
        done = me.laps_completed
        if done is None:
            return
        if self._done is None or done < self._done:  # começo (ou a sessão recomeçou: a lista zera)
            sid = self._sid
            self.reset()
            self._sid, self._done, self._fuel_mark = sid, done, fuel
            pct = me.lap_dist_pct
            self._partial = not (pct is not None and (pct < 0.03 or pct > 0.995))  # na linha: a volta é inteira
            return
        if done > self._done:
            if done == self._done + 1 and me.last_lap and me.last_lap > 0:
                lap = float(me.last_lap)
                secs = tuple(s for s in self._sectors if s is not None)
                if secs and len(secs) < 3 and sum(secs) < lap:
                    secs = secs + (lap - sum(secs),)
                used = (self._fuel_mark - fuel) if (fuel is not None and self._fuel_mark is not None
                                                     and self._fuel_mark >= fuel) else None
                if self._partial:  # começamos a ver no meio da volta: combustível, setores e velocidade ficam de fora
                    secs, used, self._vmax = (), None, 0.0
                self.laps.append(LapRec(done, lap, secs if len(secs) == 3 else (), used,
                                        self._vmax if self._vmax > 0 else None, self._pit))
                del self.laps[:-MAX_KEEP]
            self._done, self._fuel_mark, self._vmax, self._sectors, self._pit = done, fuel, 0.0, [], False
            self._partial = False


@dataclass
class RowView:
    rec: LapRec
    delta_s: Optional[float]  # contra a minha melhor (None = é a melhor / sem base / volta de box)
    kind: str = ""  # "class_best" | "my_best" | ""
    best_sector: tuple = (False, False, False)  # setor = o meu melhor setor da sessão


@dataclass
class BookView:
    rows: list = field(default_factory=list)
    count: int = 0
    best_s: Optional[float] = None
    avg_s: Optional[float] = None
    consistency_s: Optional[float] = None
    theoretical_s: Optional[float] = None


def class_best(snap: Snapshot) -> Optional[float]:
    me = snap.player()
    if me is None:
        return None
    times = [c.best_lap for c in snap.cars if c.best_lap and c.best_lap > 0 and c.class_name == me.class_name]
    return min(times) if times else None


def build_view(book: LapBook, snap: Optional[Snapshot], n: int) -> BookView:
    v = BookView(count=len(book.laps))
    good = [r for r in book.laps if not r.pit]
    if not book.laps:
        return v
    if good:
        v.best_s = min(r.time_s for r in good)
        ok = [r.time_s for r in good if r.time_s <= v.best_s * SLOW_FACTOR]
        v.avg_s = sum(ok) / len(ok)
        if len(ok) >= 3:
            v.consistency_s = (sum((t - v.avg_s) ** 2 for t in ok) / len(ok)) ** 0.5
    secs = [r.sectors for r in good if len(r.sectors) == 3]
    best_secs = tuple(min(s[i] for s in secs) for i in range(3)) if secs else ()
    if best_secs:
        v.theoretical_s = sum(best_secs)
    cb = class_best(snap) if snap is not None and snap.connected else None
    for r in reversed(book.laps[-n:]):
        kind = ""
        if not r.pit and v.best_s is not None and abs(r.time_s - v.best_s) < 1e-4:
            kind = "class_best" if (cb is not None and r.time_s <= cb + 1e-3) else "my_best"
        delta = None if (r.pit or v.best_s is None or kind) else r.time_s - v.best_s
        bs = tuple(bool(best_secs) and len(r.sectors) == 3 and abs(r.sectors[i] - best_secs[i]) < 1e-4 for i in range(3))
        v.rows.append(RowView(r, delta, kind, bs))
    return v


# ---- opções e tamanho --------------------------------------------------- #
ROW_CHOICES = (5, 8, 12, 20)
COLUMNS = ("delta", "sectors", "fuel", "vmax")
COLUMN_LABELS = {"delta": "Diferença para a minha melhor", "sectors": "Setores (S1, S2, S3)",
                 "fuel": "Combustível gasto na volta", "vmax": "Velocidade máxima"}
COL_W = {"lap": 46.0, "time": 98.0, "delta": 80.0, "sectors": 216.0, "fuel": 66.0, "vmax": 70.0}


@dataclass(frozen=True)
class BookOpts:
    rows: int = 8
    columns: tuple = COLUMNS
    show_stats: bool = True


def get_book_options(o: dict) -> BookOpts:
    o = o if isinstance(o, dict) else {}
    try:
        n = int(o.get("rows", 8))
    except (TypeError, ValueError):
        n = 8
    cols = tuple(c for c in COLUMNS if (o[f"c_{c}"] if isinstance(o.get(f"c_{c}"), bool) else True))
    return BookOpts(n if n in ROW_CHOICES else 8, cols, o.get("show_stats", True) is not False)


TOP, HEAD, STATS_H, TITLES_H, ROW_H = 3.0, 30.0, 26.0, 20.0, 24.0
PAD = 10.0


def columns_width(o: BookOpts) -> float:
    return COL_W["lap"] + COL_W["time"] + sum(COL_W[c] for c in o.columns)


def lapbook_design_size(options: dict) -> tuple[float, float]:
    o = get_book_options(options)
    w = max(PAD * 2 + columns_width(o), 300.0)
    h = TOP + HEAD + (STATS_H if o.show_stats else 0.0) + TITLES_H + ROW_H * o.rows + 8.0
    return w, h
