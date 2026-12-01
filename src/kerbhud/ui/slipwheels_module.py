"""Módulo SLIP ANGLE (por roda): quatro leituras (FL FR / RL RR) com barras ANIMADAS que crescem do centro para fora, o
valor atual em branco e o PICO recente em laranja (a marca vermelha na barra). Só o LMU informa o slip de cada roda; no
iRacing o módulo avisa que não há dado (o ângulo do corpo continua nos Inputs/Telemetria)."""
from __future__ import annotations

import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.i18n import tr
from ..core.slipwheels import RANGE_DEG, SlipPeaks, slip_wheels
from . import theme
from .module_base import ModuleWindow, make_font

ORANGE = "#ff8a1f"
HEAD_H = 24.0
ROW_H = 44.0
BAR_MAX = 78.0  # largura da barra com RANGE_DEG
SMOOTH_S = 0.12  # constante de tempo da animação das barras


class SlipWheelsModule(ModuleWindow):
    REPAINT_HZ = 30

    def __init__(self, *a, **k) -> None:
        super().__init__(*a, **k)
        self._peaks = SlipPeaks()
        self._vals: dict | None = None
        self._peak: dict = {}
        self._bar: dict[str, float] = {}  # largura animada (0..1) por roda
        self._t = time.monotonic()

    def update_snapshot(self, snap) -> None:
        now = time.monotonic()
        self._vals = slip_wheels(snap) if snap is not None and snap.connected else None
        self._peak = self._peaks.update(self._vals, now)
        dt = max(now - self._t, 0.0)
        self._t = now
        k = min(1.0, dt / SMOOTH_S)
        moving = False
        for c in ("fl", "fr", "rl", "rr"):
            v = None if self._vals is None else self._vals.get(c)
            target = min(abs(v) / RANGE_DEG, 1.0) if v is not None else 0.0
            cur = self._bar.get(c, 0.0)
            new = cur + (target - cur) * k
            self._bar[c] = new
            moving = moving or abs(new - target) > 0.002
        self.is_animating = self._vals is not None and (moving or any(self._peak.values()))
        super().update_snapshot(snap)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, 3))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(13, True))
        p.drawText(QRectF(0, 4, w, HEAD_H - 4), Qt.AlignCenter, tr("SLIP ANGLE"))
        if self._vals is None:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(12, True))
            p.drawText(QRectF(10, HEAD_H, w - 20, h - HEAD_H), Qt.AlignCenter | Qt.TextWordWrap, tr("Só o Le Mans Ultimate informa o slip de cada roda"))
            return
        cx = w / 2
        for row, (left, right) in enumerate((("fl", "fr"), ("rl", "rr"))):
            y = HEAD_H + 4 + row * ROW_H
            for corner, side in ((left, -1), (right, 1)):
                self._wheel(p, corner, side, cx, y, w)

    def _wheel(self, p: QPainter, corner: str, side: int, cx: float, y: float, w: float) -> None:
        v = None if self._vals is None else self._vals.get(corner)
        cur = abs(v) if v is not None else None
        peak = self._peak.get(corner, 0.0)
        bw = self._bar.get(corner, 0.0) * BAR_MAX
        bh = 16.0
        by = y + (ROW_H - bh) / 2 - 2
        # barra animada, do centro para fora
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ORANGE))
        x0 = cx - bw if side < 0 else cx
        p.drawRect(QRectF(x0, by, bw, bh))
        # pico: marca vermelha na ponta do pico
        pk = min(peak / RANGE_DEG, 1.0) * BAR_MAX
        if peak > 0.05:
            p.setBrush(QColor(theme.RED))
            mx = cx - pk - 2 if side < 0 else cx + pk
            p.drawRect(QRectF(mx, by - 3, 2, bh + 6))
        # números: pico (laranja) e atual (branco) no lado de fora
        p.setFont(make_font(15, True))
        cur_txt = f"{cur:.1f}" if cur is not None else "-"
        pk_txt = f"{peak:.1f}" if peak > 0.05 else "-"
        if side < 0:
            p.setPen(QColor(theme.WHITE if cur is not None else theme.GRAY))
            p.drawText(QRectF(8, y, 44, ROW_H - 4), Qt.AlignVCenter | Qt.AlignLeft, cur_txt)
            p.setPen(QColor(ORANGE if peak > 0.05 else theme.GRAY))
            p.drawText(QRectF(52, y, 44, ROW_H - 4), Qt.AlignVCenter | Qt.AlignLeft, pk_txt)
        else:
            p.setPen(QColor(ORANGE if peak > 0.05 else theme.GRAY))
            p.drawText(QRectF(w - 96, y, 44, ROW_H - 4), Qt.AlignVCenter | Qt.AlignRight, pk_txt)
            p.setPen(QColor(theme.WHITE if cur is not None else theme.GRAY))
            p.drawText(QRectF(w - 52, y, 44, ROW_H - 4), Qt.AlignVCenter | Qt.AlignRight, cur_txt)
