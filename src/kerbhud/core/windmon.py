"""Monitor de CLIMA E VENTO (sem Qt, testável): vento em relação ao carro, itens de clima e o tamanho do desenho.

Vento: guardamos de ONDE ele vem em graus a partir do bico do carro (sentido horário: 0 = de frente, 90 = da direita,
180 = de trás, 270 = da esquerda). A seta da bússola mostra para onde o ar ESTÁ INDO (o oposto).
* iRacing: WindVel (m/s), WindDir (rad, de onde vem, a partir do norte) e YawNorth (rad, rumo do carro a partir do
  norte). VERIFICAR no jogo o sentido dos ângulos.
* LMU: mWind (vetor no mundo, m/s, para onde o ar vai) e a orientação do carro (frente/esquerda no mundo). Não há norte
  no LMU: a bússola com pontos cardeais só funciona no iRacing.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from .caraids import _num
from .model import PlayerPose, Snapshot

DESIGNS = ("classic", "bar")
COMPASS = ("arrow", "cardinal")
WIND_UNITS = ("kmh", "ms", "mph")
ITEMS = ("track", "rain", "air", "humidity", "grip", "sky", "wet", "wind")  # a ordem do desenho (de cima para baixo)
ITEM_LABELS = {
    "wind": "Vento (bússola e velocidade)", "air": "Temperatura do ar", "track": "Temperatura da pista",
    "humidity": "Umidade (só iRacing)", "rain": "Chuva", "wet": "Pista molhada", "sky": "Céu",
    "grip": "Grip (borracha na pista)",
}
ITEM_SHORT = {"air": "TEMP DO AR", "track": "TEMP DA PISTA", "humidity": "UMIDADE", "rain": "CHUVA",
              "wet": "PISTA MOLHADA", "sky": "CÉU", "grip": "BORRACHA", "wind": "VENTO"}
DEFAULT_ITEMS = ("track", "rain", "air", "humidity", "grip", "wet", "wind")  # o céu começa desligado (a chuva já tem ícone)
ROW_ITEMS = ("air", "humidity", "grip", "sky")  # itens de uma linha (rótulo à esquerda, valor à direita)
SKY_TEXT = {"clear": "Limpo", "partly": "Poucas nuvens", "cloudy": "Nublado", "overcast": "Encoberto", "rain": "Chuva"}
SIZE_RANGE = (40, 200)
BG_RANGE = (0, 100)
DATA_RANGE = (10, 100)
DEFAULT_BG = 82  # o mesmo fundo dos outros módulos
RAIN_NOW_PCT = 5.0  # a partir daqui o ícone é de chuva


def _norm(deg: float) -> float:
    return deg % 360.0


def iracing_wind(vel, wind_dir, yaw_north) -> tuple[Optional[float], Optional[float], Optional[float]]:
    """(m/s, de onde vem relativo ao bico, rumo do carro a partir do norte)."""
    v, d, y = _num(vel), _num(wind_dir), _num(yaw_north)
    if v is None or v < 0:
        return None, None, None
    heading = _norm(math.degrees(y)) if y is not None else None
    rel = _norm(math.degrees(d) - heading) if (d is not None and heading is not None) else None
    return v, rel, heading


def lmu_wind(wind_xz, pose: Optional[PlayerPose]) -> tuple[Optional[float], Optional[float]]:
    """(m/s, de onde vem relativo ao bico). `wind_xz` é para onde o ar vai, no mundo (plano x/z)."""
    if wind_xz is None:
        return None, None
    wx, wz = _num(wind_xz[0]), _num(wind_xz[1])
    if wx is None or wz is None:
        return None, None
    speed = math.hypot(wx, wz)
    if pose is None or speed < 1e-3:
        return speed, None
    fwd = wx * pose.forward[0] + wz * pose.forward[1]
    left = wx * pose.left[0] + wz * pose.left[1]
    flow = math.degrees(math.atan2(-left, fwd))  # para onde o ar vai, horário a partir do bico
    return speed, _norm(flow + 180.0)


WIND_FROM = ("de frente", "da frente à direita", "da direita", "de trás à direita", "de trás", "de trás à esquerda",
             "da esquerda", "da frente à esquerda")


def wind_kind(rel_deg: Optional[float]) -> str:
    """De onde o vento pega no carro, em 8 setores de 45° ("de frente", "da frente à direita"...)."""
    if rel_deg is None:
        return ""
    return WIND_FROM[int(((_norm(rel_deg) + 22.5) % 360.0) // 45.0)]


WET_TEXT = ((2.0, "Seca"), (15.0, "Quase seca"), (35.0, "Pouco molhada"), (60.0, "Molhada"), (85.0, "Muito molhada"),
            (101.0, "Encharcada"))


def wet_text(pct: Optional[float]) -> str:
    if pct is None:
        return ""
    return next(t for lim, t in WET_TEXT if pct < lim)


def format_wind(ms: Optional[float], unit: str) -> str:
    if ms is None:
        return "-"
    if unit == "ms":
        return f"{ms:.1f} m/s"
    if unit == "mph":
        return f"{ms * 2.23694:.0f} mph"
    return f"{ms * 3.6:.0f} km/h"


@dataclass(frozen=True)
class WindOpts:
    design: str = "classic"
    compass: str = "cardinal"
    items: tuple = DEFAULT_ITEMS
    size_pct: int = 100
    bg_pct: int = DEFAULT_BG
    data_pct: int = 100
    wind_unit: str = "kmh"
    temp_unit: str = "c"
    show_garage: bool = True
    show_replay: bool = True


def _int(o: dict, key: str, default: int, lo: int, hi: int) -> int:
    try:
        v = int(round(float(o.get(key, default))))
    except (TypeError, ValueError):
        v = default
    return min(max(v, lo), hi)


def get_wind_options(o: dict) -> WindOpts:
    o = o if isinstance(o, dict) else {}
    ch = lambda k, d, allowed: o.get(k) if o.get(k) in allowed else d  # noqa: E731
    items = tuple(k for k in ITEMS if (o[f"w_{k}"] if isinstance(o.get(f"w_{k}"), bool) else k in DEFAULT_ITEMS))
    return WindOpts(ch("design", "classic", DESIGNS), ch("compass", "cardinal", COMPASS), items,
                    _int(o, "size_pct", 100, *SIZE_RANGE), _int(o, "bg_pct", DEFAULT_BG, *BG_RANGE),
                    _int(o, "data_pct", 100, *DATA_RANGE), ch("wind_unit", "kmh", WIND_UNITS),
                    ch("temp_unit", "c", ("c", "f")), o.get("show_garage", True) is not False,
                    o.get("show_replay", True) is not False)


# ---- tamanho do desenho ---------------------------------------------------- #
PAD = 12.0
TOP = 3.0  # faixa vermelha do Kerb no topo
CLASSIC_W = 240.0
HERO_H = 72.0  # temperatura da pista (grande) + chuva
ROW_H = 30.0
WET_H = 70.0  # rótulo + barra seca/molhada + descrição
WIND_H = 262.0  # rótulo + bússola + de onde vem + velocidade
COMPASS_R = 76.0
BAR_H = 96.0
BAR_COMPASS_W = 92.0  # bússola pequena (Barra)
BAR_WIND_W = 120.0  # velocidade + de onde vem
BAR_TILE_W = 96.0
BAR_WET_W = 128.0


@dataclass(frozen=True)
class Sections:
    """O que aparece agora (itens ligados E com dado)."""
    track: bool = False
    rain: bool = False
    rows: tuple = ()
    wet: bool = False
    wind: bool = False

    @property
    def empty(self) -> bool:
        return not (self.track or self.rain or self.rows or self.wet or self.wind)


def _all_sections(o: "WindOpts") -> Sections:
    it = o.items
    return Sections("track" in it, "rain" in it, tuple(k for k in ROW_ITEMS if k in it), "wet" in it, "wind" in it)


def classic_height(sec: Sections) -> float:
    h = TOP + PAD
    if sec.track or sec.rain:
        h += HERO_H
    h += ROW_H * len(sec.rows)
    if sec.wet:
        h += WET_H
    if sec.wind:
        h += WIND_H
    return h + PAD - 4.0


def bar_width(sec: Sections) -> float:
    w = PAD
    if sec.wind:
        w += BAR_COMPASS_W + BAR_WIND_W
    w += BAR_TILE_W * ((1 if sec.track else 0) + (1 if sec.rain else 0) + len(sec.rows))
    if sec.wet:
        w += BAR_WET_W
    return w + PAD


def windmon_layout_size(o: WindOpts) -> tuple[float, float]:
    """Tamanho de projeto SEM o "Tamanho (%)" (esse entra como escala da janela): todos os itens ligados."""
    sec = _all_sections(o)
    if o.design == "bar":
        return max(bar_width(sec), 120.0), BAR_H
    return CLASSIC_W, max(classic_height(sec), 60.0)


def windmon_design_size(options: dict) -> tuple[float, float]:
    return windmon_layout_size(get_wind_options(options))


def size_factor(options: dict) -> float:
    return get_wind_options(options).size_pct / 100.0


def hidden_now(snap: Optional[Snapshot], o: WindOpts) -> bool:
    """Esconder pela regra do próprio módulo: garagem e/ou replay desligados. DEMO e jogo fechado não escondem aqui
    (a regra geral "Mostrar quando" cuida disso)."""
    if snap is None or not snap.connected or snap.is_demo:
        return False
    if not o.show_garage and snap.in_garage is True:
        return True
    if not o.show_replay and snap.driving is False and snap.in_garage is not True:
        return True
    return False


@dataclass(frozen=True)
class Row:
    key: str
    label: str
    value: str
    color: str = ""  # "" = branco; "rain" | "wet" | "dry" = destaque


def sections(snap: Optional[Snapshot], o: WindOpts) -> Sections:
    if snap is None or snap.weather is None:
        return Sections()
    w = snap.weather
    rows = tuple(r.key for r in item_rows(snap, o) if r.key in ROW_ITEMS)
    return Sections("track" in o.items and w.track_c is not None, "rain" in o.items and w.rain_pct is not None, rows,
                    "wet" in o.items and w.wetness_pct is not None, "wind" in o.items and w.wind_ms is not None)


def temp_parts(c: Optional[float], unit: str) -> tuple[str, str]:
    """("18.5", "°C") para o número grande com a unidade pequena."""
    if c is None:
        return "-", ""
    return (f"{c * 9.0 / 5.0 + 32.0:.1f}", "°F") if unit == "f" else (f"{c:.1f}", "°C")


def wind_parts(ms: Optional[float], unit: str) -> tuple[str, str]:
    if ms is None:
        return "-", ""
    if unit == "ms":
        return f"{ms:.1f}", "m/s"
    if unit == "mph":
        return f"{ms * 2.23694:.0f}", "mph"
    return f"{ms * 3.6:.0f}", "km/h"


def item_rows(snap: Optional[Snapshot], o: WindOpts) -> list[Row]:
    """Itens de clima (sem o vento), só os que o simulador informa, na ordem do desenho."""
    if snap is None or snap.weather is None:
        return []
    from .weather import format_pct, format_temp
    w = snap.weather
    out: list[Row] = []
    for k in [k for k in ITEMS if k in o.items and k != "wind"]:
        val, col = None, ""
        if k == "air" and w.air_c is not None:
            val = format_temp(w.air_c, o.temp_unit)
        elif k == "track" and w.track_c is not None:
            val = format_temp(w.track_c, o.temp_unit)
        elif k == "humidity" and w.humidity_pct is not None:
            val = format_pct(w.humidity_pct)
        elif k == "rain" and w.rain_pct is not None:
            val, col = format_pct(w.rain_pct), ("rain" if w.rain_pct >= 5 else "")
        elif k == "wet" and w.wetness_pct is not None:
            val, col = format_pct(w.wetness_pct), ("wet" if w.wetness_pct >= 10 else "dry")
        elif k == "sky" and w.sky is not None:
            val = SKY_TEXT.get(w.sky, w.sky)
        elif k == "grip" and snap.session.grip:
            val = snap.session.grip
        if val is not None:
            out.append(Row(k, ITEM_SHORT[k], val, col))
    return out
