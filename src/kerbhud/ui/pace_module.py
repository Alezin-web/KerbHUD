"""Módulo RITMO: como andam o carro da frente e o de trás (na minha classe) em relação a mim.

Mostra a última volta, a média das últimas voltas e a diferença da média para a minha. A coluna final diz quanto por
volta a distância entre nós diminui (verde) ou aumenta (vermelho). Sem voltas suficientes, o campo fica em "-".
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.i18n import tr
from ..core.laptiming import format_lap
from ..core.pace import PaceRow, PaceTracker, get_avg_laps
from . import theme
from .module_base import ModuleWindow, make_font

ROW_H = 40.0


def _signed(v, places: int = 2) -> str:
    if v is None:
        return "-"
    return f"{v:+.{places}f}"


class PaceModule(ModuleWindow):
    REPAINT_HZ = 10

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._tracker = PaceTracker()
        self._view = None
        self._session_key = None

    def update_snapshot(self, snap) -> None:
        if snap is not None:
            key = (snap.session.session_type, snap.session.track_name)
            if key != self._session_key:
                self._session_key = key
                self._tracker.reset()
            self._view = self._tracker.update(snap, get_avg_laps(self.options))
        super().update_snapshot(snap)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = self._view
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QColor(theme.LINE))
        p.drawRect(QRectF(0, 0, w, 3))
        if v is None or v.me is None:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(16, True))
            p.drawText(QRectF(8, 0, w - 16, h), Qt.AlignCenter, tr(v.message if v and v.message else "Aguardando dados"))
            return
        cols = (0.0, 0.40, 0.58, 0.77)  # nome | média | diferença | fecha
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(10, True))
        head = ("", tr("MÉDIA") + f" {v.laps}V", tr("DIF."), tr("FECHA/V"))
        for k in range(1, 4):
            x0 = cols[k] * w
            x1 = (cols[k + 1] if k < 3 else 1.0) * w
            p.drawText(QRectF(x0, 6, x1 - x0 - 4, 14), Qt.AlignRight | Qt.AlignVCenter, head[k])
        y = 22.0
        for label, row in ((tr("À FRENTE"), v.ahead), (tr("EU"), v.me), (tr("ATRÁS"), v.behind)):
            self._row(p, w, y, label, row, cols, is_me=row is v.me)
            y += ROW_H

    @staticmethod
    def _row(p: QPainter, w: float, y: float, label: str, row, cols, is_me: bool) -> None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(10, True))
        p.drawText(QRectF(8, y, cols[1] * w, 14), Qt.AlignLeft | Qt.AlignVCenter, label)
        if row is None:
            p.setFont(make_font(14, True))
            p.drawText(QRectF(8, y + 14, cols[1] * w, 22), Qt.AlignLeft | Qt.AlignVCenter, "-")
            return
        c = row.car
        name = (c.driver_name or "").split(" ")[-1] if c.driver_name else ""
        tag = f"#{c.car_number} " if c.car_number else ""
        p.setPen(QColor(theme.GOLD if is_me else theme.WHITE))
        p.setFont(make_font(15, True))
        p.drawText(QRectF(8, y + 14, cols[1] * w - 8, 22), Qt.AlignLeft | Qt.AlignVCenter, (tag + name).strip() or "-")
        x_avg, x_dif, x_close = cols[1] * w, cols[2] * w, cols[3] * w
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(15, True))
        p.drawText(QRectF(x_avg, y + 14, x_dif - x_avg - 4, 22), Qt.AlignRight | Qt.AlignVCenter, format_lap(row.avg))
        if is_me:
            return
        d = row.diff_avg
        p.setPen(QColor(theme.GRAY if d is None else theme.WHITE))
        p.drawText(QRectF(x_dif, y + 14, x_close - x_dif - 4, 22), Qt.AlignRight | Qt.AlignVCenter, _signed(d))
        cl = row.closing
        p.setPen(QColor(theme.GRAY if cl is None or abs(cl) < 0.005 else (theme.GREEN if cl > 0 else theme.RED)))
        p.drawText(QRectF(x_close, y + 14, w - x_close - 4, 22), Qt.AlignRight | Qt.AlignVCenter, _signed(cl))
