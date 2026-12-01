"""Luzes de economia ("lift points"), sem Qt e testáveis. TUDO AQUI É ESTIMATIVA.

Ideia: quando o combustível (ou a energia, no LMU) não chega ao fim no seu ritmo (`SaverView.save_pct` > 0), o carro
precisa gastar menos por volta. Levantar o pé um pouco ANTES de frear no fim das retas é a forma mais simples de fazer isso.

Como estimamos (só com o que o jogo informa e o que a própria volta do piloto mostra):
1. Aprende as zonas de freada da última volta limpa: onde o freio começou depois de uma reta de acelerador cheio
   (mínimo `MIN_STRAIGHT_M`).
2. O gasto é proporcional ao acelerador ao longo do tempo. Para gastar `save_pct` % menos, é preciso "rolar" (acelerador 0)
   por `save_pct/100 x (acelerador médio x tempo de volta)` segundos por volta, repartidos igualmente pelas zonas.
3. Distância de cada levantada = tempo rolando na zona x velocidade no ponto de freada (limitada a `MAX_LIFT_M` e a 80 %
   da reta). O ponto de levantar fica essa distância ANTES da freada.

Não mede a curva real de consumo do carro nem o arrasto: serve de referência, não de verdade. Precisa de uma volta limpa
(sem box) antes de aparecer.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

MIN_STRAIGHT_M = 150.0  # reta mínima de acelerador cheio antes da freada
FULL_THROTTLE = 0.9
BRAKE_ON = 0.2
MAX_LIFT_M = 200.0
APPROACH_M = 150.0  # as luzes começam a encher a esta distância do ponto de levantar
LIGHTS = 5
MIN_LAP_SAMPLES = 150
MERGE_M = 80.0  # zonas mais próximas que isso são a mesma


@dataclass
class Zone:
    onset_pct: float  # onde o freio começou
    straight_m: float  # comprimento da reta antes
    speed_ms: float  # velocidade no início da freada


@dataclass
class LiftView:
    state: str = "off"  # off | far | approach | lift
    lit: int = 0  # luzes acesas (0..LIGHTS)
    dist_m: Optional[float] = None  # até o ponto de levantar (approach/far) ou até a freada (lift)
    lift_m: Optional[float] = None  # distância de cada levantada (estimada)
    zones: int = 0


def find_zones(samples: list[tuple], track_len_m: float) -> list[Zone]:
    """`samples`: (pct, acelerador, freio, velocidade m/s, tempo s) em ordem. Zonas de freada depois de reta de gás cheio."""
    zones: list[Zone] = []
    full_from: Optional[float] = None
    for pct, thr, brk, spd, _t in samples:
        if brk >= BRAKE_ON:
            if full_from is not None:
                run = ((pct - full_from) % 1.0) * track_len_m
                if run >= MIN_STRAIGHT_M:
                    zones.append(Zone(pct, run, spd))
            full_from = None
        elif thr >= FULL_THROTTLE:
            if full_from is None:
                full_from = pct
        else:
            full_from = None
    out: list[Zone] = []
    for z in zones:
        if out and ((z.onset_pct - out[-1].onset_pct) % 1.0) * track_len_m < MERGE_M:
            continue
        out.append(z)
    return out


def lift_distance_m(z: Zone, save_pct: float, mean_throttle: float, lap_time_s: float, n_zones: int) -> float:
    if n_zones <= 0 or save_pct <= 0 or lap_time_s <= 0:
        return 0.0
    coast_s = (save_pct / 100.0) * mean_throttle * lap_time_s / n_zones
    return max(0.0, min(coast_s * z.speed_ms, MAX_LIFT_M, 0.8 * z.straight_m))


class LiftAdvisor:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._lap: list[tuple] = []
        self._lap_ok = True
        self._last_pct: Optional[float] = None
        self.zones: list[Zone] = []
        self.mean_throttle = 0.0
        self.lap_time_s = 0.0

    def _close_lap(self, track_len_m: float) -> None:
        lap, ok = self._lap, self._lap_ok
        self._lap, self._lap_ok = [], True
        if not ok or len(lap) < MIN_LAP_SAMPLES or not track_len_m:
            return
        zones = find_zones(lap, track_len_m)
        if not zones:
            return
        self.zones = zones
        self.lap_time_s = lap[-1][4] - lap[0][4]
        self.mean_throttle = sum(s[1] for s in lap) / len(lap)

    def update(self, snap, now: float, save_pct: Optional[float]) -> LiftView:
        """Alimenta com a amostra atual e devolve o estado das luzes. `save_pct` = quanto a menos por volta é preciso
        gastar (None/0 = não precisa economizar: luzes apagadas)."""
        from .model import CarStatus
        me = snap.player() if snap is not None and snap.connected else None
        i = snap.inputs if me is not None else None
        if me is None or i is None or me.lap_dist_pct is None:
            return LiftView()
        track_len = snap.session.track_length_m or 0.0
        pct = me.lap_dist_pct
        if self._last_pct is not None and pct < self._last_pct - 0.5:  # cruzou a linha: fecha a volta
            self._close_lap(track_len)
        elif self._last_pct is not None and pct < self._last_pct - 0.02:  # voltou para trás (reset/box): descarta
            self._lap, self._lap_ok = [], False
        self._last_pct = pct
        if me.status != CarStatus.RUNNING:
            self._lap_ok = False
        thr = i.throttle_applied if i.throttle_applied is not None else i.throttle
        self._lap.append((pct, thr, i.brake, i.speed_ms, now))
        return self._view(pct, track_len, save_pct)

    def _view(self, pct: float, track_len: float, save_pct: Optional[float]) -> LiftView:
        if not save_pct or save_pct <= 0 or not self.zones or not track_len:
            return LiftView(zones=len(self.zones))
        best: Optional[tuple] = None  # (rank, dist, state, lift_m)
        n = len(self.zones)
        for z in self.zones:
            d = lift_distance_m(z, save_pct, self.mean_throttle, self.lap_time_s, n)
            if d < 5.0:
                continue
            to_onset = ((z.onset_pct - pct) % 1.0) * track_len
            if to_onset <= d:
                cand = (0, to_onset, "lift", d)
            else:
                cand = (1, to_onset - d, "approach", d)
            if best is None or cand[:2] < best[:2]:
                best = cand
        if best is None:
            return LiftView(zones=n)
        _, dist, state, d = best
        if state == "lift":
            return LiftView("lift", LIGHTS, dist, d, n)
        if dist > APPROACH_M:
            return LiftView("far", 0, dist, d, n)
        lit = min(LIGHTS - 1, int((APPROACH_M - dist) / APPROACH_M * LIGHTS))
        return LiftView("approach", max(lit, 0), dist, d, n)
