"""Módulo ECONOMIA DE COMBUSTÍVEL: quanto gastar por volta para chegar ao fim sem parar (ou com a reserva escolhida).

ALVO = combustível (ou energia no LMU) que resta / (voltas até o fim + reserva). Compara com o SEU consumo médio medido e,
durante a volta, mostra se o gasto até agora está dentro do alvo. Sem as voltas até o fim da corrida, não há alvo.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.fuel import FuelTracker, get_reserve
from ..core.fuelsaver import build_saver
from ..core.i18n import tr
from . import theme
from .module_base import ModuleWindow, make_font

_COLOR = {"ok": theme.GREEN, "warn": theme.YELLOW, "danger": theme.RED, "nodata": theme.GRAY}


def _num(v, unit: str) -> str:
    return "-" if v is None else (f"{v:.2f} {unit}" if unit == "L" else f"{v:.1f}{unit}")


class SaverModule(ModuleWindow):
    REPAINT_HZ = 10

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._tracker = FuelTracker()
        self._saver = None

    def update_snapshot(self, snap) -> None:
        if snap is not None:
            fv = self._tracker.update(snap, get_reserve(self.options))
            m = fv.fuel if fv.fuel is not None else fv.energy
            me = snap.player()
            self._saver = build_saver(m, me.lap_dist_pct if me is not None else None)
        super().update_snapshot(snap)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = self._saver if self.snapshot is not None else None
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QColor(theme.LINE))
        p.drawRect(QRectF(0, 0, w, 3))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(18, True))
        p.drawText(QRectF(0, 5, w, 28), Qt.AlignCenter, tr("ECONOMIA DE COMBUSTÍVEL"))
        if v is None or v.target is None:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(8, 32, w - 16, h - 32), Qt.AlignCenter | Qt.TextWordWrap,
                       tr("SEM DADOS") if v is None or v.state == "nodata" and v.laps_to_go is not None else tr("Sem o fim da corrida definido"))
            return
        half = (w - 30) / 2
        col = _COLOR[v.state]
        self._cell(p, 10, 36, half, tr("ALVO POR VOLTA"), _num(v.target, v.unit), theme.WHITE)
        self._cell(p, 20 + half, 36, half, tr("SEU RITMO"), _num(v.avg, v.unit), theme.WHITE)
        p.setPen(QColor(col))
        p.setFont(make_font(22, True))
        if v.state == "ok":
            msg = tr("Dá para chegar no ritmo atual")
        elif v.save_pct is not None:
            msg = f"{tr('Economize')} {v.save_pct:.1f}% {tr('por volta')}"
        else:
            msg = tr("medindo...")
        p.drawText(QRectF(10, 100, w - 20, 30), Qt.AlignCenter, msg)
        if v.lap_margin is not None:
            self._lap_bar(p, 10, 136, w - 20, v)

    @staticmethod
    def _cell(p, x, y, cw, label, value, color) -> None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(11, True))
        p.drawText(QRectF(x, y, cw, 14), Qt.AlignLeft | Qt.AlignVCenter, label)
        p.setPen(QColor(color))
        p.setFont(make_font(26, True))
        p.drawText(QRectF(x, y + 14, cw, 34), Qt.AlignLeft | Qt.AlignVCenter, value)

    @staticmethod
    def _lap_bar(p, x, y, bw, v) -> None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(11, True))
        p.drawText(QRectF(x, y, bw, 14), Qt.AlignLeft | Qt.AlignVCenter, tr("ESTA VOLTA: gasto x alvo até aqui"))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.LINE))
        p.drawRect(QRectF(x, y + 18, bw, 12))
        ratio = v.lap_used / v.lap_expected if v.lap_expected else 0.0
        p.setBrush(QColor(theme.GREEN if ratio <= 1.0 else (theme.YELLOW if ratio <= 1.1 else theme.RED)))
        p.drawRect(QRectF(x, y + 18, bw * max(0.0, min(1.0, ratio / 1.5)), 12))
        p.setBrush(QColor(theme.WHITE))
        p.drawRect(QRectF(x + bw / 1.5 - 1, y + 15, 2, 18))
        p.setPen(QColor(theme.GREEN if v.lap_margin >= 0 else theme.RED))
        p.setFont(make_font(13, True))
        p.drawText(QRectF(x, y + 32, bw, 18), Qt.AlignRight | Qt.AlignVCenter,
                   f"{v.lap_margin:+.2f} {v.unit}" if v.unit == "L" else f"{v.lap_margin:+.1f}{v.unit}")
