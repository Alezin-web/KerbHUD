"""Módulo PREVISÃO DO TEMPO: o céu agora e os próximos 4 horários, cada um com ícone, temperatura e chance de chuva.
Só mostra a previsão que o simulador publica; sem ela, o módulo diz isso em vez de inventar."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.i18n import tr
from ..core.weather import format_pct, format_temp, get_temp_unit, weather_view
from . import theme
from .module_base import ModuleWindow, make_font
from .weather_module import HEADER_H, _SKY_COLOR, draw_sky


class ForecastModule(ModuleWindow):
    REPAINT_HZ = 5  # muda devagar

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = weather_view(self.snapshot)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, 3))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(14, True))
        p.drawText(QRectF(0, 4, w, HEADER_H - 4), Qt.AlignCenter, tr("PREVISÃO DO TEMPO"))
        if not v.has_data:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(10, HEADER_H, w - 20, h - HEADER_H), Qt.AlignCenter, tr(v.message or "SEM DADOS"))
            return
        unit = get_temp_unit(self.options)
        y0 = HEADER_H + 2
        gap = 6.0
        if v.forecast is None:  # o simulador não publica previsão: nada inventado
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(12, True))
            p.drawText(QRectF(10, y0, w - 20, h - y0 - 4), Qt.AlignCenter, tr("Sem previsão publicada pelo simulador"))
            return
        cells = [(tr("AGORA"), v.sky, v.air_c, v.rain_pct)] + [(f"+{s.minutes}min", s.sky, s.air_c, s.rain_pct) for s in v.forecast]
        cw = (w - gap * (len(cells) + 1)) / len(cells)
        ch = h - y0 - 4
        for k, (label, sky, air, rain) in enumerate(cells):
            x = gap + k * (cw + gap)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.PANEL_ALT if k else "#262630"))
            p.drawRoundedRect(QRectF(x, y0, cw, ch), 5, 5)
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(10, True))
            p.drawText(QRectF(x, y0 + 2, cw, 13), Qt.AlignCenter, label)
            draw_sky(p, x + cw / 2, y0 + 30, 13.0, sky)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(12, True))
            p.drawText(QRectF(x, y0 + 46, cw, 15), Qt.AlignCenter, format_temp(air, unit))
            p.setPen(QColor(_SKY_COLOR["rain"] if (rain or 0) >= 5 else theme.GRAY))
            p.drawText(QRectF(x, y0 + 60, cw, 15), Qt.AlignCenter, format_pct(rain))
