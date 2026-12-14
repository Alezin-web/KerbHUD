"""Módulo FREIOS (sem Qt, testável): temperatura dos discos, pressão por roda, balanço e o desempenho de cada freada.

* LMU: mBrakeTemp (°C, VERIFICAR) e mBrakePressure (0..1) de cada roda.
* iRacing: não publica a temperatura dos discos; publica a pressão na linha de cada roda (LFbrakeLinePress..., bar).
* Desempenho de freada (os dois): cada freada vira um registro — velocidade de entrada e de saída, desaceleração
  máxima (G), distância e tempo — calculado com a velocidade e o pedal que os dois simuladores já mandam.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .model import TIRE_CORNERS, BrakeState, Snapshot

G = 9.80665


def _num(v) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def lmu_brakes(wheels) -> Optional[BrakeState]:
    """rF2/LMU: `mWheels` na ordem FL, FR, RL, RR."""
    temps, press = {}, {}
    for corner, w in zip(TIRE_CORNERS, wheels):
        t = _num(getattr(w, "mBrakeTemp", None))  # °C pelo SDK do rF2 (VERIFICAR: o diagnóstico mostra o valor cru)
        temps[corner] = t if t is not None and -40.0 < t < 1500.0 else None
        p = _num(getattr(w, "mBrakePressure", None))
        press[corner] = min(max(p, 0.0), 1.0) if p is not None and -0.01 <= p <= 1.5 else None
    st = BrakeState(temps_c=temps if any(v is not None for v in temps.values()) else None,
                    pressure=press if any(v is not None for v in press.values()) else None)
    return st if (st.temps_c or st.pressure) else None


def iracing_brakes(lf, rf, lr, rr) -> Optional[BrakeState]:
    """iRacing: pressão na linha de freio de cada roda (bar). Sem a variável = o carro não publica."""
    vals = {c: _num(v) for c, v in zip(TIRE_CORNERS, (lf, rf, lr, rr))}
    vals = {c: (max(v, 0.0) if v is not None and v < 500.0 else None) for c, v in vals.items()}
    return BrakeState(pressure_bar=vals) if any(v is not None for v in vals.values()) else None


# ---- temperatura ----------------------------------------------------------- #
#: faixas por material (°C): frio, ideal (de/até), quente, muito quente
MATERIALS = {
    "steel": (250.0, 350.0, 650.0, 800.0),   # GT (aço)
    "carbon": (350.0, 450.0, 900.0, 1050.0),  # protótipos/hypercar (carbono)
}
MATERIAL_CHOICES = ("auto", "steel", "carbon")
CARBON_CLASS_WORDS = ("hyper", "lmh", "lmdh", "lmp", "gtp", "dpi", "f1", "formula", "indy", "super formula", "dallara")


def material_for(car_class: Optional[str], choice: str) -> str:
    if choice in MATERIALS:
        return choice
    c = (car_class or "").lower()
    return "carbon" if any(w in c for w in CARBON_CLASS_WORDS) else "steel"


def temp_level(t: Optional[float], material: str) -> str:
    """"cold" | "warm" | "ok" | "hot" | "over" (para a cor)."""
    if t is None:
        return "none"
    cold, ok0, ok1, over = MATERIALS.get(material, MATERIALS["steel"])
    if t < cold:
        return "cold"
    if t < ok0:
        return "warm"
    if t <= ok1:
        return "ok"
    return "hot" if t <= over else "over"


# ---- desempenho de freada -------------------------------------------------- #
ON, OFF = 0.12, 0.04  # pedal: começa a contar acima de ON, termina abaixo de OFF
OFF_HOLD_S = 0.25  # o pedal tem de ficar solto isso para a freada acabar (alívio rápido no meio não divide em duas)
MIN_DROP_KMH = 15.0  # freadas que tiram menos que isso de velocidade não contam (correção, ajuste no meio da curva)


@dataclass
class Braking:
    v_in_kmh: float
    v_out_kmh: float
    peak_g: float  # desaceleração máxima (positivo)
    dist_m: float
    time_s: float
    peak_pedal: float  # 0..1
    abs_s: float = 0.0  # tempo com ABS atuando
    lock_s: float = 0.0  # tempo com roda travando


@dataclass
class _Open:
    t0: float
    v0: float
    peak_g: float = 0.0
    dist: float = 0.0
    pedal: float = 0.0
    abs_s: float = 0.0
    lock_s: float = 0.0
    off_since: Optional[float] = None
    last_t: float = 0.0
    last_v: float = 0.0


class BrakeTracker:
    """Junta as leituras em freadas. A desaceleração vem do `long_g` do simulador ou, sem ele, da queda de velocidade."""

    def __init__(self, keep: int = 8) -> None:
        self.keep = keep
        self.history: list[Braking] = []
        self.best_g = 0.0  # maior desaceleração da sessão
        self._open: Optional[_Open] = None
        self._prev: Optional[tuple[float, float]] = None  # (t, v) da leitura anterior
        self._sid = None

    @property
    def last(self) -> Optional[Braking]:
        return self.history[-1] if self.history else None

    @property
    def braking_now(self) -> bool:
        return self._open is not None and self._open.off_since is None

    def reset(self) -> None:
        self.__init__(self.keep)

    def update(self, snap: Optional[Snapshot]) -> None:
        if snap is None or not snap.connected or snap.inputs is None:
            return
        sid = (snap.sim, snap.session.session_type, snap.session.track_name)
        if sid != self._sid:
            self.reset()
            self._sid = sid
        if snap.in_garage is True:
            self._open, self._prev = None, None
            return
        t, inp = float(snap.timestamp), snap.inputs
        v = max(float(inp.speed_ms), 0.0)
        prev, self._prev = self._prev, (t, v)
        dt = (t - prev[0]) if prev else 0.0
        if dt < 0 or dt > 0.5:  # pausa, replay, salto: recomeça
            self._open = None
            return
        decel = None
        if inp.long_g is not None:
            decel = max(-float(inp.long_g), 0.0)
        elif dt > 0:
            decel = max((prev[1] - v) / dt / G, 0.0)
        o = self._open
        if o is None:
            if inp.brake >= ON and v > 8.0:
                self._open = _Open(t0=t, v0=v, last_t=t, last_v=v)
            return
        o.dist += v * dt
        o.peak_g = max(o.peak_g, decel or 0.0)
        o.pedal = max(o.pedal, float(inp.brake))
        if inp.abs_active:
            o.abs_s += dt
        if inp.lockup:
            o.lock_s += dt
        if inp.brake < OFF:
            if o.off_since is None:
                o.off_since, o.last_t, o.last_v = t, t, v
            if t - o.off_since >= OFF_HOLD_S:
                self._close(o)
        else:
            o.off_since = None
            o.last_t, o.last_v = t, v

    def _close(self, o: _Open) -> None:
        self._open = None
        drop = (o.v0 - o.last_v) * 3.6
        if drop < MIN_DROP_KMH:
            return
        b = Braking(o.v0 * 3.6, o.last_v * 3.6, o.peak_g, o.dist, max(o.last_t - o.t0, 0.0), o.pedal, o.abs_s, o.lock_s)
        self.history.append(b)
        del self.history[:-self.keep]
        self.best_g = max(self.best_g, b.peak_g)


# ---- opções e tamanho --------------------------------------------------- #
ITEMS = ("wheels", "bias", "pedal", "last", "history")
ITEM_LABELS = {"wheels": "Rodas (temperatura dos discos / pressão)", "bias": "Brake Bias (balanço)",
               "pedal": "Pedal de freio (com ABS e travamento)", "last": "Última freada (desempenho)",
               "history": "Freadas anteriores (lista)"}


@dataclass(frozen=True)
class BrakeOpts:
    items: tuple = ITEMS
    material: str = "auto"
    temp_unit: str = "c"
    history_n: int = 4


def get_brake_options(o: dict) -> BrakeOpts:
    o = o if isinstance(o, dict) else {}
    items = tuple(k for k in ITEMS if (o[f"b_{k}"] if isinstance(o.get(f"b_{k}"), bool) else True))
    mat = o.get("material") if o.get("material") in MATERIAL_CHOICES else "auto"
    unit = o.get("temp_unit") if o.get("temp_unit") in ("c", "f") else "c"
    try:
        n = int(o.get("history_n", 4))
    except (TypeError, ValueError):
        n = 4
    return BrakeOpts(items, mat, unit, min(max(n, 1), 8))


W = 320.0
TOP, HEAD = 3.0, 30.0
WHEELS_H = 176.0
BIAS_H = 0.0  # o balanço fica no meio do carro (dentro do bloco das rodas)
PEDAL_H = 36.0
LAST_H = 62.0
HIST_ROW = 22.0


def brakes_design_size(options: dict) -> tuple[float, float]:
    o = get_brake_options(options)
    h = TOP + HEAD
    if "wheels" in o.items or "bias" in o.items:
        h += WHEELS_H
    if "pedal" in o.items:
        h += PEDAL_H
    if "last" in o.items:
        h += LAST_H
    if "history" in o.items:
        h += 22.0 + HIST_ROW * o.history_n
    return W, h + 8.0


def car_class(snap: Optional[Snapshot]) -> Optional[str]:
    me = snap.player() if snap is not None else None
    return getattr(me, "class_name", None) if me is not None else None


@dataclass
class WheelView:
    corner: str
    temp_c: Optional[float] = None
    level: str = "none"
    pressure: Optional[float] = None  # 0..1 para a barra


@dataclass
class BrakeView:
    has_data: bool = False
    wheels: list = field(default_factory=list)
    bias: Optional[float] = None
    pedal: Optional[float] = None
    abs_on: bool = False
    lock_on: bool = False
    material: str = "steel"


class PressureScale:
    """iRacing manda a pressão em bar: a barra vai de 0 ao maior valor visto na sessão (cada carro tem o seu)."""

    def __init__(self) -> None:
        self.max_bar = 0.0

    def frac(self, bar: Optional[float]) -> Optional[float]:
        if bar is None:
            return None
        self.max_bar = max(self.max_bar, bar)
        return bar / self.max_bar if self.max_bar > 0.5 else 0.0


def brake_view(snap: Optional[Snapshot], o: BrakeOpts, scale: Optional[PressureScale] = None) -> BrakeView:
    if snap is None or not snap.connected:
        return BrakeView()
    b, a, inp = snap.brakes, snap.aids, snap.inputs
    mat = material_for(car_class(snap), o.material)
    wheels = []
    if b is not None:
        for c in TIRE_CORNERS:
            t = (b.temps_c or {}).get(c)
            if b.pressure is not None:
                pr = b.pressure.get(c)
            else:
                pr = (scale or PressureScale()).frac((b.pressure_bar or {}).get(c))
            wheels.append(WheelView(c, t, temp_level(t, mat), pr))
    v = BrakeView(True, wheels, a.bias_front_pct if a else None, inp.brake if inp else None,
                  bool(inp and inp.abs_active), bool(inp and inp.lockup), mat)
    v.has_data = bool(wheels or v.bias is not None or v.pedal is not None)
    return v
