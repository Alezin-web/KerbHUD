"""Aviso na borda do Relative: bandeira mostrada ao piloto e carro de classe mais rápida chegando por trás. Sem Qt.

Uma faixa colada na borda do painel, no lado escolhido pela pessoa. Com bandeira e classe mais rápida ao mesmo tempo, as
duas DIVIDEM a faixa (bandeira de um lado, classe do outro, com um fade entre elas). No lado "center" o aviso da classe
flutua sobre as linhas e a bandeira fica em cima. O aviso de classe usa a cor da classe do carro que chega (estilo "piscando") ou a cor pela distância
(estilo "distance": verde ao aparecer, amarelo entre 1 e 3 s, vermelho abaixo de 1 s, sem piscar).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .classes import class_style
from .model import FLAG_PRIORITY

START_CHOICES = (3.0, 4.0, 5.0)  # "avisar a partir de" (segundos de distância)
SIDES = ("top", "bottom", "left", "right", "center")
STYLES = ("blink", "distance")
SIZES = ("normal", "large")
STRIP_EXT = 8.0  # quanto a faixa entra no painel (esconde o canto arredondado e emenda com a borda)
DIST_GREEN, DIST_YELLOW, DIST_RED = "#2fbf5b", "#f5c518", "#e5322d"
YELLOW_NEAR_S, RED_NEAR_S = 3.0, 1.0
MAX_EXTRA_CLASSES = 2  # "+1 LMP2 +1 GT3" (as demais ficam fora do texto)
STRIP_T = {"normal": 26.0, "large": 36.0}  # espessura (unidades de projeto) da faixa reservada no módulo
PREVIEW_S = 4.0  # ao mudar uma opção do aviso, aparece um exemplo por este tempo


@dataclass(frozen=True)
class AlertOpts:
    show: bool = False  # liga o aviso (borda colorida + faixa de texto)
    start_s: float = 3.0  # só avisa a partir desta distância
    side: str = "top"  # em que lado fica o aviso da classe mais rápida (a bandeira vai para o oposto)
    style: str = "distance"  # "blink" (borda na cor da classe, piscando) | "distance" (cores por distância, sem piscar)
    size: str = "normal"  # "normal" | "large"
    flags: bool = True  # mostrar também a faixa de bandeira


def alert_reserve(opts: AlertOpts) -> tuple[float, float, float, float]:
    """Espaço (esquerda, cima, direita, baixo) que a janela do Relative reserva, na margem transparente ao redor do painel,
    para a faixa do aviso. É fixo enquanto o aviso estiver ligado (nada pula quando a faixa aparece). O "centro" reserva
    só o topo (a bandeira); o aviso da classe flutua sobre as linhas."""
    if not opts.show:
        return 0.0, 0.0, 0.0, 0.0
    t = STRIP_T.get(opts.size, STRIP_T["normal"])
    sides = {flag_side(opts)} if (opts.side != "center" or opts.flags) else set()
    return (t if "left" in sides else 0.0, t if "top" in sides else 0.0,
            t if "right" in sides else 0.0, t if "bottom" in sides else 0.0)


def get_alert_options(o: dict) -> AlertOpts:
    try:
        start = float(o.get("alert_s", 3.0))
    except (TypeError, ValueError):
        start = 3.0
    return AlertOpts(o.get("alert_show", False) is True, start if start in START_CHOICES else 3.0,
                     o.get("alert_side") if o.get("alert_side") in SIDES else "top",
                     o.get("alert_style") if o.get("alert_style") in STYLES else "distance",
                     o.get("alert_size") if o.get("alert_size") in SIZES else "normal", o.get("alert_flags", True) is not False)


@dataclass(frozen=True)
class Banner:
    kind: str  # "flag" | "class"
    text: str
    color: str  # cor da borda e da faixa
    fg: str  # cor do texto
    side: str
    blink: bool = False  # borda pisca (só o estilo "blink" da classe)
    stripes: bool = False  # listras de advertência nas pontas (amarela / precaução)
    checker: bool = False  # xadrez nas pontas (quadriculada)
    flag_key: str = ""


# bandeira -> (texto, cor, cor do texto, listras, xadrez)
_FLAGS = {
    "red": ("BANDEIRA VERMELHA", "#d62828", "#ffffff", False, False),
    "black": ("BANDEIRA PRETA", "#17171c", "#ffffff", False, False),
    "disqualify": ("DESQUALIFICADO", "#17171c", "#ffffff", False, False),
    "repair": ("REPARO NOS BOXES", "#17171c", "#ffffff", False, False),
    "blue": ("BANDEIRA AZUL", "#2f6fe4", "#ffffff", False, False),
    "yellow": ("BANDEIRA AMARELA", "#f5c518", "#111111", True, False),
    "caution": ("PRECAUÇÃO", "#f5c518", "#111111", True, False),
    "debris": ("DETRITOS NA PISTA", "#f5c518", "#111111", True, False),
    "white": ("BANDEIRA BRANCA", "#f2f2f2", "#111111", False, False),
    "checkered": ("BANDEIRA QUADRICULADA", "#f2f2f2", "#111111", False, True),
    "green": ("BANDEIRA VERDE", "#2fbf5b", "#ffffff", False, False),
}


def flag_side(opts: AlertOpts) -> str:
    return "top" if opts.side == "center" else opts.side


DEBRIS_STRIPE = "#d62828"  # a bandeira de detritos é amarela com listras vermelhas
ENTER_STYLE = "slide"  # "slide" = desliza de fora para dentro; "fold" = desdobra a partir do painel
BORDER_PART = 0.55  # fração da entrada gasta na borda subindo pelas laterais (o resto é a faixa chegando)
ENTER_S = 0.9  # duração da entrada (s)
EXIT_S = 0.5


def ease_out_back(t: float, s: float = 1.9) -> float:
    """Chega um pouco além de 1 e assenta (o "pulinho" da entrada)."""
    t = min(max(t, 0.0), 1.0) - 1.0
    return 1.0 + (s + 1.0) * t ** 3 + s * t ** 2


LMU_CAUTION_TEXT = "FULL COURSE YELLOW / SAFETY CAR"


def flag_banner(flags: list, opts: AlertOpts, sim: object = None) -> Optional[Banner]:
    """Bandeira mais importante mostrada ao piloto (no lado escolhido; com "center", em cima)."""
    if not (opts.show and opts.flags):
        return None
    key = next((f for f in FLAG_PRIORITY if f in (flags or ())), None)
    if key is None or key not in _FLAGS:
        return None
    text, color, fg, stripes, checker = _FLAGS[key]
    if key == "caution" and getattr(sim, "name", sim) == "LMU":
        text = LMU_CAUTION_TEXT  # no LMU a fase 6 cobre o Full Course Yellow e o Safety Car
    return Banner("flag", text, color, fg, flag_side(opts), stripes=stripes, checker=checker, flag_key=key)


def distance_color(gap_s: float) -> str:
    if gap_s < RED_NEAR_S:
        return DIST_RED
    if gap_s <= YELLOW_NEAR_S:
        return DIST_YELLOW
    return DIST_GREEN


def class_banner(behind: list, opts: AlertOpts, sim: object = None) -> Optional[Banner]:
    """Aviso do carro de classe mais rápida mais perto por trás. `behind` = entradas do Relative (do mais próximo ao
    mais distante). Texto: "GTP 2.0s · +1 LMP2" (os demais carros rápidos que também estão dentro da distância)."""
    if not opts.show:
        return None
    near = [e for e in behind if e.present and e.faster_class and e.trend != "receding" and not e.in_pit
            and e.gap_s is not None and e.gap_s <= opts.start_s]
    if not near:
        return None
    near.sort(key=lambda e: e.gap_s)
    first = near[0]
    st = class_style(first.car.class_name, first.car.class_color, sim)
    text = f"{st.label} {first.gap_s:.1f}s"
    extra: dict[str, int] = {}
    for e in near[1:]:
        lab = class_style(e.car.class_name, e.car.class_color, sim).label
        extra[lab] = extra.get(lab, 0) + 1
    more = [f"+{n} {lab}" for lab, n in list(extra.items())[:MAX_EXTRA_CLASSES]]
    if more:
        text += " · " + " ".join(more)
    if opts.style == "distance":
        color, blink = distance_color(first.gap_s), False
    else:
        color, blink = st.color, True
    fg = "#111111" if color in (DIST_YELLOW,) or _is_light(color) else "#ffffff"
    return Banner("class", text, color, fg, opts.side, blink=blink)


def _is_light(hex_color: str) -> bool:
    try:
        r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    except (ValueError, IndexError):
        return False
    return (0.299 * r + 0.587 * g + 0.114 * b) > 150


def sample_banners(opts: AlertOpts) -> list:
    """Exemplo mostrado por alguns segundos quando a pessoa muda uma opção do aviso (classe rápida e bandeira)."""
    cls = Banner("class", "HYPER 2.0s · +1 LMP2", DIST_YELLOW if opts.style == "distance" else "#e10600",
                 "#111111" if opts.style == "distance" else "#ffffff", opts.side, blink=opts.style == "blink")
    out = [cls]
    if opts.flags:
        text, color, fg, stripes, checker = _FLAGS["yellow"]
        out.append(Banner("flag", text, color, fg, flag_side(opts), stripes=stripes, flag_key="yellow"))
    return out
