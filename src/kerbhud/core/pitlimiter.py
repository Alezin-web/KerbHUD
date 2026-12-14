"""Módulo LIMITADOR DE PIT (sem Qt, testável): velocidade contra o limite dos boxes, limitador ligado/desligado e o
tempo no pit lane. Aparece sozinho nos boxes (opção) e grita "LIGUE O LIMITADOR" se você entrar sem ele.

O limite vem do jogo quando ele informa (iRacing); senão, do valor escolhido nas opções (o LMU não publica)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .model import CarStatus, Snapshot

LIMIT_CHOICES = (0, 50, 60, 80, 100)  # 0 = o que o jogo informar
TOL_KPH = 1.0  # acima do limite + isto = excesso
NEAR_KPH = 5.0  # abaixo do limite até isto = "no ponto" (verde)
WAKE_KPH = 15.0  # sem limitador acima desta velocidade nos boxes: aviso


@dataclass(frozen=True)
class LimiterOpts:
    limit_kph: int = 0
    only_in_pits: bool = True


def get_limiter_options(o: dict) -> LimiterOpts:
    o = o if isinstance(o, dict) else {}
    try:
        lim = int(o.get("limit_kph", 0))
    except (TypeError, ValueError):
        lim = 0
    return LimiterOpts(lim if lim in LIMIT_CHOICES else 0, o.get("only_in_pits", True) is not False)


@dataclass
class LimiterView:
    in_pits: bool = False
    speed_kmh: Optional[float] = None
    limit_kmh: Optional[float] = None
    limiter_on: Optional[bool] = None  # None = o jogo não informa
    state: str = "none"  # "slow" | "ok" | "over" | "none" (sem limite conhecido)
    warn_off: bool = False  # nos boxes, andando, com o limitador desligado
    pit_time_s: Optional[float] = None  # tempo desde que entrou no pit lane


def in_pits(snap: Optional[Snapshot]) -> bool:
    me = snap.player() if snap is not None and snap.connected else None
    return bool(me is not None and me.status == CarStatus.PITS)


class PitClock:
    """Quanto tempo desde que entrou no pit lane (zera ao sair)."""

    def __init__(self) -> None:
        self.t0: Optional[float] = None

    def update(self, snap: Optional[Snapshot]) -> Optional[float]:
        if not in_pits(snap):
            self.t0 = None
            return None
        now = float(snap.timestamp)
        if self.t0 is None or now < self.t0:
            self.t0 = now
        return now - self.t0


def limiter_view(snap: Optional[Snapshot], o: LimiterOpts, pit_time: Optional[float] = None) -> LimiterView:
    if snap is None or not snap.connected:
        return LimiterView()
    inp = snap.inputs
    speed = inp.speed_kmh if inp is not None else None
    limit = float(o.limit_kph) if o.limit_kph else (snap.session.pit_limit_kph or None)
    v = LimiterView(in_pits(snap), speed, limit, inp.pit_limiter if inp is not None else None, pit_time_s=pit_time)
    if speed is not None and limit:
        v.state = "over" if speed > limit + TOL_KPH else ("ok" if speed >= limit - NEAR_KPH else "slow")
    v.warn_off = bool(v.in_pits and v.limiter_on is False and speed is not None and speed > WAKE_KPH)
    return v


def should_hide(snap: Optional[Snapshot], o: LimiterOpts) -> bool:
    """"Só nos boxes": fora do pit lane (e com o limitador desligado) o módulo some. O DEMO e o jogo fechado não
    escondem aqui (a regra geral cuida)."""
    if not o.only_in_pits or snap is None or not snap.connected or snap.is_demo:
        return False
    return not in_pits(snap) and not (snap.inputs is not None and snap.inputs.pit_limiter)


DESIGN = (300.0, 150.0)
