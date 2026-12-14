"""Desenho dos itens do cabeçalho/rodapé (Standings e Relative): rótulo curto em cinza + valor em branco.

Os itens vêm de `core.baritems` já na ordem escolhida. Regra de posição: todos seguem da esquerda para a direita e,
com `right_last`, o ÚLTIMO encosta na direita (é assim que o Relative sempre foi: SOF à esquerda e X à direita;
sessão/tempo à esquerda e a volta à direita). Se não couber, a fonte encolhe até 70% e depois os itens do fim (menos
o último) saem."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.i18n import tr
from . import icons, theme
from . import module_base  # make_font buscado na hora (os testes trocam a fonte)

PILL_BG = "#2a2a31"
TRANSLATE_VALUES = ("grip",)
TIGHT, TIGHT_PAIRS = 7.0, {("session", "time")}  # "RACE 00:15:00": o tempo colado no nome da sessão  # valores que são texto (ex.: "Moderada") e têm tradução


@dataclass(frozen=True)
class BarStyle:
    value_px: float = 20.0
    label_px: float = 13.0
    label_pill: bool = False  # rótulo numa pílula escura ("SOF") em vez de texto cinza
    gap: float = 18.0  # espaço entre itens
    icon_px: float = 22.0  # capacete (quantidade de pilotos)
    x_color: str = theme.GRAY  # cor do ícone de incidentes
    x_px: float = 10.0  # tamanho do ícone de incidentes


def _text(it) -> str:
    return tr(it.value) if it.key in TRANSLATE_VALUES else it.value


def item_width(p: QPainter, it, st: BarStyle, s: float = 1.0) -> float:
    return _item(p, 0.0, 0.0, 0.0, it, st, s, draw=False)


def _item(p: QPainter, x: float, y: float, h: float, it, st: BarStyle, s: float, draw: bool = True) -> float:
    """Desenha (ou só mede) um item a partir de `x`; devolve a largura usada."""
    vpx, lpx = st.value_px * s, st.label_px * s
    cy = y + h / 2
    x0 = x
    if it.kind == "x":  # incidentes: X cinza colado ao número
        sz = st.x_px * s
        if draw:
            icons.x_icon(p, x + sz / 2 + 1, cy, sz, st.x_color)
        x += sz + 4.0 * s
    elif it.kind == "helmet":  # pilotos: capacete + número
        hp = st.icon_px * s
        if draw:
            icons.helmet(p, x, cy - hp / 2, hp, theme.GRAY)
        x += hp * 1.2 + 6.0 * s
    elif it.label:
        label = tr(it.label)
        p.setFont(module_base.make_font(lpx, True if st.label_pill else False))
        lw = float(p.fontMetrics().horizontalAdvance(label))
        if st.label_pill:
            pw, ph = lw + 16.0 * s, 22.0 * s
            if draw:
                icons.pill(p, QRectF(x, cy - ph / 2, pw, ph), PILL_BG, label, fg=theme.GRAY, px=int(round(lpx)), radius=3)
            x += pw + 6.0 * s
        else:
            if draw:
                p.setPen(QColor(theme.GRAY))
                p.drawText(QRectF(x, y, lw + 4, h), Qt.AlignLeft | Qt.AlignVCenter, label)
            x += lw + 5.0 * s
    text = _text(it)
    p.setFont(module_base.make_font(vpx, True))
    vw = float(p.fontMetrics().horizontalAdvance(text))
    if draw:
        p.setPen(QColor(theme.WHITE))
        p.drawText(QRectF(x, y, vw + 4, h), Qt.AlignLeft | Qt.AlignVCenter, text)
    return x + vw - x0


def fit(p: QPainter, items: list, avail: float, st: BarStyle, min_scale: float = 0.7) -> tuple[list, float]:
    """(itens que cabem, escala da fonte). Primeiro encolhe; depois tira itens do fim (o último fica)."""
    items = list(items)
    if not items or avail <= 0:
        return [], 1.0

    def total(its, s):
        gaps = sum(TIGHT if (a.key, b.key) in TIGHT_PAIRS else st.gap for a, b in zip(its, its[1:]))
        return sum(item_width(p, it, st, s) for it in its) + gaps * s
    t = total(items, 1.0)
    if t <= avail:
        return items, 1.0
    s = max(min_scale, avail / t if t > 0 else 1.0)
    while len(items) > 1 and total(items, s) > avail:
        del items[-2 if len(items) > 1 else -1]  # sai o penúltimo: o último continua encostado na direita
    return items, s


def draw_bar(p: QPainter, items: list, x0: float, x1: float, y: float, h: float, st: BarStyle,
             right_last: bool = True) -> float:
    """Desenha os itens entre x0 e x1. Devolve onde a parte da esquerda terminou."""
    shown, s = fit(p, items, x1 - x0, st)
    if not shown:
        return x0
    left = shown[:-1] if (right_last and len(shown) > 1) else shown
    x = x0
    prev = None
    for it in left:
        if prev is not None:
            x += (TIGHT if (prev.key, it.key) in TIGHT_PAIRS else st.gap) * s
        x += _item(p, x, y, h, it, st, s)
        prev = it
    if right_last and len(shown) > 1:
        last = shown[-1]
        w = item_width(p, last, st, s)
        _item(p, max(x1 - w, x + st.gap * s), y, h, last, st, s)
    return x


def draw_item(p: QPainter, x: float, y: float, h: float, it, st: BarStyle, s: float = 1.0, draw: bool = True) -> float:
    """Um item solto (o cabeçalho do Standings segue da esquerda para a direita, sem o último na direita)."""
    return _item(p, x, y, h, it, st, s, draw)
