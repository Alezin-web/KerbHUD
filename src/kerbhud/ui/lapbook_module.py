"""Módulo HISTÓRICO DE VOLTAS: as minhas voltas da sessão (a mais nova em cima), com diferença para a minha melhor,
setores, combustível gasto e velocidade máxima; em cima, melhor, média, consistência e a volta teórica."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core import lapbook as LB
from ..core.i18n import tr
from ..core.laptiming import format_delta
from ..core.textfmt import format_laptime
from . import theme
from .module_base import ModuleWindow, make_font

CLASS_BEST, MY_BEST = theme.PURPLE, theme.GREEN


class LapBookModule(ModuleWindow):
    REPAINT_HZ = 5  # muda a cada volta
    ANCHOR_TOPLEFT = True

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.book = LB.LapBook()

    def update_snapshot(self, snap) -> None:
        super().update_snapshot(snap)
        self.book.update(snap)

    def _opts(self) -> LB.BookOpts:
        return LB.get_book_options(self.options)

    def layout_size(self, aw: float, ah: float) -> tuple[float, float]:
        o = self._opts()
        n = min(len(self.book.laps), o.rows)
        h = LB.TOP + LB.HEAD + (LB.STATS_H if o.show_stats else 0.0) + LB.TITLES_H + LB.ROW_H * max(n, 1) + 8.0
        return aw, min(ah, h)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        o = self._opts()
        v = LB.build_view(self.book, self.snapshot, o.rows)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, LB.TOP))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(15, True))
        p.drawText(QRectF(12, LB.TOP, w - 24, LB.HEAD), Qt.AlignLeft | Qt.AlignVCenter, tr("HISTÓRICO DE VOLTAS"))
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(12, True))
        p.drawText(QRectF(12, LB.TOP, w - 24, LB.HEAD), Qt.AlignRight | Qt.AlignVCenter,
                   tr("{} voltas").format(v.count) if v.count != 1 else tr("1 volta"))
        y = LB.TOP + LB.HEAD
        if o.show_stats:
            self._stats(p, w, y, v)
            y += LB.STATS_H
        cols = self._cols(o)
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(11, True))
        for key, x, cw in cols:
            if key == "sectors":
                for i in range(3):
                    p.drawText(QRectF(x + i * cw / 3, y, cw / 3, LB.TITLES_H), Qt.AlignCenter, f"S{i + 1}")
            else:
                title = {"lap": "VOLTA", "time": "TEMPO", "delta": "DIF.", "fuel": "COMB.", "vmax": "V. MÁX"}[key]
                p.drawText(QRectF(x, y, cw, LB.TITLES_H), Qt.AlignCenter, tr(title))
        y += LB.TITLES_H
        if not v.rows:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(13, True))
            p.drawText(QRectF(12, y, w - 24, LB.ROW_H), Qt.AlignCenter, tr("— nenhuma volta completa ainda —"))
            return
        for k, row in enumerate(v.rows):
            self._row(p, w, y + k * LB.ROW_H, row, cols, k)

    def _cols(self, o: LB.BookOpts) -> list:
        x, out = LB.PAD, []
        for key in ("lap", "time") + tuple(c for c in LB.COLUMNS if c in o.columns):
            out.append((key, x, LB.COL_W[key]))
            x += LB.COL_W[key]
        return out

    def _stats(self, p: QPainter, w: float, y: float, v: LB.BookView) -> None:
        items = [("MELHOR", format_laptime(v.best_s) if v.best_s else "-"),
                 ("MÉDIA", format_laptime(v.avg_s) if v.avg_s else "-"),
                 ("±", f"{v.consistency_s:.2f}s" if v.consistency_s is not None else "-"),
                 ("TEÓRICA", format_laptime(v.theoretical_s) if v.theoretical_s else "-")]
        cw = (w - 2 * LB.PAD) / len(items)
        for k, (label, value) in enumerate(items):
            x = LB.PAD + k * cw
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(11, True))
            lw = float(p.fontMetrics().horizontalAdvance(tr(label)))
            p.drawText(QRectF(x, y, cw, LB.STATS_H), Qt.AlignLeft | Qt.AlignVCenter, tr(label))
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(x + lw + 5, y, cw - lw - 8, LB.STATS_H), Qt.AlignLeft | Qt.AlignVCenter, value)

    def _row(self, p: QPainter, w: float, y: float, row: LB.RowView, cols: list, k: int) -> None:
        r = row.rec
        if k % 2 == 0:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 10))
            p.drawRect(QRectF(LB.PAD - 4, y, w - 2 * LB.PAD + 8, LB.ROW_H))
        dim = r.pit
        main = theme.GRAY if dim else theme.WHITE
        for key, x, cw in cols:
            rect = QRectF(x, y, cw, LB.ROW_H)
            if key == "lap":
                p.setPen(QColor(theme.GRAY))
                p.setFont(make_font(13, True))
                p.drawText(rect, Qt.AlignCenter, f"{r.number}")
            elif key == "time":
                text = format_laptime(r.time_s)
                if row.kind:
                    color = CLASS_BEST if row.kind == "class_best" else MY_BEST
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(color))
                    p.drawRoundedRect(QRectF(x + 4, y + 2, cw - 8, LB.ROW_H - 4), 4, 4)
                    p.setPen(QColor(theme.WHITE))
                else:
                    p.setPen(QColor(main))
                p.setFont(make_font(14, True))
                p.drawText(rect, Qt.AlignCenter, text)
                if r.pit:
                    p.setPen(QColor(theme.GRAY))
                    p.setFont(make_font(9, True))
                    p.drawText(QRectF(x + cw - 26, y, 24, 10), Qt.AlignRight | Qt.AlignTop, tr("BOX"))
            elif key == "delta":
                p.setFont(make_font(13, True))
                if row.delta_s is None:
                    p.setPen(QColor(theme.GRAY))
                    p.drawText(rect, Qt.AlignCenter, "—" if not row.kind else tr("MELHOR"))
                else:
                    p.setPen(QColor(theme.RED if row.delta_s > 0.5 else (theme.YELLOW if row.delta_s > 0.15 else "#c9cad3")))
                    p.drawText(rect, Qt.AlignCenter, format_delta(row.delta_s, 3))
            elif key == "sectors":
                p.setFont(make_font(12, True))
                for i in range(3):
                    sr = QRectF(x + i * cw / 3, y, cw / 3, LB.ROW_H)
                    if len(r.sectors) == 3:
                        p.setPen(QColor(MY_BEST if row.best_sector[i] and not dim else main))
                        p.drawText(sr, Qt.AlignCenter, f"{r.sectors[i]:.3f}")
                    else:
                        p.setPen(QColor(theme.GRAY))
                        p.drawText(sr, Qt.AlignCenter, "—")
            elif key == "fuel":
                p.setPen(QColor(main))
                p.setFont(make_font(13, True))
                p.drawText(rect, Qt.AlignCenter, f"{r.fuel_l:.2f} L" if r.fuel_l is not None else "—")
            elif key == "vmax":
                p.setPen(QColor(main))
                p.setFont(make_font(13, True))
                p.drawText(rect, Qt.AlignCenter, f"{r.vmax_kmh:.0f}" if r.vmax_kmh is not None else "—")
