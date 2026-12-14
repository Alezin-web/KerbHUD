"""Módulo MOTOR + HÍBRIDO (sem Qt, testável): conversão do que cada simulador publica, cores das temperaturas,
histórico da bateria e o tamanho do desenho.

* iRacing: WaterTemp, OilTemp, OilPress, FuelPress, Voltage, ManifoldPress, EngineWarnings (bits); híbrido (GTP):
  EnergyERSBatteryPct, PowerMGU_K, EnergyMGU_KLapDeployPct, dcMGUKDeployMode, dcMGUKRegenGain. VERIFICAR no jogo.
* LMU: mEngineWaterTemp, mEngineOilTemp, mTurboBoostPressure, mOverheating, mMotorMap/Max; híbrido (Hypercar):
  mBatteryChargeFraction / mStateOfCharge, mElectricBoostMotorTorque/RPM/State/Temperature/WaterTemperature, mRegen.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Optional

from .model import EngineState, HybridState, Snapshot


def _num(v) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _temp(v) -> Optional[float]:
    f = _num(v)
    return f if f is not None and -30.0 < f < 250.0 and f != 0.0 else None


def _pos(v, hi: float) -> Optional[float]:
    f = _num(v)
    return f if f is not None and 0.0 < f < hi else None


def _pct(v) -> Optional[float]:
    f = _num(v)
    if f is None or f < 0:
        return None
    f = f * 100.0 if f <= 1.0 else f
    return min(f, 100.0) if f <= 100.5 else None


# EngineWarnings do iRacing (bits)
IR_WARN = {0x01: "water", 0x02: "fuel_press", 0x04: "oil_press", 0x08: "stalled", 0x20: "rev_limit", 0x40: "oil_temp"}


def iracing_engine(water, oil, oil_press, fuel_press, voltage, manifold, warnings) -> Optional[EngineState]:
    w = int(warnings) if isinstance(warnings, (int, float)) and math.isfinite(warnings) else 0
    st = EngineState(water_c=_temp(water), oil_c=_temp(oil), oil_press_bar=_pos(oil_press, 50.0),
                     fuel_press_bar=_pos(fuel_press, 50.0), voltage=_pos(voltage, 60.0), boost_bar=_pos(manifold, 10.0),
                     warnings=tuple(name for bit, name in IR_WARN.items() if w & bit))
    return st if any(v is not None for v in (st.water_c, st.oil_c, st.oil_press_bar, st.voltage)) else None


def iracing_hybrid(soc, power_w, lap_deploy_pct, deploy_mode, regen_gain) -> Optional[HybridState]:
    s = _pct(soc)
    p = _num(power_w)
    if s is None and p is None:
        return None
    kw = p / 1000.0 if p is not None else None
    return HybridState(soc_pct=s, power_kw=kw, state=power_state(kw), lap_deploy_left_pct=_pct(lap_deploy_pct),
                       deploy_mode=_num(deploy_mode), regen_gain=_num(regen_gain))


def lmu_engine(water, oil, boost, overheating, motor_map, motor_map_max) -> Optional[EngineState]:
    mm, mx = _num(motor_map), _num(motor_map_max)
    st = EngineState(water_c=_temp(water), oil_c=_temp(oil), boost_bar=_pos(boost, 10.0),
                     map=int(mm) if (mx and mm is not None) else None, map_max=int(mx) if mx else None,  # VERIFICAR (0 ou 1 é o 1º?)
                     warnings=("overheat",) if overheating else ())
    return st if any(v is not None for v in (st.water_c, st.oil_c, st.boost_bar)) else None


def lmu_hybrid(charge_frac, soc, torque, rpm, state, motor_temp, motor_water, regen) -> Optional[HybridState]:
    """`state`: 0 = sem motor elétrico, 1 = parado, 2 = entregando, 3 = recuperando (VERIFICAR)."""
    st = _num(state)
    if st is None or int(st) == 0:
        return None
    s = _pct(soc) if _pct(soc) is not None else _pct(charge_frac)
    t, r = _num(torque), _num(rpm)
    kw = abs(t * r * 2 * math.pi / 60.0 / 1000.0) if (t is not None and r is not None) else None
    name = {2: "deploy", 3: "regen"}.get(int(st), "idle")
    if kw is not None:
        kw = -kw if name == "regen" else (kw if name == "deploy" else 0.0)
    return HybridState(soc_pct=s, power_kw=kw, state=name, motor_temp_c=_temp(motor_temp),
                       motor_water_c=_temp(motor_water), regen_level=_num(regen))


def power_state(kw: Optional[float]) -> Optional[str]:
    if kw is None:
        return None
    return "deploy" if kw > 2.0 else ("regen" if kw < -2.0 else "idle")


# ---- temperaturas ---------------------------------------------------------- #
#: (frio abaixo de, quente acima de, muito quente acima de) em °C
LIMITS = {"water": (70.0, 105.0, 115.0), "oil": (80.0, 125.0, 135.0), "motor": (20.0, 90.0, 120.0)}


def temp_level(kind: str, t: Optional[float]) -> str:
    if t is None:
        return "none"
    cold, hot, over = LIMITS[kind]
    if t < cold:
        return "cold"
    if t <= hot:
        return "ok"
    return "hot" if t <= over else "over"


WARN_TEXT = {"water": "ÁGUA QUENTE", "oil_temp": "ÓLEO QUENTE", "oil_press": "PRESSÃO DO ÓLEO",
             "fuel_press": "PRESSÃO DO COMBUSTÍVEL", "stalled": "MOTOR APAGOU", "overheat": "SUPERAQUECIMENTO",
             "rev_limit": "LIMITADOR DE GIRO"}


# ---- histórico da bateria ---------------------------------------------------- #
class SocHistory:
    """Carga da bateria nos últimos segundos (para o gráfico) — com a potência para colorir deploy/regen."""

    def __init__(self, seconds: float = 90.0) -> None:
        self.seconds = seconds
        self.points: deque = deque()  # (t, soc, kw)
        self._sid = None

    def update(self, snap: Optional[Snapshot]) -> None:
        if snap is None or not snap.connected or snap.hybrid is None or snap.hybrid.soc_pct is None:
            return
        sid = (snap.sim, snap.session.session_type, snap.session.track_name)
        if sid != self._sid:
            self.points.clear()
            self._sid = sid
        t = float(snap.timestamp)
        if self.points and t <= self.points[-1][0]:
            if t < self.points[-1][0] - 1.0:
                self.points.clear()  # o relógio voltou (replay): recomeça
            else:
                return
        self.points.append((t, snap.hybrid.soc_pct, snap.hybrid.power_kw or 0.0))
        while self.points and t - self.points[0][0] > self.seconds:
            self.points.popleft()


# ---- opções e tamanho --------------------------------------------------- #
ITEMS = ("engine", "hybrid", "graph")
ITEM_LABELS = {"engine": "Motor (água, óleo, pressões, turbo, avisos)", "hybrid": "Híbrido (bateria, deploy/regen)",
               "graph": "Gráfico da bateria"}
GRAPH_CHOICES = (30, 60, 90, 120)


@dataclass(frozen=True)
class PowerOpts:
    items: tuple = ITEMS
    temp_unit: str = "c"
    graph_s: int = 60


def get_power_options(o: dict) -> PowerOpts:
    o = o if isinstance(o, dict) else {}
    items = tuple(k for k in ITEMS if (o[f"p_{k}"] if isinstance(o.get(f"p_{k}"), bool) else True))
    unit = o.get("temp_unit") if o.get("temp_unit") in ("c", "f") else "c"
    try:
        g = int(o.get("graph_s", 60))
    except (TypeError, ValueError):
        g = 60
    return PowerOpts(items, unit, g if g in GRAPH_CHOICES else 60)


W = 320.0
TOP, HEAD = 3.0, 30.0
WARN_H = 26.0
ENGINE_H = 78.0
HYB_H = 150.0  # rótulo + bateria + potência + duas linhas de ajustes
GRAPH_H = 74.0


@dataclass(frozen=True)
class Sections:
    engine: bool = False
    warn: bool = False
    hybrid: bool = False
    graph: bool = False

    @property
    def empty(self) -> bool:
        return not (self.engine or self.hybrid)


def sections(snap: Optional[Snapshot], o: PowerOpts) -> Sections:
    if snap is None or not snap.connected:
        return Sections()
    eng = "engine" in o.items and snap.engine is not None
    hyb = "hybrid" in o.items and snap.hybrid is not None
    return Sections(eng, eng and bool(snap.engine.warnings), hyb,
                    hyb and "graph" in o.items and snap.hybrid.soc_pct is not None)


def height(sec: Sections) -> float:
    h = TOP + HEAD
    h += WARN_H if sec.warn else 0.0
    h += ENGINE_H if sec.engine else 0.0
    h += HYB_H if sec.hybrid else 0.0
    h += GRAPH_H if sec.graph else 0.0
    return h + 8.0


def powertrain_design_size(options: dict) -> tuple[float, float]:
    o = get_power_options(options)
    return W, height(Sections("engine" in o.items, "engine" in o.items, "hybrid" in o.items,
                              "hybrid" in o.items and "graph" in o.items))


def fmt_temp(c: Optional[float], unit: str) -> str:
    if c is None:
        return "-"
    return f"{c * 9 / 5 + 32:.0f}°F" if unit == "f" else f"{c:.0f}°C"
