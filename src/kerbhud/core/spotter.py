"""Spotter visual: há carro ao lado? (sem Qt, testável)

iRacing: o próprio simulador informa (`CarLeftRight`). LMU: calculado pela geometria, com a posição dos carros e a
orientação do seu carro. Nada de áudio: só o aviso visual. Ao sumir, o aviso é mantido por `HOLD_S` para não piscar.
"""
from __future__ import annotations

import time
from typing import Callable, Optional

from .model import CarStatus, Snapshot

CAR_HALF_LEN_M = 5.5  # |distância à frente/atrás| abaixo disto = "lado a lado"
LANE_MIN_M, LANE_MAX_M = 1.2, 5.5  # distância lateral (centro a centro) que conta como "ao lado"
HOLD_S = 0.3
SAME_STRETCH_M = 25.0  # carros mais longe que isso pela volta não contam (trecho paralelo/fora da pista)


def same_stretch(snap: Snapshot, car, max_gap_m: float) -> bool:
    """False se o carro está em outro trecho da pista (longe pela volta), mesmo que perto em linha reta.

    Evita falsos alertas de carros em trechos paralelos, fora da pista ou em outra parte do circuito."""
    me, track = snap.player(), snap.session.track_length_m
    if me is None or not track or me.lap_dist_pct is None or car.lap_dist_pct is None:
        return True  # sem como saber: não corta
    gap = abs((car.lap_dist_pct - me.lap_dist_pct + 0.5) % 1.0 - 0.5) * track
    return gap <= max_gap_m


def relative_xy(snap: Snapshot, car) -> Optional[tuple[float, float]]:
    """(à esquerda, à frente) em metros do `car` em relação ao meu carro, ou None se não há como saber."""
    me, pose = snap.player(), snap.pose
    if me is None or pose is None or me.world_x is None or me.world_z is None:
        return None
    if car.world_x is None or car.world_z is None:
        return None
    dx, dz = car.world_x - me.world_x, car.world_z - me.world_z
    left = dx * pose.left[0] + dz * pose.left[1]
    fwd = dx * pose.forward[0] + dz * pose.forward[1]
    return left, fwd


def side_traffic(snap: Snapshot) -> Optional[tuple[int, int]]:
    """(carros à esquerda, carros à direita) agora; None = sem informação."""
    if not snap.connected:
        return None
    if snap.side_traffic is not None:
        return snap.side_traffic
    if snap.pose is None:
        return None
    left = right = 0
    for c in snap.cars:
        if c.is_player or not c.in_session or c.status != CarStatus.RUNNING:
            continue
        rel = relative_xy(snap, c)
        if rel is None or not same_stretch(snap, c, SAME_STRETCH_M):
            continue
        lat, fwd = rel
        if abs(fwd) <= CAR_HALF_LEN_M and LANE_MIN_M <= abs(lat) <= LANE_MAX_M:
            if lat > 0:
                left += 1
            else:
                right += 1
    return left, right


def side_offsets(snap: Snapshot) -> tuple[Optional[float], Optional[float]]:
    """(esquerda, direita): onde está o carro ao lado, em metros à frente (+) ou atrás (-) do meu; None = sem
    informação.

    LMU: pela geometria. iRacing: o jogo só diz que há carro de um lado; a posição é ESTIMADA pela distância ao longo da
    pista (`CarIdxLapDistPct` x comprimento da pista) do carro mais próximo. Se há carro dos DOIS lados não dá para saber
    qual é qual e fica sem posição (a pílula fica no meio)."""
    if not snap.connected:
        return None, None
    if snap.side_traffic is not None:
        return _alongside_estimate(snap)
    if snap.pose is None:
        return None, None
    best: list[Optional[float]] = [None, None]
    for c in snap.cars:
        if c.is_player or not c.in_session or c.status != CarStatus.RUNNING:
            continue
        rel = relative_xy(snap, c)
        if rel is None or not same_stretch(snap, c, SAME_STRETCH_M):
            continue
        lat, fwd = rel
        if abs(fwd) <= CAR_HALF_LEN_M and LANE_MIN_M <= abs(lat) <= LANE_MAX_M:
            i = 0 if lat > 0 else 1
            if best[i] is None or abs(fwd) < abs(best[i]):
                best[i] = fwd
    return best[0], best[1]


ALONGSIDE_WINDOW_M = 8.5  # o aviso do iRacing já acende um pouco antes de emparelhar de verdade


def _alongside_estimate(snap: Snapshot) -> tuple[Optional[float], Optional[float]]:
    left, right = snap.side_traffic
    me, track = snap.player(), snap.session.track_length_m
    if me is None or not track or me.lap_dist_pct is None or (left > 0) == (right > 0):
        return None, None  # sem dados, sem carro ao lado ou carros dos dois lados (ambíguo)
    best: Optional[float] = None
    for c in snap.cars:
        if c.is_player or not c.in_session or c.status != CarStatus.RUNNING or c.lap_dist_pct is None:
            continue
        fwd = ((c.lap_dist_pct - me.lap_dist_pct + 0.5) % 1.0 - 0.5) * track  # + = à frente de mim
        if abs(fwd) <= ALONGSIDE_WINDOW_M and (best is None or abs(fwd) < abs(best)):
            best = fwd
    return (best, None) if left > 0 else (None, best)


MODES = ("together", "separate")
BAR_W_RANGE = (24, 90)
GAP_RANGE = (0, 600)
DESIGN_H = 190.0


def get_mode(options: dict) -> str:
    v = options.get("mode", "together")
    return v if v in MODES else "together"


def _int_in(options: dict, key: str, rng: tuple[int, int], default: int) -> int:
    try:
        v = int(options.get(key, default))
    except (TypeError, ValueError):
        return default
    return v if rng[0] <= v <= rng[1] else default


def get_bar_w(options: dict) -> int:
    return _int_in(options, "bar_w", BAR_W_RANGE, 46)


def get_gap(options: dict) -> int:
    return _int_in(options, "gap", GAP_RANGE, 200)


def spotter_design_size(options: dict, companion: bool = False) -> tuple[float, float]:
    """Tamanho de projeto que ABRAÇA as cápsulas (a moldura vermelha fica junto delas): uma cápsula no modo "separadas",
    as duas com a distância escolhida entre elas no modo "juntas"."""
    bw = float(get_bar_w(options))
    if companion or get_mode(options) == "separate":
        return bw + 8.0, DESIGN_H
    return 2 * bw + get_gap(options) + 8.0, DESIGN_H


STYLES = ("capsule", "classic")


def get_style(options: dict) -> str:
    v = options.get("style", "capsule")
    return v if v in STYLES else "capsule"


def pill_target(off: Optional[float], count: int) -> float:
    """Onde a pílula fica dentro da cápsula (0 = topo = carro à frente, 1 = base = carro atrás).
    Sem posição conhecida (carros dos dois lados no iRacing, por exemplo) ela fica no meio, parada."""
    if off is None:
        return 0.5
    return 0.5 - max(-1.0, min(1.0, off / CAR_HALF_LEN_M)) * 0.5


PILL_REACH = 0.85  # quanto a pílula passa do fim da cápsula quando o carro está na borda da zona (0,5 = só encosta)
PILL_OUT_TOP, PILL_OUT_BOTTOM = -0.8, 1.8  # pílula totalmente fora da cápsula (por cima / por baixo)


def pill_goal(off: Optional[float]) -> float:
    """Posição da pílula (0 = topo, 1 = base; passa de 0 e de 1 = parte dela fica fora da cápsula e é cortada).
    Carro na borda da zona (5,5 m à frente ou atrás) = pílula quase fora; emparelhado = no meio. Sem posição: no meio."""
    if off is None:
        return 0.5
    return 0.5 - max(-1.5, min(1.5, off / CAR_HALF_LEN_M)) * PILL_REACH


def pill_entry(off: Optional[float]) -> float:
    """De onde a pílula começa ao aparecer um carro: totalmente fora, do lado de onde ele vem (à frente = por cima)."""
    if off is None:
        return 0.5
    return PILL_OUT_TOP if off > 0 else PILL_OUT_BOTTOM


def pill_exit(pos: float) -> float:
    """Para onde a pílula vai quando o carro sai da lateral: continua para o lado em que já estava, até sair da cápsula."""
    return PILL_OUT_TOP if pos < 0.5 else PILL_OUT_BOTTOM


class SpotterTracker:
    """Mantém o último aviso por `HOLD_S` depois que o carro sai da zona."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._last = [0.0, 0.0]  # instante em que cada lado esteve ocupado pela última vez
        self._count = [0, 0]
        self._off: list[Optional[float]] = [None, None]
        self._live = [False, False]  # há carro AGORA em cada lado (sem a espera de `HOLD_S`)

    @property
    def live(self) -> tuple[bool, bool]:
        """Carro de fato ao lado neste instante; `offsets`/a contagem ainda seguram o aviso por HOLD_S depois que ele sai."""
        return self._live[0], self._live[1]

    @property
    def offsets(self) -> tuple[Optional[float], Optional[float]]:
        """Posição (m à frente/atrás) do carro de cada lado, enquanto o aviso está aceso; None = desconhecida."""
        return (self._off[0] if self._count[0] else None, self._off[1] if self._count[1] else None)

    def update(self, snap: Snapshot) -> Optional[tuple[int, int]]:
        now = self._clock()
        cur = side_traffic(snap)
        self._live = [bool(cur and cur[0] > 0), bool(cur and cur[1] > 0)]
        if cur is not None:
            for i, o in enumerate(side_offsets(snap)):
                if o is not None:
                    self._off[i] = o
        if cur is None:
            self._count = [0, 0]
            self._last = [0.0, 0.0]
            return None
        out = []
        for i in (0, 1):
            if cur[i] > 0:
                self._last[i], self._count[i] = now, cur[i]
            elif now - self._last[i] > HOLD_S:
                self._count[i] = 0
            out.append(self._count[i])
        return out[0], out[1]
