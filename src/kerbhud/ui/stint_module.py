"""Módulo STINT: o trecho desde a última saída dos boxes (voltas, tempo, combustível gasto, média, melhor, desgaste) e as
últimas voltas com a diferença para a melhor do stint. Só usa o que o jogo informa; o que faltar aparece como "-"."""
from __future__ import annotations

import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.i18n import tr
from ..core.stint import COLS_H, HEAD_H, ROW_H, STAT_H, StintTracker, get_last_laps
from ..core.textfmt import format_laptime
from . import theme
from .module_base import ModuleWindow, fit_font, make_font


def _hms(s: float) -> str:
    s = int(max(s, 0))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


class StintModule(ModuleWindow):
    REPAINT_HZ = 4

    def __init__(self, *a, **k) -> None:
        super().__init__(*a, **k)
        self._tracker = StintTracker()
        self._view = self._tracker.update(None, 0.0)

    def update_snapshot(self, snap) -> None:
        self._view = self._tracker.update(snap, time.monotonic(), get_last_laps(self.options))
        super().update_snapshot(snap)

    def _cell(self, p: QPainter, x: float, y: float, w: float, label: str, value: str, color: str = theme.WHITE) -> None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL_ALT))
        p.drawRoundedRect(QRectF(x + 2, y + 1, w - 4, STAT_H - 3), 4, 4)
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(9, True))
        p.drawText(QRectF(x, y + 3, w, 12), Qt.AlignCenter, tr(label))
        p.setPen(QColor(color))
        p.setFont(fit_font(p, value, 16, w - 10, True))
        p.drawText(QRectF(x, y + 14, w, 22), Qt.AlignCenter, value)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = self._view
        # cabeçalho: faixa escura com a marca vermelha à esquerda e o estado à direita
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL_ALT))
        p.drawRect(QRectF(0, 0, w, HEAD_H - 4))
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, 4, HEAD_H - 4))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(15, True))
        p.drawText(QRectF(14, 0, w * 0.5, HEAD_H - 4), Qt.AlignVCenter | Qt.AlignLeft, f"STINT {v.stint_no}" if v.active else "STINT")
        if not v.active:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(13, True))
            p.drawText(QRectF(8, HEAD_H, w - 16, h - HEAD_H), Qt.AlignCenter | Qt.TextWordWrap, tr("SEM DADOS"))
            return
        snap = self.snapshot
        me = snap.player() if snap is not None else None
        in_pit = me is not None and me.status.value in ("pits", "garage")
        p.setPen(QColor(theme.YELLOW if in_pit else theme.GREEN))
        p.setFont(make_font(11, True))
        p.drawText(QRectF(w * 0.5, 0, w * 0.5 - 10, HEAD_H - 4), Qt.AlignVCenter | Qt.AlignRight, "BOX" if in_pit else tr("NA PISTA"))
        cw = w / 3
        dash = "-"
        fuel = f"{v.fuel_used_l:.1f} L" if v.fuel_used_l is not None else dash
        wear = f"-{v.wear_used_pct:.0f}%" if v.wear_used_pct is not None else dash
        y1 = HEAD_H
        self._cell(p, 0, y1, cw, "VOLTAS", str(v.laps))
        self._cell(p, cw, y1, cw, "TEMPO", _hms(v.time_s))
        self._cell(p, 2 * cw, y1, cw, "COMB.", fuel)
        y2 = y1 + STAT_H
        avg_label = "MÉDIA" if v.consistency_s is None else f"MÉDIA  ±{v.consistency_s:.2f}"
        self._cell(p, 0, y2, cw, avg_label, format_laptime(v.avg_s) if v.avg_s else dash)
        self._cell(p, cw, y2, cw, "MELHOR", format_laptime(v.best_s) if v.best_s else dash, theme.PURPLE)
        self._cell(p, 2 * cw, y2, cw, "PNEUS", wear)
        if not v.rows:
            return
        y = y2 + STAT_H + 4
        cols = (10, 56, 140, 222, 280)  # volta, tempo, Δ melhor, combustível, pneu
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(9, True))
        for x, lab, al in ((cols[0], "VOLTA", Qt.AlignLeft), (cols[1], "TEMPO", Qt.AlignLeft), (cols[2], "Δ MELHOR", Qt.AlignLeft),
                           (cols[3], "COMB.", Qt.AlignLeft), (cols[4], "PNEU", Qt.AlignLeft)):
            p.drawText(QRectF(x, y, 80, COLS_H), Qt.AlignVCenter | al, tr(lab))
        y += COLS_H
        for k, r in enumerate(v.rows):
            if y + ROW_H > h + 0.5:
                break
            if not r.valid:  # volta de box: fundo avermelhado (como as voltas inválidas do TinyPedal)
                bg = QColor(theme.RED)
                bg.setAlphaF(0.16)
                p.setPen(Qt.NoPen)
                p.setBrush(bg)
                p.drawRect(QRectF(0, y, w, ROW_H))
            elif k % 2:
                z = QColor(theme.PANEL_ALT)
                z.setAlphaF(0.6)
                p.setPen(Qt.NoPen)
                p.setBrush(z)
                p.drawRect(QRectF(0, y, w, ROW_H))
            if r.best:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.PURPLE))
                p.drawRect(QRectF(0, y, 3, ROW_H))
            p.setFont(make_font(12, True))
            p.setPen(QColor(theme.GRAY))
            p.drawText(QRectF(cols[0], y, 44, ROW_H), Qt.AlignVCenter | Qt.AlignLeft, f"{r.number}")
            p.setPen(QColor(theme.PURPLE if r.best else (theme.WHITE if r.valid else theme.GRAY)))
            p.drawText(QRectF(cols[1], y, 84, ROW_H), Qt.AlignVCenter | Qt.AlignLeft, format_laptime(r.time_s))
            if not r.valid:
                txt, col = "PIT", theme.RED
            elif r.best:
                txt, col = "BEST", theme.PURPLE
            elif r.delta_s is None:
                txt, col = "", theme.GRAY
            else:
                txt, col = f"+{r.delta_s:.3f}", (theme.RED if r.delta_s > 0.5 else theme.YELLOW if r.delta_s > 0.15 else theme.GREEN)
            p.setPen(QColor(col))
            p.drawText(QRectF(cols[2], y, 80, ROW_H), Qt.AlignVCenter | Qt.AlignLeft, txt)
            p.setPen(QColor(theme.WHITE if r.valid else theme.GRAY))
            p.setFont(make_font(11))
            p.drawText(QRectF(cols[3], y, 56, ROW_H), Qt.AlignVCenter | Qt.AlignLeft, f"{r.fuel_l:.2f}" if r.fuel_l is not None else "-")
            p.drawText(QRectF(cols[4], y, 54, ROW_H), Qt.AlignVCenter | Qt.AlignLeft, f"-{r.wear_pct:.1f}%" if r.wear_pct is not None else "-")
            y += ROW_H
