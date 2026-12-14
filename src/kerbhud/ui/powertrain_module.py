"""Módulo MOTOR + HÍBRIDO: água, óleo, pressões/turbo e avisos do motor; bateria, entrega (deploy) e recuperação
(regen) do híbrido, com o gráfico da carga da bateria. Só aparece o que o carro/simulador publica."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from ..core import powertrain as P
from ..core.i18n import tr
from . import theme
from .module_base import ModuleWindow, make_font

LEVEL_COLOR = {"cold": "#4cb3ee", "ok": theme.WHITE, "hot": "#ff9a2e", "over": theme.RED, "none": theme.GRAY}
DEPLOY, REGEN = "#ff9a2e", theme.GREEN
STATE_TEXT = {"deploy": ("DEPLOY", DEPLOY), "regen": ("REGEN", REGEN), "idle": ("PARADO", theme.GRAY)}


def soc_color(soc: float) -> str:
    return theme.RED if soc < 20 else (theme.YELLOW if soc < 40 else theme.GREEN)


class PowertrainModule(ModuleWindow):
    REPAINT_HZ = None
    ANCHOR_TOPLEFT = True

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.history = P.SocHistory()

    def update_snapshot(self, snap) -> None:
        super().update_snapshot(snap)
        self.history.seconds = float(self._opts().graph_s)
        self.history.update(snap)

    def _opts(self) -> P.PowerOpts:
        return P.get_power_options(self.options)

    def layout_size(self, aw: float, ah: float) -> tuple[float, float]:
        sec = P.sections(self.snapshot, self._opts())
        if sec.empty:
            return aw, min(ah, P.TOP + P.HEAD + 44.0)
        return aw, min(ah, P.height(sec))

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        o = self._opts()
        sec = P.sections(self.snapshot, o)
        snap = self.snapshot
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, P.TOP))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(15, True))
        title = tr("MOTOR + HÍBRIDO") if sec.hybrid else tr("MOTOR")
        p.drawText(QRectF(12, P.TOP, w - 24, P.HEAD), Qt.AlignLeft | Qt.AlignVCenter, title)
        if sec.empty:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            msg = "Aguardando dados" if snap is None or not snap.connected else "SEM DADOS"
            p.drawText(QRectF(10, P.TOP + P.HEAD, w - 20, 44), Qt.AlignCenter, tr(msg))
            return
        eng = snap.engine if sec.engine else None
        if eng is not None and eng.map is not None and eng.map_max:
            self._pill(p, QRectF(w - 96, P.TOP + 5, 84, 20), tr("MAPA") + f" {eng.map}/{eng.map_max}", "#2a2a31",
                       theme.WHITE)
        y = P.TOP + P.HEAD
        if sec.warn:
            self._warning(p, w, y, eng.warnings)
            y += P.WARN_H
        if sec.engine:
            self._engine(p, w, y, eng, o)
            y += P.ENGINE_H
        if sec.hybrid:
            self._hybrid(p, w, y, snap.hybrid)
            y += P.HYB_H
        if sec.graph:
            self._graph(p, w, y, o)

    # ---- peças ------------------------------------------------------------ #
    @staticmethod
    def _pill(p: QPainter, r: QRectF, text: str, bg: str, fg: str) -> None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(bg))
        p.drawRoundedRect(r, 5, 5)
        p.setPen(QColor(fg))
        p.setFont(make_font(12, True))
        p.drawText(r, Qt.AlignCenter, text)

    @staticmethod
    def _label(p: QPainter, r: QRectF, text: str, align=Qt.AlignLeft, px: float = 12.0) -> None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(px, True))
        p.drawText(r, align | Qt.AlignVCenter, tr(text))

    def _warning(self, p: QPainter, w: float, y: float, warnings: tuple) -> None:
        pulse = 0.75 + 0.25 * math.sin(time.monotonic() * 6.0)
        self.is_animating = True
        c = QColor(theme.RED)
        c.setAlphaF(pulse)
        r = QRectF(10, y + 2, w - 20, P.WARN_H - 4)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(r, 5, 5)
        text = " · ".join(tr(P.WARN_TEXT.get(k, k)) for k in warnings[:2])
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(13, True))
        p.drawText(r, Qt.AlignCenter, text)

    def _engine(self, p: QPainter, w: float, y: float, e, o: P.PowerOpts) -> None:
        tiles = [("ÁGUA", P.fmt_temp(e.water_c, o.temp_unit), LEVEL_COLOR[P.temp_level("water", e.water_c)], None),
                 ("ÓLEO", P.fmt_temp(e.oil_c, o.temp_unit), LEVEL_COLOR[P.temp_level("oil", e.oil_c)], None)]
        if e.boost_bar is not None:
            tiles.append(("TURBO", f"{e.boost_bar:.2f} bar", theme.WHITE, min(e.boost_bar / 2.5, 1.0)))
        elif e.oil_press_bar is not None:
            tiles.append(("PRESSÃO ÓLEO", f"{e.oil_press_bar:.1f} bar", theme.WHITE, None))
        elif e.voltage is not None:
            tiles.append(("BATERIA 12V", f"{e.voltage:.1f} V", theme.WHITE, None))
        tiles = [t for t in tiles if t[1] != "-"]
        if not tiles:
            return
        gap = 6.0
        tw = (w - 20 - gap * (len(tiles) - 1)) / len(tiles)
        for k, (label, value, color, frac) in enumerate(tiles):
            r = QRectF(10 + k * (tw + gap), y + 4, tw, P.ENGINE_H - 10)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.PANEL_ALT))
            p.drawRoundedRect(r, 6, 6)
            self._label(p, QRectF(r.left(), r.top() + 4, r.width(), 18), label, Qt.AlignHCenter)
            p.setPen(QColor(color))
            p.setFont(make_font(22, True))
            p.drawText(QRectF(r.left(), r.top() + 22, r.width(), 30), Qt.AlignCenter, value)
            if frac is not None:
                bx, bw = r.left() + 10, r.width() - 20
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 30))
                p.drawRoundedRect(QRectF(bx, r.bottom() - 10, bw, 4), 2, 2)
                p.setBrush(QColor("#4cb3ee"))
                p.drawRoundedRect(QRectF(bx, r.bottom() - 10, max(bw * frac, 4), 4), 2, 2)

    def _hybrid(self, p: QPainter, w: float, y: float, hy) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
        p.drawLine(QPointF(10, y + 2), QPointF(w - 10, y + 2))
        self._label(p, QRectF(12, y + 4, 120, 22), "HÍBRIDO", px=13.0)
        if hy.state in STATE_TEXT:
            text, color = STATE_TEXT[hy.state]
            on = hy.state != "idle"
            self._pill(p, QRectF(w - 96, y + 6, 84, 20), tr(text), color if on else "#2a2a31", "#111" if on else theme.GRAY)
        # bateria: corpo com a ponta (+) e o preenchimento na cor da carga
        bx, by, bw, bh = 12.0, y + 32, w - 110.0, 34.0
        p.setPen(QPen(QColor(255, 255, 255, 90), 1.6))
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 6, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 90))
        p.drawRoundedRect(QRectF(bx + bw + 1, by + bh * 0.3, 5, bh * 0.4), 1.5, 1.5)
        if hy.soc_pct is not None:
            frac = min(max(hy.soc_pct / 100.0, 0.0), 1.0)
            p.setBrush(QColor(soc_color(hy.soc_pct)))
            if frac > 0.005:
                p.drawRoundedRect(QRectF(bx + 3, by + 3, max((bw - 6) * frac, 6), bh - 6), 4, 4)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(26, True))
            p.drawText(QRectF(bx + bw + 10, by - 4, w - (bx + bw + 10) - 10, bh + 8), Qt.AlignRight | Qt.AlignVCenter,
                       f"{hy.soc_pct:.0f}%")
        # potência agora (+ entregando / − recuperando)
        if hy.power_kw is not None:
            kw = hy.power_kw
            color = DEPLOY if kw > 2 else (REGEN if kw < -2 else theme.GRAY)
            p.setPen(QColor(color))
            p.setFont(make_font(18, True))
            sign = "+" if kw > 0.5 else ("−" if kw < -0.5 else "")
            p.drawText(QRectF(12, by + bh + 4, w / 2, 24), Qt.AlignLeft | Qt.AlignVCenter, f"{sign}{abs(kw):.0f} kW")
        # ajustes e extras (o que o carro publicar)
        extras = []
        if hy.lap_deploy_left_pct is not None:
            extras.append(("DEPLOY NA VOLTA", f"{hy.lap_deploy_left_pct:.0f}%"))
        if hy.deploy_mode is not None:
            extras.append(("MODO", f"{hy.deploy_mode:.0f}"))
        if hy.regen_level is not None:
            extras.append(("REGEN", f"{hy.regen_level:.0f}"))
        if hy.regen_gain is not None:
            extras.append(("REGEN", f"{hy.regen_gain:.0f}"))
        if hy.motor_temp_c is not None:
            extras.append(("MOTOR ELÉT.", P.fmt_temp(hy.motor_temp_c, self._opts().temp_unit)))
        cells = [(w / 2, by + bh + 4, w / 2 - 12)]  # 1º extra: na linha da potência, à direita
        col_w = (w - 24) / 2
        for k in range(4):  # os outros: duas colunas embaixo
            cells.append((12 + (k % 2) * col_w, by + bh + 30 + (k // 2) * 22, col_w - 8))
        for (label, value), (cx, cy, cw) in zip(extras, cells):
            self._label(p, QRectF(cx, cy, cw * 0.7, 22), label, Qt.AlignLeft, 11.0)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(15, True))
            p.drawText(QRectF(cx, cy, cw, 22), Qt.AlignRight | Qt.AlignVCenter, value)

    def _graph(self, p: QPainter, w: float, y: float, o: P.PowerOpts) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
        p.drawLine(QPointF(10, y + 2), QPointF(w - 10, y + 2))
        self._label(p, QRectF(12, y + 4, w - 24, 18), tr("BATERIA · ÚLTIMOS {} s").format(o.graph_s), px=11.0)
        gx, gy, gw, gh = 12.0, y + 24, w - 24.0, P.GRAPH_H - 30
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawRoundedRect(QRectF(gx, gy, gw, gh), 4, 4)
        p.setPen(QPen(QColor(255, 255, 255, 25), 1.0, Qt.DashLine))
        p.drawLine(QPointF(gx, gy + gh / 2), QPointF(gx + gw, gy + gh / 2))  # 50%
        pts = list(self.history.points)
        if len(pts) < 2:
            return
        t_end = pts[-1][0]
        span = float(o.graph_s)

        def xy(t, soc):
            return QPointF(gx + gw * (1.0 - (t_end - t) / span), gy + gh * (1.0 - min(max(soc, 0.0), 100.0) / 100.0))
        prev = None
        for t, soc, kw in pts:  # cada trecho na cor do que estava acontecendo: entregando, recuperando ou parado
            cur = xy(t, soc)
            if prev is not None:
                color = DEPLOY if kw > 2 else (REGEN if kw < -2 else "#9a9aa6")
                p.setPen(QPen(QColor(color), 2.2, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(prev, cur)
            prev = cur
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.WHITE))
        p.drawEllipse(prev, 3.0, 3.0)
