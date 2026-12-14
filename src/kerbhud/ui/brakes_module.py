"""Módulo FREIOS: discos (temperatura) e pressão em cada roda sobre o carro visto de cima, balanço, pedal com ABS e
travamento, e o desempenho de cada freada (entrada → saída, G máximo, distância e tempo).

O iRacing não publica a temperatura dos discos: nele as rodas mostram só a pressão de cada uma."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from ..core import brakes as B
from ..core.i18n import tr
from . import theme
from .cardraw import draw_car, wheel_point
from .module_base import ModuleWindow, make_font

LEVEL_COLOR = {"cold": "#4cb3ee", "warm": "#9fd36b", "ok": theme.GREEN, "hot": "#ff9a2e", "over": theme.RED,
               "none": theme.GRAY}
LEVEL_TEXT = {"cold": "FRIO", "warm": "AQUECENDO", "ok": "IDEAL", "hot": "QUENTE", "over": "MUITO QUENTE", "none": ""}
MATERIAL_TEXT = {"steel": "AÇO", "carbon": "CARBONO"}


def _fmt_temp(c: float, unit: str) -> str:
    return f"{c * 9 / 5 + 32:.0f}°F" if unit == "f" else f"{c:.0f}°C"


class BrakesModule(ModuleWindow):
    REPAINT_HZ = None  # o pedal e a pressão mudam a cada quadro
    ANCHOR_TOPLEFT = True

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tracker = B.BrakeTracker()
        self.scale = B.PressureScale()

    def update_snapshot(self, snap) -> None:
        super().update_snapshot(snap)
        self.tracker.update(snap)

    def _opts(self) -> B.BrakeOpts:
        return B.get_brake_options(self.options)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        o = self._opts()
        v = B.brake_view(self.snapshot, o, self.scale)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, B.TOP))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(15, True))
        p.drawText(QRectF(12, B.TOP, w - 24, B.HEAD), Qt.AlignLeft | Qt.AlignVCenter, tr("FREIOS"))
        if not v.has_data:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(10, B.TOP + B.HEAD, w - 20, 60), Qt.AlignCenter,
                       tr("Aguardando dados" if self.snapshot is None or not self.snapshot.connected else "SEM DADOS"))
            return
        if any(wv.temp_c is not None for wv in v.wheels):
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(12, True))
            p.drawText(QRectF(12, B.TOP, w - 24, B.HEAD), Qt.AlignRight | Qt.AlignVCenter,
                       tr("DISCOS DE {}").format(tr(MATERIAL_TEXT[v.material])))
        y = B.TOP + B.HEAD
        if "wheels" in o.items or "bias" in o.items:
            self._wheels(p, w, y, v, o)
            y += B.WHEELS_H
        if "pedal" in o.items:
            self._pedal(p, w, y, v)
            y += B.PEDAL_H
        if "last" in o.items:
            self._last(p, w, y)
            y += B.LAST_H
        if "history" in o.items:
            self._history(p, w, y, o)

    # ---- rodas ------------------------------------------------------------ #
    def _wheels(self, p: QPainter, w: float, y: float, v: B.BrakeView, o: B.BrakeOpts) -> None:
        cx, cy, length = w / 2, y + B.WHEELS_H / 2, B.WHEELS_H - 22
        draw_car(p, cx, cy, length)
        if "wheels" in o.items:
            for wv in v.wheels:
                self._wheel(p, w, cx, cy, length, wv, o)
        if "bias" in o.items and v.bias is not None:
            text = f"BB {v.bias:.1f}%"
            p.setFont(make_font(15, True))
            tw = float(p.fontMetrics().horizontalAdvance(text))
            r = QRectF(cx - tw / 2 - 9, cy - 13, tw + 18, 26)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1.0))
            p.setBrush(QColor(12, 12, 16, 230))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(QColor(theme.WHITE))
            p.drawText(r, Qt.AlignCenter, text)

    def _wheel(self, p: QPainter, w: float, cx: float, cy: float, length: float, wv: B.WheelView, o: B.BrakeOpts) -> None:
        wx, wy = wheel_point(cx, cy, length, wv.corner)
        left = wv.corner in ("fl", "rl")
        col = QColor(LEVEL_COLOR[wv.level])
        if wv.temp_c is not None:  # disco: anel na cor da temperatura, com brilho quando quente
            r = 11.0
            if wv.level in ("hot", "over"):
                glow = QColor(col)
                glow.setAlpha(70)
                p.setPen(Qt.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(wx, wy), r + 6, r + 6)
            p.setPen(QPen(col, 4.0))
            p.setBrush(QColor(16, 16, 20, 235))
            p.drawEllipse(QPointF(wx, wy), r, r)
            p.setPen(QPen(QColor(255, 255, 255, 60), 1.0))
            for k in range(6):  # furos do disco
                a = math.pi / 3 * k
                p.drawPoint(QPointF(wx + math.cos(a) * r * 0.5, wy + math.sin(a) * r * 0.5))
        # texto e barra de pressão do lado de fora
        bx0, bx1 = (10.0, wx - 22) if left else (wx + 22, w - 10.0)
        align = Qt.AlignRight if left else Qt.AlignLeft
        ty = wy - 24
        if wv.temp_c is not None:
            p.setPen(col)
            p.setFont(make_font(22, True))
            p.drawText(QRectF(bx0, ty, bx1 - bx0, 26), align | Qt.AlignVCenter, _fmt_temp(wv.temp_c, o.temp_unit))
            if LEVEL_TEXT[wv.level]:
                p.setPen(QColor(theme.GRAY))
                p.setFont(make_font(11, True))
                p.drawText(QRectF(bx0, ty + 26, bx1 - bx0, 14), align | Qt.AlignVCenter, tr(LEVEL_TEXT[wv.level]))
        else:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(12, True))
            txt = tr("PRESSÃO") + (f"  {wv.pressure * 100:.0f}%" if wv.pressure is not None else "")
            p.drawText(QRectF(bx0, ty + 6, bx1 - bx0, 18), align | Qt.AlignVCenter, txt)
        if wv.pressure is not None:  # barra fina de pressão (vermelha) logo abaixo
            bw = min(bx1 - bx0, 84.0)
            x0 = bx1 - bw if left else bx0
            by = ty + 42
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(QRectF(x0, by, bw, 5), 2.5, 2.5)
            frac = min(max(wv.pressure, 0.0), 1.0)
            if frac > 0.01:
                p.setBrush(QColor(theme.RED))
                fw = bw * frac
                p.drawRoundedRect(QRectF(x0 + (bw - fw if left else 0.0), by, fw, 5), 2.5, 2.5)

    # ---- pedal ------------------------------------------------------------ #
    def _pedal(self, p: QPainter, w: float, y: float, v: B.BrakeView) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
        p.drawLine(QPointF(10, y), QPointF(w - 10, y))
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(13, True))
        p.drawText(QRectF(12, y, 60, B.PEDAL_H), Qt.AlignLeft | Qt.AlignVCenter, tr("PEDAL"))
        x0, x1 = 70.0, w - 120.0
        cy = y + B.PEDAL_H / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 28))
        p.drawRoundedRect(QRectF(x0, cy - 5, x1 - x0, 10), 5, 5)
        pedal = min(max(v.pedal or 0.0, 0.0), 1.0)
        if pedal > 0.01:
            p.setBrush(QColor(theme.RED))
            p.drawRoundedRect(QRectF(x0, cy - 5, max((x1 - x0) * pedal, 10), 10), 5, 5)
        for k, (label, on, color) in enumerate((("ABS", v.abs_on, theme.GOLD), ("LOCK", v.lock_on, theme.RED))):
            r = QRectF(w - 112 + k * 52, cy - 11, 46, 22)
            p.setBrush(QColor(color) if on else QColor(255, 255, 255, 18))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(r, 5, 5)
            p.setPen(QColor("#111" if on else theme.GRAY))
            p.setFont(make_font(12, True))
            p.drawText(r, Qt.AlignCenter, label)

    # ---- desempenho de freada --------------------------------------------- #
    def _last(self, p: QPainter, w: float, y: float) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
        p.drawLine(QPointF(10, y), QPointF(w - 10, y))
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(13, True))
        p.drawText(QRectF(12, y + 4, w - 24, 18), Qt.AlignLeft | Qt.AlignVCenter, tr("ÚLTIMA FREADA"))
        b = self.tracker.last
        if b is None:
            p.drawText(QRectF(12, y + 24, w - 24, 30), Qt.AlignLeft | Qt.AlignVCenter, tr("— ainda nenhuma —"))
            return
        best = b.peak_g >= self.tracker.best_g - 1e-6 and len(self.tracker.history) > 1
        if best:
            p.setPen(QColor(theme.PURPLE))
            p.setFont(make_font(12, True))
            p.drawText(QRectF(12, y + 4, w - 24, 18), Qt.AlignRight | Qt.AlignVCenter, tr("MELHOR DA SESSÃO"))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(22, True))
        p.drawText(QRectF(12, y + 22, w * 0.55, 28), Qt.AlignLeft | Qt.AlignVCenter,
                   f"{b.v_in_kmh:.0f} → {b.v_out_kmh:.0f}")
        p.setPen(QColor(theme.PURPLE if best else theme.WHITE))
        p.drawText(QRectF(w * 0.5, y + 22, w * 0.5 - 12, 28), Qt.AlignRight | Qt.AlignVCenter, f"{b.peak_g:.1f} G")
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(12, True))
        extra = f"km/h   {b.dist_m:.0f} m   {b.time_s:.1f} s"
        if b.abs_s > 0.05:
            extra += f"   ABS {b.abs_s:.1f} s"
        if b.lock_s > 0.05:
            extra += f"   LOCK {b.lock_s:.1f} s"
        p.drawText(QRectF(12, y + 46, w - 24, 14), Qt.AlignLeft | Qt.AlignVCenter, extra)

    def _history(self, p: QPainter, w: float, y: float, o: B.BrakeOpts) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
        p.drawLine(QPointF(10, y), QPointF(w - 10, y))
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(12, True))
        p.drawText(QRectF(12, y + 2, w - 24, 18), Qt.AlignLeft | Qt.AlignVCenter, tr("FREADAS ANTERIORES"))
        rows = list(reversed(self.tracker.history[:-1]))[:o.history_n]
        p.setFont(make_font(13, True))
        for k, b in enumerate(rows):
            ry = y + 22 + k * B.HIST_ROW
            p.setPen(QColor("#c9cad3"))
            p.drawText(QRectF(12, ry, w * 0.5, B.HIST_ROW), Qt.AlignLeft | Qt.AlignVCenter,
                       f"{b.v_in_kmh:.0f} → {b.v_out_kmh:.0f}")
            p.drawText(QRectF(w * 0.45, ry, w * 0.25, B.HIST_ROW), Qt.AlignRight | Qt.AlignVCenter, f"{b.dist_m:.0f} m")
            best = abs(b.peak_g - self.tracker.best_g) < 1e-6
            p.setPen(QColor(theme.PURPLE if best else theme.WHITE))
            p.drawText(QRectF(w * 0.7, ry, w * 0.3 - 12, B.HIST_ROW), Qt.AlignRight | Qt.AlignVCenter, f"{b.peak_g:.1f} G")
