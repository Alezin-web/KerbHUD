"""Estimativa de pit (sem Qt, testável).

Mede cada parada do piloto (tempo entre entrar e sair da área de boxes e a PERDA real: esse tempo menos o que o trecho
levaria na pista em ritmo normal) e usa a média das paradas anteriores como estimativa da próxima. Com a perda, calcula
em que posição da classe o piloto voltaria à pista (quem está atrás dentro da perda passa). Sem nenhuma parada medida,
só usa o valor que o piloto digitou nas opções; nada é inventado.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .model import CarState, CarStatus, Snapshot

MIN_STOP_S, MAX_STOP_S = 5.0, 600.0  # fora disso a medição não é uma parada de verdade
KEEP_STOPS = 3  # paradas na média
MANUAL_RANGE = (0, 120)


def get_manual_loss(options: dict) -> int:
    try:
        v = int(options.get("manual_loss_s", 0))
    except (TypeError, ValueError):
        return 0
    return v if MANUAL_RANGE[0] <= v <= MANUAL_RANGE[1] else 0


@dataclass
class Stop:
    in_box_s: float
    loss_s: Optional[float]


@dataclass
class Exit:
    position: int  # posição na classe ao voltar à pista
    cars_passed: int  # quantos carros da classe passariam
    behind_of: Optional[CarState] = None  # o carro logo à frente na saída


@dataclass
class PitView:
    stops: list = field(default_factory=list)  # mais recente primeiro
    in_box_s: Optional[float] = None  # estimativa: média das últimas paradas
    loss_s: Optional[float] = None
    loss_source: str = ""  # "medida" | "manual" | ""
    in_pit_for_s: Optional[float] = None  # agora: há quanto tempo está nos boxes
    exit: Optional[Exit] = None
    add: Optional[float] = None  # a abastecer (do Fuel), se conhecido
    unit: str = "L"
    message: str = ""


class PitTracker:
    def __init__(self) -> None:
        self._stops: list[Stop] = []
        self._was_running = False
        self._entry: Optional[tuple[float, Optional[float]]] = None  # (hora, lap_dist_pct)
        self._sig: Optional[tuple] = None

    def reset(self) -> None:
        self._stops.clear()
        self._was_running = False
        self._entry = None

    def update(self, snap: Snapshot, now: float, manual_loss: int = 0, add: Optional[float] = None,
               unit: str = "L") -> PitView:
        view = PitView(add=add, unit=unit)
        me = snap.player()
        if not snap.connected or me is None:
            view.message = "Aguardando dados"
            return view
        sig = (snap.sim, snap.session.track_name, snap.session.session_type)
        if sig != self._sig:
            self.reset()
            self._sig = sig
        in_pit = me.status == CarStatus.PITS
        if in_pit and self._entry is None and self._was_running:
            self._entry = (now, me.lap_dist_pct)
        elif not in_pit and self._entry is not None:
            if me.status == CarStatus.RUNNING:
                self._finish(me, now)
            self._entry = None  # garagem/abandono: não conta como parada
        if me.status == CarStatus.RUNNING:
            self._was_running = True
        elif me.status != CarStatus.PITS:
            self._was_running = False
        view.stops = list(reversed(self._stops))
        if in_pit and self._entry is not None:
            view.in_pit_for_s = max(0.0, now - self._entry[0])
        recent = self._stops[-KEEP_STOPS:]
        if recent:
            view.in_box_s = sum(s.in_box_s for s in recent) / len(recent)
        losses = [s.loss_s for s in recent if s.loss_s is not None]
        if losses:
            view.loss_s, view.loss_source = sum(losses) / len(losses), "medida"
        elif manual_loss > 0:
            view.loss_s, view.loss_source = float(manual_loss), "manual"
        if view.loss_s is not None:
            view.exit = self._exit(snap, me, view.loss_s)
        return view

    def _finish(self, me: CarState, now: float) -> None:
        t0, pct0 = self._entry
        dur = now - t0
        if not (MIN_STOP_S <= dur <= MAX_STOP_S):
            return
        loss = None
        ref = me.best_lap if me.best_lap and me.best_lap > 0 else me.last_lap
        if ref and ref > 0 and pct0 is not None and me.lap_dist_pct is not None:
            span = (me.lap_dist_pct - pct0) % 1.0
            if span < 0.5:  # um trecho de box nunca passa de meia volta; senão o dado é duvidoso
                loss = max(0.0, dur - ref * span)
        self._stops.append(Stop(in_box_s=dur, loss_s=loss))
        del self._stops[:-6]

    @staticmethod
    def _exit(snap: Snapshot, me: CarState, loss: float) -> Optional[Exit]:
        if me.gap_leader is None or not me.class_position:
            return None
        mates = [c for c in snap.cars if c.in_session and c.class_name == me.class_name and c.idx != me.idx
                 and c.class_position and c.class_position > me.class_position and c.gap_leader is not None
                 and (c.laps_behind_leader or 0) == (me.laps_behind_leader or 0)]
        passed = sorted((c for c in mates if c.gap_leader - me.gap_leader <= loss), key=lambda c: c.class_position)
        ahead_of_exit = passed[-1] if passed else None
        return Exit(position=me.class_position + len(passed), cars_passed=len(passed), behind_of=ahead_of_exit)
