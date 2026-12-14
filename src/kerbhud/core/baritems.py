"""Itens do cabeçalho e do rodapé (Standings e Relative): a pessoa escolhe quais aparecem e em que ordem.

Sem Qt. Cada item vira (rótulo curto, valor) a partir do Snapshot; o que o simulador não informa não aparece (o item
some sozinho, sem ocupar espaço). A ordem é a da lista salva nas opções do módulo."""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Callable, Iterable, Optional

from .caraids import format_time_of_day
from .model import Snapshot
from .sessioninfo import SessionBar
from .textfmt import format_laptime
from .weather import format_temp

# chaves (as antigas do Standings ficam iguais: "time" = relógio da sessão, "track" = temperatura da pista)
ITEMS = ("session", "time", "sof", "incidents", "lap", "count", "air", "track", "humidity", "oil", "tc", "abs", "bias",
         "best", "last", "my_ir", "local_time", "track_time", "leader_lap", "circuit", "grip")

LABELS = {  # nomes na janela Config
    "session": "Sessão (RACE, QUALIFY...)", "time": "Relógio (tempo da sessão)", "sof": "SOF da sessão",
    "incidents": "Incidentes (X)", "lap": "Volta", "count": "Quantidade de pilotos", "air": "Temperatura do ar",
    "track": "Temperatura da pista", "humidity": "Umidade (só iRacing)", "oil": "Óleo (temperatura)",
    "tc": "TC (controle de tração)", "abs": "ABS", "bias": "Brake Bias (balanço de freio)", "best": "Melhor volta",
    "last": "Última volta", "my_ir": "Meu iRating (só iRacing)", "local_time": "Hora local",
    "track_time": "Hora da pista", "leader_lap": "Volta do líder", "circuit": "Circuito",
    "grip": "Grip (borracha na pista)",
}

SHORT = {  # rótulo curto desenhado antes do valor ("" = só o valor)
    "session": "", "time": "", "sof": "SOF", "incidents": "", "lap": "Lap", "count": "", "air": "Air", "track": "Trk",
    "humidity": "Hum", "oil": "Oil", "tc": "TC", "abs": "ABS", "bias": "BB", "best": "Best", "last": "Last",
    "my_ir": "iR", "local_time": "Local", "track_time": "Pista", "leader_lap": "Líder", "circuit": "", "grip": "Grip",
}

#: itens com desenho próprio: "x" = ícone de incidentes colado ao número; "helmet" = capacete + número de pilotos
KIND = {"incidents": "x", "count": "helmet"}

STANDINGS_HEADER_DEFAULT = ("time", "incidents", "lap", "count")
STANDINGS_FOOTER_DEFAULT: tuple = ()
RELATIVE_HEADER_DEFAULT = ("sof", "incidents")


@dataclass(frozen=True)
class BarItem:
    key: str
    label: str  # curto ("SOF", "Oil"); vazio = só o valor
    value: str
    kind: str = "text"  # "text" | "x" | "helmet"


def parse_items(raw, default: tuple, legacy_order: tuple = ITEMS) -> tuple:
    """Lista salva -> itens na ordem (desconhecidos e repetidos saem). Aceita também o formato antigo {item: ligado}
    (cabeçalho do Standings), que vira a lista na ordem de sempre."""
    if isinstance(raw, dict):
        return tuple(k for k in legacy_order if (raw[k] if isinstance(raw.get(k), bool) else k in default))
    if not isinstance(raw, (list, tuple)):
        return tuple(default)
    out: list = []
    for k in raw:
        if k in ITEMS and k not in out:
            out.append(k)
    return tuple(out)


def relative_footer_default(show_race_time: bool, show_lap: bool, temps: str) -> tuple:
    """Rodapé do Relative de quem nunca mexeu na lista: igual ao de antes (sessão + tempo, temperaturas, volta)."""
    out = ["session"]
    if show_race_time:
        out.append("time")
    if temps in ("track", "both"):
        out.append("track")
    if temps in ("air", "both"):
        out.append("air")
    if show_lap:
        out.append("lap")
    return tuple(out) if len(out) > 1 else ()  # sem tempo, volta e temperaturas o rodapé sumia


def _level(v: Optional[float]) -> Optional[str]:
    if v is None:
        return None
    return f"{int(round(v))}" if abs(v - round(v)) < 0.05 else f"{v:.1f}"


def _leader_lap(snap: Snapshot) -> Optional[str]:
    leader = min((c for c in snap.cars if c.position and c.in_session), key=lambda c: c.position, default=None)
    if leader is None or leader.laps_completed is None:
        return None
    cur = max(int(leader.laps_completed), 0) + 1
    total = snap.session.laps_total
    if total and cur > total:
        cur = total
    return f"{cur}/{total}" if total else f"{cur}"


def item_value(key: str, snap: Optional[Snapshot], bar: SessionBar, unit: str = "c",
               now: Optional[Callable[[], _dt.datetime]] = None) -> Optional[BarItem]:
    """Item pronto para desenhar, ou None quando não há o dado (o simulador não informa / ainda não existe)."""
    if snap is None:
        return None
    w, a, s = snap.weather, snap.aids, snap.session
    me = snap.player()
    value: Optional[str] = None
    if key == "session":
        value = bar.name or None
    elif key == "time":
        value = bar.time_text or None
    elif key == "sof":
        value = bar.sof_text or None
    elif key == "incidents":
        value = bar.incidents_text or None
    elif key == "lap":
        value = bar.lap_text or None
    elif key == "count":
        value = str(bar.cars_count) if bar.cars_count else None
    elif key == "air":
        value = format_temp(w.air_c, unit) if w and w.air_c is not None else None
    elif key == "track":
        value = format_temp(w.track_c, unit) if w and w.track_c is not None else None
    elif key == "humidity":
        value = f"{w.humidity_pct:.0f}%" if w and w.humidity_pct is not None else None
    elif key == "oil":
        value = format_temp(a.oil_c, unit) if a and a.oil_c is not None else None
    elif key == "tc":
        value = _level(a.tc) if a else None
    elif key == "abs":
        value = _level(a.abs) if a else None
    elif key == "bias":
        value = f"{a.bias_front_pct:.1f}%" if a and a.bias_front_pct is not None else None
    elif key == "best":
        value = format_laptime(me.best_lap) if me and me.best_lap and me.best_lap > 0 else None
    elif key == "last":
        value = format_laptime(me.last_lap) if me and me.last_lap and me.last_lap > 0 else None
    elif key == "my_ir":
        value = str(snap.profile.irating) if snap.profile.irating else None
    elif key == "local_time":
        value = (now or _dt.datetime.now)().strftime("%H:%M")
    elif key == "track_time":
        value = format_time_of_day(s.time_of_day_s) or None
    elif key == "leader_lap":
        value = _leader_lap(snap)
    elif key == "circuit":
        value = s.track_name or None
    elif key == "grip":
        value = s.grip or None
    if not value:
        return None
    return BarItem(key, SHORT.get(key, ""), value, KIND.get(key, "text"))


def bar_items(keys: Iterable[str], snap: Optional[Snapshot], bar: SessionBar, unit: str = "c",
              now: Optional[Callable[[], _dt.datetime]] = None) -> list[BarItem]:
    out = []
    for k in keys:
        it = item_value(k, snap, bar, unit, now)
        if it is not None:
            out.append(it)
    return out
