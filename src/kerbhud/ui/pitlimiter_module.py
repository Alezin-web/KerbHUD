"""Módulo LIMITADOR DE PIT: velocidade grande na cor do estado (verde no ponto, vermelho acima do limite), a barra até o
limite, se o limitador está ligado e o tempo no pit lane. Sem limitador nos boxes: aviso piscando."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core import pitlimiter as PL
from ..core.i18n import tr
from . import theme
from .module_base import ModuleWindow, make_font

STATE_COLOR = {"ok": theme.GREEN, "over": theme.RED, "slow": theme.WHITE, "none": theme.WHITE}


class PitLimiterModule(ModuleWindow):
    REPAINT_HZ = None

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.clock = PL.PitClock()
        self._pit_time = None

    def update_snapshot(self, snap) -> None:
        super().update_snapshot(snap)
        self._pit_time = self.clock.update(snap)

    def _opts(self) -> PL.LimiterOpts:
        return PL.get_limiter_options(self.options)

    def hidden_by_state(self, snap) -> bool:
        return PL.should_hide(snap, self._opts())

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = PL.limiter_view(self.snapshot, self._opts(), self._pit_time)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, 3))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(14, True))
        p.drawText(QRectF(12, 3, w - 24, 26), Qt.AlignLeft | Qt.AlignVCenter, tr("LIMITADOR DE PIT"))
        if v.pit_time_s is not None:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(13, True))
            p.drawText(QRectF(12, 3, w - 24, 26), Qt.AlignRight | Qt.AlignVCenter, f"{v.pit_time_s:.1f} s")
        if v.speed_kmh is None:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(10, 30, w - 20, h - 34), Qt.AlignCenter, tr("Aguardando dados"))
            return
        # velocidade / limite
        color = STATE_COLOR[v.state]
        p.setPen(QColor(color))
        p.setFont(make_font(46, True))
        p.drawText(QRectF(12, 28, w * 0.55, 56), Qt.AlignLeft | Qt.AlignVCenter, f"{v.speed_kmh:.0f}")
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(15, True))
        lim = f"/ {v.limit_kmh:.0f} km/h" if v.limit_kmh else "km/h"
        p.drawText(QRectF(w * 0.42, 38, w * 0.58 - 12, 22), Qt.AlignRight | Qt.AlignVCenter, lim)
        if v.limit_kmh:
            diff = v.speed_kmh - v.limit_kmh
            p.setPen(QColor(color if v.state != "slow" else theme.GRAY))
            p.setFont(make_font(15, True))
            p.drawText(QRectF(w * 0.42, 58, w * 0.58 - 12, 22), Qt.AlignRight | Qt.AlignVCenter,
                       f"{diff:+.0f} km/h")
            # barra até o limite (a marca branca é o limite)
            bx, by, bw = 12.0, 90.0, w - 24
            top = v.limit_kmh * 1.2
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 28))
            p.drawRoundedRect(QRectF(bx, by, bw, 8), 4, 4)
            frac = min(max(v.speed_kmh / top, 0.0), 1.0)
            p.setBrush(QColor(color if v.state != "slow" else "#9a9aa6"))
            p.drawRoundedRect(QRectF(bx, by, max(bw * frac, 8), 8), 4, 4)
            p.setBrush(QColor(theme.WHITE))
            p.drawRect(QRectF(bx + bw / 1.2 - 1, by - 3, 2, 14))
        # estado do limitador
        r = QRectF(12, h - 44, w - 24, 34)
        if v.warn_off:
            self.is_animating = True
            c = QColor(theme.RED)
            c.setAlphaF(0.6 + 0.4 * (0.5 + 0.5 * math.sin(time.monotonic() * 10.0)))
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(r, 6, 6)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(16, True))
            p.drawText(r, Qt.AlignCenter, tr("LIGUE O LIMITADOR!"))
        elif v.limiter_on is not None:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.GREEN) if v.limiter_on else QColor(255, 255, 255, 18))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(QColor("#111111" if v.limiter_on else theme.GRAY))
            p.setFont(make_font(15, True))
            p.drawText(r, Qt.AlignCenter, tr("LIMITADOR LIGADO") if v.limiter_on else tr("LIMITADOR DESLIGADO"))
