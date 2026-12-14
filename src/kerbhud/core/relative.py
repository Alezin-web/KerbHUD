"""Lógica do módulo RELATIVE (sem Qt, testável).

Calcula, a cada snapshot, os carros mais próximos à frente e atrás NA PISTA (não na
classificação), com:

* distância em metros (se o tamanho da pista for conhecido) e tempo estimado;
* tendência (aproximando / afastando) medida ao longo do tempo;
* cor do estado (favorável, atenção, alerta, neutro) e destaque de disputa direta.

Como o tempo é estimado (não é publicado pelo simulador para cada par de carros):
  - carro à frente: tempo = fração da volta que nos separa × meu tempo de volta;
  - carro atrás:    tempo = fração da volta × tempo de volta DELE (quanto ele leva
    para chegar em mim). Sem tempo de volta conhecido, mostramos só a distância.
O tempo de volta de referência é a estimativa do simulador, senão a melhor volta,
senão a última volta; nunca um valor inventado.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Optional

from . import alerts, baritems, numfmt
from .model import CarState, CarStatus, Snapshot
from .sessioninfo import SessionBar, build_session_bar
from .irating import IR_STYLES
from .standings import ir_deltas
from .textfmt import is_race

AHEAD_CHOICES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
FIGHT_CHOICES = (0.5, 1.0, 1.5)
DEFAULT_AHEAD, DEFAULT_BEHIND, DEFAULT_FIGHT_S = 3, 3, 1.0
FIGHT_DISTANCE_M = 25.0  # usado quando não há tempo de volta para estimar segundos
ALERT_S = 8.0  # alerta de tráfego multiclasse dentro desta janela
TREND_EPS_S = 0.03  # s/s: abaixo disso consideramos "estável"
TREND_EPS_M = 1.0  # m/s (quando só há distância)
TREND_WINDOW_S = 2.0
LAP_DIFF_CONFIRM = 3  # atualizações seguidas até aceitar mudança de volta (evita piscar na linha)

STATE_FAVORABLE, STATE_DANGER, STATE_ALERT, STATE_NEUTRAL = "favorable", "danger", "alert", "neutral"
EXCLUDED = (CarStatus.OUT, CarStatus.GARAGE, CarStatus.DISQUALIFIED)


PROX_CHOICES = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0)  # 0 = desligado
CLASS_WARN_CHOICES = (3.0, 6.0, 10.0)
RATE_FULL = 0.4  # s/s: a esta velocidade de aproximação a cor de "aproximando/afastando" fica no máximo
MAX_ROWS_SIDE = 10
ROW_EXTRA_RANGE = (-8, 24)
BLOCKS = ("num", "name", "license", "irating")  # blocos que a pessoa pode reordenar (posição e gap ficam fixos)
BLOCK_LABELS = (("num", "Número do carro"), ("name", "Nome do piloto"), ("license", "Licença"), ("irating", "iRating"))


def sanitize_blocks(raw) -> tuple:
    seen: list = []
    for k in (raw if isinstance(raw, (list, tuple)) else ()):
        if k in BLOCKS and k not in seen:
            seen.append(k)
    return tuple(seen) + tuple(k for k in BLOCKS if k not in seen)


TEMP_CHOICES = ("off", "track", "air", "both")


@dataclass(frozen=True)
class RelExtra:
    """Opções extras do Relative: proximidade, aproximação, classe mais rápida, cores, garagem, altura e ordem."""
    prox_ahead_s: float = 0.0  # linha acende quando o carro da frente está a menos de X s (0 = desligado)
    prox_behind_s: float = 0.0  # idem para o de trás
    prox_color: str = "orange"
    approach: bool = False  # véu na linha: aproximando / afastando, mais forte quanto mais rápido
    closing_color: str = "orange"
    receding_color: str = "cyan"
    class_warning: bool = False  # aviso de carro de classe mais rápida chegando por trás, com a distância
    class_warn_s: float = 6.0
    lapdiff_plus_color: str = "auto"  # cor do "+1L" (carro uma volta à frente) e do "-1L"
    lapdiff_minus_color: str = "auto"
    show_absent: bool = True  # carros na garagem/fora da pista, apagados, quando sobra espaço
    row_extra: int = 0  # altura a mais (ou a menos) de cada linha, sem mudar o tamanho do texto
    block_order: tuple = BLOCKS
    temps: str = "off"  # temperatura no rodapé: off | track | air | both
    alert: alerts.AlertOpts = alerts.AlertOpts()  # aviso na borda: bandeira + classe mais rápida
    header_items: tuple = baritems.RELATIVE_HEADER_DEFAULT  # itens do cabeçalho, na ordem (o último encosta na direita)
    footer_items: tuple = ("session", "time", "lap")  # itens do rodapé, na ordem (vazio = sem rodapé)


def get_rel_extra(options: dict) -> RelExtra:
    from .rowstyle import AUTO, PALETTE
    o = options if isinstance(options, dict) else {}

    def num(key, valid, default):
        try:
            v = float(o.get(key, default))
        except (TypeError, ValueError):
            return default
        return v if v in valid else default

    def col(key, default):
        v = o.get(key, default)
        return v if (v in PALETTE or (v == AUTO and default == AUTO)) else default

    try:
        extra = min(max(int(o.get("row_extra", 0)), ROW_EXTRA_RANGE[0]), ROW_EXTRA_RANGE[1])
    except (TypeError, ValueError):
        extra = 0
    return RelExtra(num("prox_ahead_s", PROX_CHOICES, 0.0), num("prox_behind_s", PROX_CHOICES, 0.0),
                    col("prox_color", "orange"), o.get("approach") is True, col("closing_color", "orange"),
                    col("receding_color", "cyan"), o.get("class_warning") is True,
                    num("class_warn_s", CLASS_WARN_CHOICES, 6.0), col("lapdiff_plus_color", AUTO),
                    col("lapdiff_minus_color", AUTO), o.get("show_absent", True) is not False, extra,
                    sanitize_blocks(o.get("block_order")), o.get("temps") if o.get("temps") in TEMP_CHOICES else "off",
                    alerts.get_alert_options(o),
                    baritems.parse_items(o.get("header_items"), baritems.RELATIVE_HEADER_DEFAULT),
                    baritems.parse_items(o.get("footer_items"), baritems.relative_footer_default(
                        o.get("show_race_time", True) is not False, o.get("show_lap", True) is not False,
                        o.get("temps") if o.get("temps") in TEMP_CHOICES else "off")))


@dataclass(frozen=True)
class RelativeOptions:
    ahead: int = DEFAULT_AHEAD
    behind: int = DEFAULT_BEHIND
    fight_s: float = DEFAULT_FIGHT_S
    show_irating: bool = True
    animations: bool = True  # linhas deslizam e piscam em ultrapassagens
    show_race_time: bool = True  # tempo de corrida no rodapé
    show_lap: bool = True  # volta atual/total no rodapé
    show_sr: bool = True  # SR (safety rating / licença no iRacing, Safety Rank no LMU)
    show_dr: bool = True  # DR (Driver Rank do LMU)
    compact: bool = False  # visual compacto/estreito: menos largura, nomes cortados com …, licença numa pílula só
    name_format: str = "full"  # nome do piloto: full "Alex Emanuel" | initial_first "A. Emanuel" | initial_last "Alex E."
    ir_style: str = "arrows"  # variação projetada de iRating: "arrows" (▲/▼) | "tinted" (pílula verde/vermelha com +36 / -50)
    adapt: bool = True  # o painel se ajusta à quantidade de pilotos (sem linhas em branco); desligado: tamanho fixo (à frente + eu + atrás)
    ir_anim: bool = True  # anima a variação projetada de iRating (número rola até o valor novo + pulso verde/vermelho)
    text: numfmt.TextFormat = numfmt.TextFormat()  # casas decimais, sinal, nome (aba "Textos")
    extra: RelExtra = RelExtra()

    @property
    def show_footer(self) -> bool:
        """Sem nenhum item no rodapé, ele inteiro some."""
        return bool(self.extra.footer_items)


def get_relative_options(options: dict) -> RelativeOptions:
    o = options if isinstance(options, dict) else {}

    def _int(key: str, default: int) -> int:
        try:
            return min(max(int(o.get(key, default)), 0), MAX_ROWS_SIDE)
        except (TypeError, ValueError):
            return default

    try:
        fight = float(o.get("fight_s", DEFAULT_FIGHT_S))
        fight = min(max(fight, 0.1), 5.0) if fight == fight else DEFAULT_FIGHT_S
    except (TypeError, ValueError):
        fight = DEFAULT_FIGHT_S
    return RelativeOptions(_int("ahead", DEFAULT_AHEAD), _int("behind", DEFAULT_BEHIND), fight,
                           o.get("show_irating", True) is not False, o.get("animations", True) is not False,
                           o.get("show_race_time", True) is not False, o.get("show_lap", True) is not False,
                           o.get("show_sr", True) is not False, o.get("show_dr", True) is not False,
                           o.get("compact", False) is True,
                           o.get("name_format", "full") if o.get("name_format", "full") in NAME_FORMATS else "full",
                           o.get("ir_style") if o.get("ir_style") in IR_STYLES else "arrows",
                           o.get("adapt", True) is not False,
                           o.get("ir_anim", True) is not False,
                           numfmt.get_text_format(o), get_rel_extra(o))


NAME_FORMATS = ("full", "initial_first", "initial_last")


def format_driver_name(name: str, fmt: str) -> str:
    """Formata o nome do piloto: "Alex Emanuel" (full), "A. Emanuel" (initial_first) ou "Alex E." (initial_last).
    Usa o primeiro nome e o último sobrenome; nome de uma palavra só fica como está."""
    parts = (name or "").split()
    if fmt not in ("initial_first", "initial_last") or len(parts) < 2:
        return name
    first, last = parts[0], parts[-1]
    if fmt == "initial_first":
        return f"{first[0].upper()}. {last}"
    return f"{first} {last[0].upper()}."


# ---- geometria do módulo ------------------------------------------------- #
HEADER_H, ROW_H, FOOTER_H, DESIGN_W = 36.0, 30.0, 34.0, 650.0
COMPACT_W = 470.0  # largura de projeto do visual compacto
NAME_FONT_PX = 18.0  # tamanho do nome do piloto (referência de legibilidade)


def relative_design_size(options: dict) -> tuple[float, float]:
    o = get_relative_options(options)
    left, top, right, bottom = alerts.alert_reserve(o.extra.alert)  # faixas do aviso na borda
    return ((COMPACT_W if o.compact else DESIGN_W) + o.text.name_extra + left + right,
            HEADER_H + (o.ahead + 1 + o.behind) * (ROW_H + o.extra.row_extra) + (FOOTER_H if o.show_footer else 0.0)
            + top + bottom)


# ---- modelo -------------------------------------------------------------- #
@dataclass
class RelativeEntry:
    car: CarState
    side: str  # "ahead" | "behind"
    delta_pct: float  # fração da volta na pista (positivo = à frente)
    distance_m: Optional[float]
    gap_s: Optional[float]  # sempre positivo (módulo); o sinal vem de `side`
    lap_diff: int  # voltas à frente (+) ou atrás (-) de mim na corrida
    trend: Optional[str]  # "closing" | "receding" | "steady" | None
    state: str  # favorable | danger | alert | neutral
    fight: bool
    same_class: bool
    faster_class: bool
    in_pit: bool
    finished_left: bool = False  # terminou a corrida e já saiu (iRacing): apagado, mas menos que quem abandonou
    present: bool = True  # False: carro fora da pista/da sessão, mostrado apagado e sem tempo (dado antigo)
    closing_rate: Optional[float] = None  # s/s (ou m/s sem tempo): positivo = aproximando, negativo = afastando

    @property
    def box(self) -> str:
        """Cor da caixa de gap: voltas de diferença têm prioridade (vermelho = uma volta à frente,
        azul = uma volta atrás), como nos relatives do iRacing; senão vale o estado da disputa."""
        if self.lap_diff > 0:
            return "lap_ahead"
        if self.lap_diff < 0:
            return "lap_behind"
        return self.state

    @property
    def gap_text(self) -> str:
        return self.gap_text_fmt(numfmt.TextFormat())

    def gap_text_fmt(self, tf: numfmt.TextFormat) -> str:
        if not self.present:
            return "—"  # o último valor conhecido não vale mais: não mostramos número velho
        sign = "-" if self.side == "ahead" else "+"
        if self.gap_s is not None:
            return numfmt.relative_gap(self.gap_s, self.side, tf)
        if self.distance_m is not None:
            return ("" if tf.gap_sign == "none" else sign) + f"{abs(self.distance_m):.0f} m"
        return "—"


@dataclass
class RelativeView:
    me: Optional[CarState] = None
    ahead: list[RelativeEntry] = field(default_factory=list)  # do mais distante ao mais próximo
    behind: list[RelativeEntry] = field(default_factory=list)  # do mais próximo ao mais distante
    uses_time: bool = False
    message: str = ""  # explica por que o painel está vazio
    bar: SessionBar = field(default_factory=SessionBar)  # SOF/incidentes (topo) e sessão/voltas (rodapé)
    ir_deltas: dict[int, int] = field(default_factory=dict)  # iRating projetado por carro (corrida)


def wrap_delta(delta: float) -> float:
    """Diferença de fração de volta no intervalo [-0.5, 0.5)."""
    return ((delta + 0.5) % 1.0) - 0.5


def class_pace(cars: list[CarState]) -> dict[Optional[str], float]:
    """Melhor volta real de cada classe, para saber qual é a mais rápida."""
    pace: dict[Optional[str], float] = {}
    for c in cars:
        if c.best_lap:
            pace[c.class_name] = min(c.best_lap, pace.get(c.class_name, c.best_lap))
    return pace


def _ref_lap(car: CarState) -> Optional[float]:
    return car.est_lap_time or car.best_lap or car.last_lap


class RelativeTracker:
    """Mantém o histórico necessário para tendência e para estabilizar a diferença de voltas."""

    def __init__(self) -> None:
        self._hist: dict[int, deque] = {}
        self._side: dict[int, str] = {}
        self._lap: dict[int, tuple[int, int, int]] = {}  # idx -> (valor estável, candidato, contagem)
        self._rate: dict[int, float] = {}

    def reset(self) -> None:
        self._hist.clear()
        self._side.clear()
        self._lap.clear()
        self._rate.clear()

    # ---- API ------------------------------------------------------------ #
    def update(self, snap: Snapshot, opts: RelativeOptions, now: Optional[float] = None) -> RelativeView:
        view = RelativeView()
        me = snap.player()
        if not snap.connected or me is None:
            view.message = "Aguardando dados"
            return view
        view.me = me
        view.bar = build_session_bar(snap)
        if is_race(snap.session.session_type):
            view.ir_deltas = ir_deltas(snap.cars)
        if me.lap_dist_pct is None:
            view.message = "Sem posição na pista"
            return view
        t = snap.timestamp if now is None else now
        length = snap.session.track_length_m
        pace = class_pace(snap.cars)
        my_pace = pace.get(me.class_name)
        my_ref = _ref_lap(me)

        on_track: list[tuple[float, CarState]] = []
        off_track: list[tuple[float, CarState]] = []  # garagem, abandono, saiu da sessão
        for c in snap.cars:
            if c.idx == me.idx or c.lap_dist_pct is None:
                continue
            d = wrap_delta(c.lap_dist_pct - me.lap_dist_pct)
            (off_track if (c.status in EXCLUDED or not c.in_session) else on_track).append((d, c))
        ahead = sorted((x for x in on_track if x[0] >= 0), key=lambda x: x[0])[: opts.ahead]
        behind = sorted((x for x in on_track if x[0] < 0), key=lambda x: -x[0])[: opts.behind]
        # Quem está na pista tem prioridade. Os espaços que sobrariam em branco são preenchidos com os carros
        # que não estão na pista, apagados (a lista não fica vazia, por exemplo quando todos saem da sessão).
        if opts.extra.show_absent:
            fill_a = sorted((x for x in off_track if x[0] >= 0), key=lambda x: x[0])[: opts.ahead - len(ahead)]
            fill_b = sorted((x for x in off_track if x[0] < 0), key=lambda x: -x[0])[: opts.behind - len(behind)]
        else:
            fill_a = fill_b = []

        shown: set[int] = set()
        entries_a = [self._entry(c, d, "ahead", me, length, my_ref, my_pace, pace, opts, t) for d, c in ahead]
        entries_b = [self._entry(c, d, "behind", me, length, my_ref, my_pace, pace, opts, t) for d, c in behind]
        for e in entries_a + entries_b:
            shown.add(e.car.idx)
        entries_a = sorted(entries_a + [self._absent(c, d, "ahead", me) for d, c in fill_a], key=lambda e: e.delta_pct)
        entries_b = sorted(entries_b + [self._absent(c, d, "behind", me) for d, c in fill_b],
                           key=lambda e: -e.delta_pct)
        # esquece o histórico de carros que saíram da janela
        for idx in list(self._hist):
            if idx not in shown:
                self._hist.pop(idx, None)
                self._side.pop(idx, None)
        view.ahead = list(reversed(entries_a))
        view.behind = entries_b
        view.uses_time = any(e.gap_s is not None for e in entries_a + entries_b)
        if not entries_a and not entries_b:
            view.message = "Sem outros carros na pista"
        return view

    # ---- internos ------------------------------------------------------- #
    @staticmethod
    def _absent(c: CarState, d: float, side: str, me: CarState) -> RelativeEntry:
        """Carro fora da pista ou da sessão: sem tempo, sem tendência, sem disputa; só presença apagada."""
        return RelativeEntry(c, side, d, None, None, 0, None, STATE_NEUTRAL, False, c.class_name == me.class_name,
                             False, False, present=False,
                             finished_left=c.status == CarStatus.FINISHED)

    def _stable_lap_diff(self, idx: int, raw: int) -> int:
        stable, cand, count = self._lap.get(idx, (raw, raw, LAP_DIFF_CONFIRM))
        if raw == stable:
            self._lap[idx] = (stable, raw, 0)
            return stable
        count = count + 1 if raw == cand else 1
        if count >= LAP_DIFF_CONFIRM:
            self._lap[idx] = (raw, raw, 0)
            return raw
        self._lap[idx] = (stable, raw, count)
        return stable

    def _trend(self, idx: int, side: str, magnitude: float, t: float, eps: float) -> Optional[str]:
        if self._side.get(idx) != side:  # ultrapassagem: o histórico antigo deixa de valer
            self._hist.pop(idx, None)
            self._side[idx] = side
        h = self._hist.setdefault(idx, deque())
        h.append((t, magnitude))
        while h and t - h[0][0] > TREND_WINDOW_S + 0.5:
            h.popleft()
        old = next((s for s in h if t - s[0] >= 0.6), None)  # amostra mais antiga com idade suficiente
        if old is None or t - old[0] <= 0:
            return None
        rate = (old[1] - magnitude) / (t - old[0])  # positivo = diminuindo (aproximando)
        self._rate[idx] = rate
        if rate > eps:
            return "closing"
        if rate < -eps:
            return "receding"
        return "steady"

    def _entry(self, c: CarState, d: float, side: str, me: CarState, length: Optional[float],
               my_ref: Optional[float], my_pace: Optional[float], pace: dict, opts: RelativeOptions,
               t: float) -> RelativeEntry:
        mag = abs(d)
        distance = d * length if length else None
        if side == "ahead":
            ref = my_ref or _ref_lap(c)
        else:
            ref = _ref_lap(c) or my_ref
        gap_s = mag * ref if ref else None

        total_c = (c.laps_completed or 0) + (c.lap_dist_pct or 0.0)
        total_me = (me.laps_completed or 0) + (me.lap_dist_pct or 0.0)
        raw = round(total_c - total_me - d) if (c.laps_completed is not None and me.laps_completed is not None) else 0
        lap_diff = self._stable_lap_diff(c.idx, int(raw))

        if gap_s is not None:
            trend = self._trend(c.idx, side, gap_s, t, TREND_EPS_S)
        else:
            trend = self._trend(c.idx, side, abs(distance) if distance is not None else mag, t,
                                TREND_EPS_M if distance is not None else TREND_EPS_M / 1000.0)

        same_class = c.class_name == me.class_name
        c_pace = pace.get(c.class_name)
        faster = bool(not same_class and c_pace and my_pace and c_pace < my_pace)
        slower = bool(not same_class and c_pace and my_pace and c_pace > my_pace)
        in_pit = c.status == CarStatus.PITS

        limit_ok = (gap_s is not None and gap_s <= opts.fight_s) or (gap_s is None and distance is not None
                                                                     and abs(distance) <= FIGHT_DISTANCE_M)
        fight = bool(same_class and lap_diff == 0 and limit_ok and not in_pit and me.status != CarStatus.PITS)

        state = STATE_NEUTRAL
        if side == "ahead":
            if trend == "closing":
                state = STATE_FAVORABLE
            if slower and trend == "closing" and gap_s is not None and gap_s <= ALERT_S:
                state = STATE_ALERT  # chegando em tráfego mais lento
        else:
            threat = lap_diff >= 0
            if threat and trend == "closing":
                state = STATE_DANGER
            elif trend == "receding":
                state = STATE_FAVORABLE
            if faster and gap_s is not None and gap_s <= ALERT_S and trend in ("closing", "steady"):
                state = STATE_ALERT  # carro de classe mais rápida vindo por trás
        return RelativeEntry(c, side, d, distance, gap_s, lap_diff, trend, state, fight, same_class,
                             faster, in_pit, closing_rate=self._rate.get(c.idx) if trend else None)
