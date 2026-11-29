"""Módulo ESTIMATIVA DE PIT: quanto uma parada custa e em que posição você voltaria à pista.

Os valores vêm das SUAS paradas anteriores nesta sessão (tempo nos boxes e perda real em relação a andar na pista).
Antes da primeira parada, só aparece a perda que você digitou nas opções; sem isso, fica "-". A posição de saída conta
quem da sua classe está atrás de você dentro da perda (usa as diferenças de tempo do jogo).
"""
from __future__ import annotations

import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.fuel import FuelTracker, get_reserve
from ..core.i18n import tr
from ..core.pitstop import PitTracker, get_manual_loss
from . import theme
from .module_base import ModuleWindow, make_font


def _sec(v) -> str:
    return "-" if v is None else f"{v:.1f} s"


class PitModule(ModuleWindow):
    REPAINT_HZ = 10

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._pit = PitTracker()
        self._fuel = FuelTracker()
        self._view = None

    def update_snapshot(self, snap) -> None:
        if snap is not None:
            fv = self._fuel.update(snap, get_reserve(self.options))
            m = fv.fuel if fv.fuel is not None else fv.energy
            add = m.add if m is not None else None
            self._view = self._pit.update(snap, time.monotonic(), get_manual_loss(self.options), add,
                                          m.unit if m is not None else "L")
        super().update_snapshot(snap)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = self._view if self.snapshot is not None else None
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QColor(theme.LINE))
        p.drawRect(QRectF(0, 0, w, 3))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(18, True))
        p.drawText(QRectF(0, 5, w, 28), Qt.AlignCenter, tr("ESTIMATIVA DE PIT"))
        if v is None or v.message:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(8, 30, w - 16, h - 30), Qt.AlignCenter, tr(v.message if v and v.message else "Aguardando dados"))
            return
        y = 38.0
        if v.in_pit_for_s is not None:
            p.setPen(QColor(theme.YELLOW))
            p.setFont(make_font(22, True))
            p.drawText(QRectF(10, y, w - 20, 28), Qt.AlignCenter, f"{tr('NOS BOXES')}  {v.in_pit_for_s:.1f} s")
            y += 32
        half = (w - 30) / 2
        self._cell(p, 10, y, half, tr("PERDA"), _sec(v.loss_s),
                   {"medida": tr("média das suas paradas"), "manual": tr("valor das opções")}.get(v.loss_source, tr("sem parada medida")))
        self._cell(p, 20 + half, y, half, tr("TEMPO NOS BOXES"), _sec(v.in_box_s), f"{len(v.stops)} " + tr("parada(s)"))
        y += 70
        ex = v.exit
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(11, True))
        p.drawText(QRectF(10, y, half, 14), Qt.AlignLeft | Qt.AlignVCenter, tr("SAÍDA NA CLASSE"))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(26, True))
        p.drawText(QRectF(10, y + 14, half, 32), Qt.AlignLeft | Qt.AlignVCenter, "-" if ex is None else f"P{ex.position}")
        if ex is not None:
            p.setFont(make_font(12, True))
            p.setPen(QColor(theme.GREEN if ex.cars_passed == 0 else theme.YELLOW))
            who = "" if ex.behind_of is None else f"  ·  {tr('atrás de')} #{ex.behind_of.car_number or '?'}"
            p.drawText(QRectF(10 + 70, y + 14, w - 90, 32), Qt.AlignLeft | Qt.AlignVCenter,
                       (f"-{ex.cars_passed}" if ex.cars_passed else tr("sem perder posição")) + who)
        if v.add is not None:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(11, True))
            p.drawText(QRectF(20 + half, y, half, 14), Qt.AlignRight | Qt.AlignVCenter, tr("ABASTECER"))
            p.setPen(QColor(theme.WHITE if v.add > 0 else theme.GREEN))
            p.setFont(make_font(22, True))
            p.drawText(QRectF(20 + half, y + 14, half, 32), Qt.AlignRight | Qt.AlignVCenter,
                       f"{v.add:.1f} {v.unit}" if v.add > 0 else tr("não precisa"))

    @staticmethod
    def _cell(p: QPainter, x: float, y: float, cw: float, label: str, value: str, note: str) -> None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(11, True))
        p.drawText(QRectF(x, y, cw, 14), Qt.AlignLeft | Qt.AlignVCenter, label)
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(28, True))
        p.drawText(QRectF(x, y + 14, cw, 34), Qt.AlignLeft | Qt.AlignVCenter, value)
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(10, True))
        p.drawText(QRectF(x, y + 48, cw, 14), Qt.AlignLeft | Qt.AlignVCenter, note)
