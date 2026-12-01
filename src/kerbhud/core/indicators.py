"""Painel de INDICADORES (sem Qt, testável): faixas coloridas que acendem quando algo importa para o piloto.

Só acende com dado REAL do simulador; o que ele não informa nunca acende (o painel não adivinha):
START (luzes/pronto-preparar-vai), YELLOW (com a distância e o lado do carro sob amarela mais próximo, só LMU),
BLUE, FINISH, PIT REQ, PIT STOP, SPEEDING (nos boxes, acima do limite informado), REPAIRS (com o tempo),
LOW FUEL e TRAFFIC (distância do carro à frente e quantos carros estão a até 5 s e 10 s).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .fuel import FuelTracker
from .model import CarState, CarStatus, Snapshot

KEYS = ("start", "yellow", "blue", "finish", "dsq", "pit_req", "pit", "limiter", "speeding", "repairs", "fuel", "traffic")
LABELS = {"start": "START", "yellow": "YELLOW", "blue": "BLUE", "finish": "FINISH", "pit_req": "PIT REQ",
          "dsq": "DISQUALIFIED", "pit": "PIT STOP", "limiter": "LIMITER", "speeding": "SPEEDING", "repairs": "REPAIRS", "fuel": "LOW FUEL", "traffic": "TRAFFIC"}
#: (fundo, texto)
COLORS = {"start": ("#e8260c", "#ffffff"), "yellow": ("#f5e000", "#111111"), "blue": ("#0a9be8", "#ffffff"),
          "finish": ("#f4f4f5", "#111111"), "dsq": ("#111111", "#ff3b30"), "limiter": ("#e8260c", "#ffffff"),
          "pit_req": ("#2e8b0a", "#ffffff"), "pit": ("#22d32a", "#111111"),
          "speeding": ("#e8950c", "#111111"), "repairs": ("#e8950c", "#111111"), "fuel": ("#d86a0a", "#111111"),
          "traffic": ("#4a3fe0", "#ffffff")}
MODES = ("lit", "all")
ROW_H, ROW_GAP, PAD = 24.0, 2.0, 0.0
FADE_S = 0.35  # tempo do fade de entrada/saída de cada faixa
DESIGN_W = 240.0
DEFAULT_MAX_ROWS = 4
LOW_FUEL_LAPS = 3.0
YELLOW_AHEAD_M = 500.0  # amarela à frente: até aqui
YELLOW_BEHIND_M = 50.0  # amarela atrás: até aqui (0 = não mostrar)
PIT_KEEP_S = 5.0  # depois de sair dos boxes, o tempo de box e o aviso de excesso ficam em destaque
SPEEDING_TOL_KPH = 1.0
REJOIN_S = 10.0  # depois de sair dos boxes, o TRAFFIC avisa do carro que vem de trás
TRAFFIC_RANGE_M = 400.0
GO_SHOW_S = 4.0
SIDE_MIN_M = 3.0  # lateral menor que isso: "na frente", sem lado


@dataclass
class Indicator:
    key: str
    lit: bool = False
    detail: str = ""

    @property
    def label(self) -> str:
        return LABELS[self.key]


def get_mode(options: dict) -> str:
    v = options.get("mode") if isinstance(options, dict) else None
    return v if v in MODES else "lit"


def enabled_keys(options: dict) -> list[str]:
    o = options if isinstance(options, dict) else {}
    return [k for k in KEYS if o.get(f"ind_{k}", True) is not False]


def max_rows(options: dict) -> int:
    try:
        return min(max(int(options.get("max_rows", DEFAULT_MAX_ROWS)), 1), len(KEYS))
    except (TypeError, ValueError, AttributeError):
        return DEFAULT_MAX_ROWS


def row_count(options: dict) -> int:
    return max(1, len(enabled_keys(options))) if get_mode(options) == "all" else min(max_rows(options), max(1, len(enabled_keys(options))))


def indicators_design_size(options: dict) -> tuple[float, float]:
    return DESIGN_W, row_count(options) * (ROW_H + ROW_GAP) - ROW_GAP + 2 * PAD


def _ahead_m(me: CarState, other: CarState, track_len: float) -> Optional[float]:
    if me.lap_dist_pct is None or other.lap_dist_pct is None or not track_len:
        return None
    return ((other.lap_dist_pct - me.lap_dist_pct) % 1.0) * track_len


def _opt_num(options: dict, key: str, default: float, lo: float, hi: float) -> float:
    try:
        v = float(options.get(key, default))
    except (TypeError, ValueError, AttributeError):
        return default
    return min(max(v, lo), hi) if v == v else default


def yellow_detail(snap: Snapshot, me: Optional[CarState], options: Optional[dict] = None) -> str:
    """Distância do carro sob amarela mais próximo: à frente (até 500 m) com o lado, quando dá para saber ("<250m" =
    à esquerda, "230m>" = à direita); atrás (até 50 m) com o sinal "-". Só o LMU diz quais carros estão sob amarela."""
    o = options or {}
    ahead_max = _opt_num(o, "yellow_ahead_m", YELLOW_AHEAD_M, 50.0, 3000.0)
    behind_max = _opt_num(o, "yellow_behind_m", YELLOW_BEHIND_M, 0.0, 500.0)
    tl = snap.session.track_length_m
    if me is None or not tl:
        return ""
    best, best_d, behind = None, None, None
    for c in snap.cars:
        if c.idx == me.idx or not c.under_yellow or c.status not in (CarStatus.RUNNING, CarStatus.OUT):
            continue
        d = _ahead_m(me, c, tl)
        if d is None:
            continue
        if 0 < d <= ahead_max and (best_d is None or d < best_d):
            best, best_d = c, d
        back = tl - d
        if behind_max and 0 < back <= behind_max and (behind is None or back < behind):
            behind = back
    if best is None:  # a amarela à frente tem prioridade sobre a de trás
        return f"-{behind:.0f}m" if behind is not None else ""
    txt = f"{best_d:.0f}m"
    if snap.pose is not None and None not in (me.world_x, me.world_z, best.world_x, best.world_z):
        dx, dz = best.world_x - me.world_x, best.world_z - me.world_z
        lateral = dx * snap.pose.left[0] + dz * snap.pose.left[1]  # >0 = à minha esquerda
        if abs(lateral) >= SIDE_MIN_M:
            return f"<{txt}" if lateral > 0 else f"{txt}>"
    return txt


def traffic_detail(snap: Snapshot, me: Optional[CarState]) -> Optional[str]:
    """Distância do carro à frente (m) e quantos carros estão a até 5 s e 10 s (dos dois lados); None = nada perto."""
    tl = snap.session.track_length_m
    if me is None or me.lap_dist_pct is None or not tl or me.status != CarStatus.RUNNING:
        return None
    ahead, n5, n10 = None, 0, 0
    for c in snap.cars:
        if c.idx == me.idx or c.lap_dist_pct is None or c.status != CarStatus.RUNNING or not c.in_session:
            continue
        d = _ahead_m(me, c, tl)
        if d is None:
            continue
        if d <= TRAFFIC_RANGE_M and (ahead is None or d < ahead):
            ahead = d
        lap_t = me.est_lap_time or c.est_lap_time
        if lap_t:
            dp = abs(((c.lap_dist_pct - me.lap_dist_pct + 0.5) % 1.0) - 0.5)
            gap = dp * lap_t
            n5 += gap <= 5.0
            n10 += gap <= 10.0
    if ahead is None and not n10:
        return None
    parts = [f"{ahead:.0f}m" if ahead is not None else "-", f"≤5s:{n5}", f"≤10s:{n10}"]
    return "  ".join(parts)


def incoming_gap_s(snap: Snapshot, me: Optional[CarState]) -> Optional[float]:
    """Tempo até o carro que vem de TRÁS chegar onde você está (ao sair dos boxes: cuidado com quem passa em velocidade).
    Calculado pela posição na pista e pelo tempo de volta; None = sem carro vindo ou sem dados."""
    if me is None or me.lap_dist_pct is None:
        return None
    best = None
    for c in snap.cars:
        if c.idx == me.idx or c.lap_dist_pct is None or c.status != CarStatus.RUNNING or not c.in_session:
            continue
        lap_t = me.est_lap_time or c.est_lap_time
        if not lap_t:
            continue
        behind = (me.lap_dist_pct - c.lap_dist_pct) % 1.0  # fração da volta que o carro está atrás de mim
        gap = behind * lap_t
        if gap <= 15.0 and (best is None or gap < best):
            best = gap
    return best


def nearest_behind_class(snap: Snapshot, me: Optional[CarState]) -> str:
    """Classe (até 4 letras) do carro mais próximo ATRÁS de você: é quem provavelmente pede passagem (estimativa)."""
    tl = snap.session.track_length_m
    if me is None or not tl:
        return ""
    best = None
    for c in snap.cars:
        if c.idx == me.idx or c.lap_dist_pct is None or c.status != CarStatus.RUNNING or not c.class_name:
            continue
        back = ((me.lap_dist_pct or 0.0) - c.lap_dist_pct) % 1.0
        if best is None or back < best[0]:
            best = (back, c.class_name)
    return best[1][:4].upper() if best and best[0] * tl <= 300.0 else ""


def _mmss(secs: float) -> str:
    secs = max(0, int(round(secs)))
    return f"{secs // 60}:{secs % 60:02d}"


class IndicatorTracker:
    def __init__(self) -> None:
        self._fuel = FuelTracker()
        self._start_seen = False
        self._go_until = 0.0
        self._pit_since: Optional[float] = None
        self._pit_total: Optional[float] = None
        self._pit_out_at = -1e9
        self._over_max = 0.0
        self._over_s = 0.0
        self._last_t: Optional[float] = None
        self._blue_since: Optional[float] = None
        self._yellow_since: Optional[float] = None

    def update(self, snap: Optional[Snapshot], now: float, options: Optional[dict] = None) -> list[Indicator]:
        o = options if isinstance(options, dict) else {}
        out = {k: Indicator(k) for k in KEYS}
        dt = 0.0 if self._last_t is None else min(max(now - self._last_t, 0.0), 1.0)
        self._last_t = now
        if snap is None or not snap.connected:
            self._start_seen = False
            self._pit_since = None
            return list(out.values())
        s, flags = snap.session, snap.session.flags
        me = snap.player()
        driving = snap.driving is not False and not snap.in_garage

        # START: luzes (LMU) ou pronto/preparar/vai (iRacing); depois da largada, "GO" por alguns segundos
        phase = s.start_phase
        if phase == "lights" and s.start_lights:
            lit, total = s.start_lights
            out["start"] = Indicator("start", True, "●" * lit + "○" * max(0, total - lit))
        elif phase in ("ready", "set", "go"):
            out["start"] = Indicator("start", True, phase.upper())
        if phase is not None:
            self._start_seen = True
        elif self._start_seen:
            self._start_seen = False
            if "green" in flags:
                self._go_until = now + GO_SHOW_S
        if not out["start"].lit and now < self._go_until:
            out["start"] = Indicator("start", True, "GO")

        if "yellow" in flags or "caution" in flags:
            detail = yellow_detail(snap, me, o) if "yellow" in flags else ""
            if self._yellow_since is None:
                self._yellow_since = now
            detail = detail or ("FCY" if "caution" in flags and "yellow" not in flags else "")
            # há quanto tempo a bandeira está de pé (o jogo não diz quando ela acaba)
            out["yellow"] = Indicator("yellow", True, f"{detail} {now - self._yellow_since:.0f}s".strip())
        else:
            self._yellow_since = None
        if "blue" in flags:  # há quanto tempo a azul está acesa e a classe de quem vem atrás (estimativa)
            if self._blue_since is None:
                self._blue_since = now
            cls = nearest_behind_class(snap, me)
            out["blue"] = Indicator("blue", True, f"{cls} {now - self._blue_since:.0f}s".strip())
        else:
            self._blue_since = None
        if "checkered" in flags:
            out["finish"].lit = True
        if "disqualify" in flags or (me is not None and me.status == CarStatus.DISQUALIFIED):
            out["dsq"].lit = True
        if snap.pit_request:
            out["pit_req"].lit = True

        # boxes: relógio de box (fica em destaque um tempo depois de sair), limitador e excesso de velocidade
        in_pit = me is not None and me.status == CarStatus.PITS
        limit = s.pit_limit_kph or (_opt_num(o, "pit_limit_kph", 0.0, 0.0, 200.0) or None)
        speed = snap.inputs.speed_kmh if snap.inputs is not None else None
        if in_pit:
            if self._pit_since is None:
                self._pit_since, self._over_max, self._over_s = now, 0.0, 0.0
            self._pit_total = now - self._pit_since
            out["pit"] = Indicator("pit", True, _mmss(self._pit_total))
            if limit and speed is not None and speed > limit + SPEEDING_TOL_KPH:
                self._over_max = max(self._over_max, speed - limit)
                self._over_s += dt
        elif self._pit_since is not None:  # acabou de sair
            self._pit_since = None
            self._pit_out_at = now
        since_out = now - self._pit_out_at
        if not in_pit and since_out < PIT_KEEP_S and self._pit_total is not None:
            out["pit"] = Indicator("pit", True, _mmss(self._pit_total))
        if snap.inputs is not None and snap.inputs.pit_limiter is True:
            out["limiter"] = Indicator("limiter", True, f"{speed:.0f} km/h" if speed is not None else "")
        if self._over_max > 0 and (in_pit or since_out < PIT_KEEP_S):
            out["speeding"] = Indicator("speeding", True, f"+{self._over_max:.0f} km/h  {self._over_s:.0f}s")
        d = snap.damage
        if d is not None and d.repair_required_s is not None and d.repair_required_s > 0.05:
            out["repairs"] = Indicator("repairs", True, _mmss(d.repair_required_s))

        view = self._fuel.update(snap)
        m = view.fuel or view.energy
        low_laps = _opt_num(o, "low_fuel_laps", LOW_FUEL_LAPS, 1.0, 10.0)
        if m is not None and driving and m.laps_left is not None and m.laps_left <= low_laps:
            out["fuel"] = Indicator("fuel", True, f"{m.laps_left:.1f}")
        if driving:
            gap = incoming_gap_s(snap, me) if (in_pit or since_out < REJOIN_S) and me is not None else None
            if gap is not None:  # saindo dos boxes: tempo até o carro que vem de trás chegar
                out["traffic"] = Indicator("traffic", True, f"▲ {gap:.1f}s")
            elif not in_pit:
                t = traffic_detail(snap, me)
                if t:
                    out["traffic"] = Indicator("traffic", True, t)
        return list(out.values())


def visible_rows(inds: list[Indicator], options: dict) -> list[Indicator]:
    """O que o painel desenha: "lit" = só os acesos (até `max_rows`, na ordem de prioridade); "all" = todos os ligados."""
    on = set(enabled_keys(options))
    rows = [i for i in inds if i.key in on]
    if get_mode(options) == "all":
        return rows
    return [i for i in rows if i.lit][:max_rows(options)]
