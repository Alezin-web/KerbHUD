"""Módulo CÍRCULO DE ATRITO: G lateral (esquerda/direita) x G longitudinal (aceleração em cima, freada embaixo).

O ponto branco é o G de agora; o rastro mostra os últimos segundos; o anel vazado marca o pico recente. Quanto mais
perto da borda do círculo, mais você usa a aderência dos pneus. Sem G no jogo, nada é desenhado.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from ..core.gforce import GForceTrail, get_range, get_trail
from ..core.i18n import tr
from . import theme
from .module_base import ModuleWindow, make_font


class GForceModule(ModuleWindow):
    REPAINT_HZ = 30

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._trail = GForceTrail()

    def update_snapshot(self, snap) -> None:
        i = snap.inputs if snap is not None else None
        now = time.monotonic()
        if i is None:
            self._trail.reset()
        else:
            self._trail.update(i.lat_g, i.long_g, now)
        super().update_snapshot(snap)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        opts = self.options
        rng = get_range(opts)
        secs = get_trail(opts)
        now = time.monotonic()
        snap = self.snapshot
        i = snap.inputs if snap is not None else None
        side = min(w, h)
        cx, cy = w / 2, h / 2
        r = side / 2 - 22
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(Qt.NoBrush)
        ring_pen = QPen(QColor(theme.LINE), 1.5)
        p.setPen(ring_pen)
        step = 0.5 if rng <= 2.0 else 1.0
        g = step
        while g <= rng + 1e-6:
            rr = r * g / rng
            p.drawEllipse(QPointF(cx, cy), rr, rr)
            g += step
        p.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))
        p.drawLine(QPointF(cx, cy - r), QPointF(cx, cy + r))
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(10, True))
        p.drawText(QRectF(cx - 40, cy - r - 17, 80, 14), Qt.AlignCenter, tr("ACELERA"))
        p.drawText(QRectF(cx - 40, cy + r + 3, 80, 14), Qt.AlignCenter, tr("FREIA"))
        if i is None or i.lat_g is None or i.long_g is None:
            p.setFont(make_font(13, True))
            p.drawText(QRectF(0, cy - 10, w, 20), Qt.AlignCenter, tr("SEM G"))
            return

        def pos(lat: float, lon: float) -> QPointF:
            return QPointF(cx + max(-1.15, min(1.15, lat / rng)) * r, cy - max(-1.15, min(1.15, lon / rng)) * r)

        if secs > 0:
            p.setPen(Qt.NoPen)
            for age, la, lo in self._trail.trail(now, secs):
                a = max(0.0, 1.0 - age / secs)
                c = QColor(theme.GREEN)
                c.setAlphaF(0.75 * a)
                p.setBrush(c)
                pt = pos(la, lo)
                p.drawEllipse(pt, 2.5 + 2.0 * a, 2.5 + 2.0 * a)
        if opts.get("show_peak", True) is not False:
            pk = self._trail.peak(now)
            if pk is not None and pk[2] > 0.3:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(theme.PURPLE), 2))
                p.drawEllipse(pos(pk[0], pk[1]), 6, 6)
        mag = math.hypot(i.lat_g, i.long_g)
        col = theme.WHITE if mag < rng * 0.8 else (theme.YELLOW if mag < rng else theme.RED)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col))
        p.drawEllipse(pos(i.lat_g, i.long_g), 7, 7)
        if opts.get("show_numbers", True) is not False:
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(13, True))
            p.drawText(QRectF(4, h - 20, w - 8, 18), Qt.AlignLeft | Qt.AlignVCenter, f"{abs(i.lat_g):.2f} G {tr('LAT')}")
            p.drawText(QRectF(4, h - 20, w - 8, 18), Qt.AlignRight | Qt.AlignVCenter, f"{mag:.2f} G")
