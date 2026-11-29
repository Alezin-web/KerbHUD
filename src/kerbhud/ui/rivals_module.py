"""Módulo RIVAIS: os carros logo à frente e atrás de mim, com diferença de tempo, voltas, paradas e pneu.

A diferença é negativa para quem está à minha frente e positiva para quem está atrás. As paradas são contadas pelo
KerbHUD desde que ele começou a ver a sessão (o jogo não informa). O que o jogo não informa fica em branco.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.classes import class_style
from ..core.i18n import tr
from ..core.laptiming import format_lap
from ..core.rivals import RivalTracker, get_count, get_scope
from ..core.tires import compound_color
from . import theme
from .module_base import ModuleWindow, make_font

HEADER_H = 26.0


class RivalsModule(ModuleWindow):
    REPAINT_HZ = 10

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._tracker = RivalTracker()
        self._view = None

    def update_snapshot(self, snap) -> None:
        if snap is not None:
            o = self.options
            self._view = self._tracker.update(snap, get_count(o, "rows_ahead"), get_count(o, "rows_behind"), get_scope(o))
        super().update_snapshot(snap)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        v = self._view if self.snapshot is not None else None
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QColor(theme.LINE))
        p.drawRect(QRectF(0, 0, w, 3))
        if v is None or not v.rows:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(15, True))
            p.drawText(QRectF(8, 0, w - 16, h), Qt.AlignCenter, tr(v.message if v and v.message else "Aguardando dados"))
            return
        o = self.options
        cols = [("pos", 34.0, "center"), ("num", 52.0, "center"), ("name", 0.0, "left"), ("gap", 78.0, "right")]
        if o.get("show_last", True) is not False:
            cols.append(("last", 92.0, "right"))
        if o.get("show_best", True) is not False:
            cols.append(("best", 92.0, "right"))
        if o.get("show_pits", True) is not False:
            cols.append(("pits", 44.0, "center"))
        if o.get("show_tire", True) is not False:
            cols.append(("tire", 34.0, "center"))
        fixed = sum(c[1] for c in cols)
        name_w = max(60.0, w - 12 - fixed)
        xs, x = {}, 6.0
        for key, cw, al in cols:
            cw = name_w if key == "name" else cw
            xs[key] = (x, cw, al)
            x += cw
        heads = {"pos": "P", "num": "#", "name": tr("PILOTO"), "gap": tr("DIF."), "last": tr("ÚLTIMA"),
                 "best": tr("MELHOR"), "pits": tr("PIT"), "tire": ""}
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(10, True))
        for key, (cx, cw, al) in xs.items():
            p.drawText(QRectF(cx, 5, cw, HEADER_H - 6), self._al(al) | Qt.AlignVCenter, heads[key])
        n = len(v.rows)
        rh = max(18.0, (h - HEADER_H - 4) / n)
        fs = max(10.0, min(22.0, rh * 0.52))
        y = HEADER_H
        for r in v.rows:
            self._row(p, r, xs, y, rh, fs, w)
            y += rh

    @staticmethod
    def _al(a: str):
        return {"left": Qt.AlignLeft, "right": Qt.AlignRight, "center": Qt.AlignHCenter}[a]

    def _row(self, p: QPainter, r, xs, y: float, rh: float, fs: float, w: float) -> None:
        c = r.car
        me = r.role == "me"
        if me:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.PANEL_ALT))
            p.drawRect(QRectF(0, y, w, rh))
        sty = class_style(c.class_name, c.class_color, self.snapshot.sim if self.snapshot else None)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(sty.color))
        p.drawRect(QRectF(0, y + 2, 3, rh - 4))
        p.setFont(make_font(fs, True))
        base = theme.GOLD if me else theme.WHITE
        dim = QColor(theme.GRAY)
        mid = Qt.AlignVCenter

        def put(key: str, text: str, color=None):
            cx, cw, al = xs[key]
            p.setPen(QColor(color or base))
            p.drawText(QRectF(cx, y, cw - 4, rh), self._al(al) | mid, text)

        put("pos", "-" if r.position is None else str(r.position))
        put("num", f"#{c.car_number}" if c.car_number else "-")
        put("name", c.driver_name or "-")
        if not me:
            g = r.gap_s
            put("gap", "-" if g is None else f"{g:+.1f}", theme.GRAY if g is None else (theme.GREEN if g > 0 else theme.RED))
        if "last" in xs:
            put("last", format_lap(c.last_lap), theme.GRAY if c.last_lap is None else None)
        if "best" in xs:
            put("best", format_lap(c.best_lap), theme.GRAY if c.best_lap is None else None)
        if "pits" in xs:
            put("pits", "PIT" if r.in_pit else (str(r.pits) if r.pits else "-"), theme.YELLOW if r.in_pit else (None if r.pits else theme.GRAY))
        if "tire" in xs and c.tire:
            cx, cw, _ = xs["tire"]
            put("tire", c.tire, compound_color(c.tire))
        del dim
