"""Rivais (sem Qt, testável): os carros logo à frente e atrás de mim com o que importa numa disputa.

Para cada rival: posição, número, nome, diferença de tempo até mim, última e melhor volta, quantas vezes ele já parou
nos boxes (contado aqui, a partir do status do carro) e o pneu. Só usa o que o jogo informa; o que faltar fica em branco.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .liveorder import progress
from .model import CarState, CarStatus, Snapshot

COUNT_RANGE = (0, 5)
SCOPES = ("class", "all")


def get_count(options: dict, key: str, default: int = 3) -> int:
    try:
        v = int(options.get(key, default))
    except (TypeError, ValueError):
        return default
    return v if COUNT_RANGE[0] <= v <= COUNT_RANGE[1] else default


def get_scope(options: dict) -> str:
    v = options.get("scope", "class")
    return v if v in SCOPES else "class"


@dataclass
class RivalRow:
    car: CarState
    role: str  # "ahead" | "me" | "behind"
    position: Optional[int] = None
    gap_s: Optional[float] = None  # negativo = à minha frente; positivo = atrás de mim
    pits: int = 0
    in_pit: bool = False


@dataclass
class RivalsView:
    rows: list = field(default_factory=list)
    message: str = ""


class RivalTracker:
    def __init__(self) -> None:
        self._pits: dict[int, int] = {}
        self._was_running: dict[int, bool] = {}
        self._sig: Optional[tuple] = None

    def reset(self) -> None:
        self._pits.clear()
        self._was_running.clear()

    def _count_pits(self, cars) -> None:
        for c in cars:
            if c.status == CarStatus.RUNNING:
                self._was_running[c.idx] = True
            elif c.status == CarStatus.PITS:
                if self._was_running.get(c.idx):
                    self._pits[c.idx] = self._pits.get(c.idx, 0) + 1
                self._was_running[c.idx] = False  # a mesma passagem só conta uma vez
            else:
                self._was_running[c.idx] = False

    @staticmethod
    def _gap(me: CarState, c: CarState, same_class: bool) -> Optional[float]:
        if same_class and me.gap_leader is not None and c.gap_leader is not None \
                and (me.laps_behind_leader or 0) == (c.laps_behind_leader or 0):
            return c.gap_leader - me.gap_leader
        ref = me.best_lap or me.last_lap or me.est_lap_time
        pm, pc = progress(me), progress(c)
        if ref and ref > 0 and pm is not None and pc is not None:
            return (pm - pc) * ref
        return None

    def update(self, snap: Snapshot, ahead: int = 3, behind: int = 3, scope: str = "class") -> RivalsView:
        view = RivalsView()
        me = snap.player()
        if not snap.connected or me is None:
            view.message = "Aguardando dados"
            return view
        sig = (snap.sim, snap.session.track_name, snap.session.session_type)
        if sig != self._sig:
            self.reset()
            self._sig = sig
        self._count_pits(snap.cars)
        by_class = scope == "class" and me.class_name is not None
        pool = [c for c in snap.cars if c.in_session and (c.class_name == me.class_name or not by_class)]
        key = (lambda c: c.class_position) if by_class else (lambda c: c.position)
        mine = key(me)
        if mine is None:
            view.message = "Sem posição"
            return view
        ranked = sorted((c for c in pool if key(c)), key=key)
        idx = next((i for i, c in enumerate(ranked) if c.idx == me.idx), None)
        if idx is None:
            view.message = "Sem posição"
            return view
        sel = [("ahead", c) for c in ranked[max(0, idx - ahead):idx]] + [("me", me)] + \
              [("behind", c) for c in ranked[idx + 1: idx + 1 + behind]]
        for role, c in sel:
            view.rows.append(RivalRow(
                car=c, role=role, position=key(c),
                gap_s=None if role == "me" else self._gap(me, c, c.class_name == me.class_name),
                pits=self._pits.get(c.idx, 0), in_pit=c.status == CarStatus.PITS))
        return view
