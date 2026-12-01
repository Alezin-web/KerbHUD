"""Módulo CLIMA: temperatura do ar e da pista, chuva e pista seca agora. Só mostra o que o simulador informa.
A previsão (agora + 4 horários, com ícone de céu) é outro módulo: `forecast_module.py`."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from ..core.i18n import tr
from ..core.weather import format_pct, format_temp, get_temp_unit, weather_view
from . import theme
from .module_base import ModuleWindow, make_font

HEADER_H = 28.0
_SKY_COLOR = {"clear": "#f5c400", "partly": "#f5c400", "cloudy": "#aab0bb", "overcast": "#8b8b95", "rain": "#4aa3ff"}


def draw_sky(p: QPainter, cx: float, cy: float, r: float, sky) -> None:
    """Ícone de céu simples: sol, sol com nuvem, nuvem, nuvem pesada ou chuva."""
    if sky is None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(int(r * 1.2), True))
        p.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignCenter, "?")
        return
    sun = sky in ("clear", "partly")
    if sun:
        sx, sy = (cx - r * 0.25, cy - r * 0.25) if sky == "partly" else (cx, cy)
        p.setPen(QPen(QColor(_SKY_COLOR["clear"]), 1.8, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(QColor(_SKY_COLOR["clear"]))
        p.drawEllipse(QPointF(sx, sy), r * 0.38, r * 0.38)
        for k in range(8):
            a = math.pi / 4 * k
            p.drawLine(QPointF(sx + math.cos(a) * r * 0.55, sy + math.sin(a) * r * 0.55),
                       QPointF(sx + math.cos(a) * r * 0.78, sy + math.sin(a) * r * 0.78))
    if sky != "clear":
        col = QColor(_SKY_COLOR["rain"] if sky == "rain" else _SKY_COLOR[sky])
        dark = QColor("#5b6070") if sky in ("overcast", "rain") else col
        p.setPen(Qt.NoPen)
        p.setBrush(dark if sky in ("overcast", "rain") else col)
        oy = cy + (r * 0.12 if sky == "partly" else -r * 0.1)
        ox = cx + (r * 0.12 if sky == "partly" else 0.0)
        p.drawEllipse(QPointF(ox - r * 0.3, oy + r * 0.1), r * 0.3, r * 0.3)
        p.drawEllipse(QPointF(ox + r * 0.05, oy - r * 0.08), r * 0.38, r * 0.38)
        p.drawEllipse(QPointF(ox + r * 0.38, oy + r * 0.12), r * 0.28, r * 0.28)
        p.drawRoundedRect(QRectF(ox - r * 0.6, oy + r * 0.1, r * 1.26, r * 0.32), r * 0.16, r * 0.16)
    if sky == "rain":
        p.setPen(QPen(QColor(_SKY_COLOR["rain"]), 1.8, Qt.SolidLine, Qt.RoundCap))
        for k in range(3):
            x = cx - r * 0.35 + k * r * 0.35
            p.drawLine(QPointF(x, cy + r * 0.5), QPointF(x - r * 0.12, cy + r * 0.85))


class WeatherModule(ModuleWindow):
    REPAINT_HZ = 5  # muda devagar

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = weather_view(self.snapshot)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, 3))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(14, True))
        p.drawText(QRectF(0, 4, w, HEADER_H - 4), Qt.AlignCenter, tr("CLIMA"))
        if not v.has_data:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(10, HEADER_H, w - 20, h - HEADER_H), Qt.AlignCenter, tr(v.message or "SEM DADOS"))
            return
        unit = get_temp_unit(self.options)
        tiles = ((tr("AR"), format_temp(v.air_c, unit), theme.WHITE), (tr("PISTA"), format_temp(v.track_c, unit), theme.WHITE),
                 (tr("CHUVA"), format_pct(v.rain_pct), _SKY_COLOR["rain"] if (v.rain_pct or 0) >= 5 else theme.WHITE),
                 (tr("SECO"), format_pct(v.dry_pct), theme.GREEN if (v.dry_pct or 0) >= 90 else theme.YELLOW))
        gap = 6.0
        tw = (w - gap * 5) / 4
        for k, (label, val, color) in enumerate(tiles):
            x = gap + k * (tw + gap)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.PANEL_ALT))
            p.drawRoundedRect(QRectF(x, HEADER_H + 2, tw, h - HEADER_H - 6), 5, 5)
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(10, True))
            p.drawText(QRectF(x, HEADER_H + 4, tw, 14), Qt.AlignCenter, label)
            p.setPen(QColor(color))
            p.setFont(make_font(20, True))
            p.drawText(QRectF(x, HEADER_H + 18, tw, 32), Qt.AlignCenter, val)
