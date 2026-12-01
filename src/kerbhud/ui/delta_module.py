"""Módulo DELTA: diferença para a sua melhor volta, tempos da volta, setores e melhor teórica.

Em cima o delta grande (verde = mais rápido que a referência, vermelho = mais lento) com uma barra que cresce para o
lado; no meio ATUAL / ÚLTIMA / MELHOR; embaixo os setores (verde = igual ou melhor que o seu melhor setor, amarelo = mais
lento) e a melhor volta teórica (soma dos melhores setores). Sem dado, o campo mostra "-": nada é inventado.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.i18n import tr
from ..core.laptiming import AVG_LAPS, format_delta, format_lap, sector_gaps, sector_state
from . import theme
from .module_base import ModuleWindow, make_font

DELTA_RANGES = (1.0, 2.0, 5.0)
_SECTOR_COLOR = {"best": theme.GREEN, "slower": theme.YELLOW, "none": theme.WHITE}


def get_delta_range(options: dict) -> float:
    try:
        v = float(options.get("delta_range", 2.0))
    except (TypeError, ValueError):
        return 2.0
    return v if v in DELTA_RANGES else 2.0


def get_decimals(options: dict) -> int:
    return 2 if options.get("decimals") in (2, "2") else 3


class DeltaModule(ModuleWindow):
    REPAINT_HZ = 30  # o delta muda rápido, mas não precisa de 60 quadros por segundo

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        snap = self.snapshot
        t = snap.timing if snap is not None else None
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QColor(theme.LINE))
        p.drawRect(QRectF(0, 0, w, 3))
        if t is None:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(16, True))
            p.drawText(QRectF(8, 0, w - 16, h), Qt.AlignCenter, tr("SEM DADOS DE VOLTA"))
            return
        opts = self.options
        places = get_decimals(opts)
        y = 6.0
        # --- delta grande ---
        d = t.delta_s
        color = theme.WHITE if d is None else (theme.GREEN if d <= -0.0005 else (theme.RED if d >= 0.0005 else theme.WHITE))
        p.setPen(QColor(color))
        p.setFont(make_font(44, True))
        text = format_delta(d, places) if d is not None else tr("SEM REFERÊNCIA") if not t.has_reference else "-"
        if d is None and not t.has_reference:
            p.setFont(make_font(20, True))
            p.setPen(QColor(theme.GRAY))
        p.drawText(QRectF(0, y, w, 58), Qt.AlignCenter, text)
        if t.delta_source:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(10, True))
            p.drawText(QRectF(w - 70, y + 2, 64, 14), Qt.AlignRight | Qt.AlignVCenter,
                       tr("JOGO") if t.delta_source == "jogo" else tr("CALCULADO"))
        y += 60
        # --- barra do delta ---
        if opts.get("show_bar", True) is not False:
            self._bar(p, 10, y, w - 20, 12, d, get_delta_range(opts))
            y += 18
        # --- atual / última / melhor ---
        cells = [(tr("ATUAL"), t.current_s), (tr("ÚLTIMA"), t.last_s), (tr("MELHOR"), t.best_s)]
        if opts.get("show_avg", True) is not False:
            cells.append((tr("MÉDIA {}V").format(AVG_LAPS), getattr(t, "avg_s", None)))  # só aparece com 2+ voltas limpas
        col = (w - 20) / len(cells)
        big = 21 if len(cells) == 3 else 17
        for i, (label, val) in enumerate(cells):
            x = 10 + i * col
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(11 if len(cells) == 3 else 10, True))
            p.drawText(QRectF(x, y, col, 14), Qt.AlignCenter, label)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(big, True))
            p.drawText(QRectF(x, y + 14, col, 26), Qt.AlignCenter, format_lap(val))
        y += 46
        # --- setores + teórica ---
        if opts.get("show_sectors", True) is not False:
            self._sectors(p, 10, y, w - 20, t, opts.get("show_theoretical", True) is not False,
                          opts.get("show_sector_gap", False) is True)

    @staticmethod
    def _bar(p: QPainter, x: float, y: float, bw: float, bh: float, d, rng: float) -> None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.LINE))
        p.drawRect(QRectF(x, y, bw, bh))
        mid = x + bw / 2
        if d is not None:
            f = max(-1.0, min(1.0, d / rng))
            p.setBrush(QColor(theme.GREEN if f < 0 else theme.RED))
            half = bw / 2 * abs(f)
            p.drawRect(QRectF(mid - half if f < 0 else mid, y, half, bh))
        p.setBrush(QColor(theme.WHITE))
        p.drawRect(QRectF(mid - 1, y - 2, 2, bh + 4))

    @staticmethod
    def _sectors(p: QPainter, x: float, y: float, sw: float, t, show_theo: bool, show_gap: bool = False) -> None:
        n = max(len(t.best_sectors), len(t.last_sectors), len(t.sectors) + (1 if t.sector is not None else 0), 0)
        if n == 0:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(12, True))
            p.drawText(QRectF(x, y, sw, 22), Qt.AlignCenter, tr("Setores: faça uma volta completa"))
            return
        gaps = sector_gaps(t.last_sectors, t.best_sectors) if show_gap else []
        theo_w = 110.0 if show_theo else 0.0
        cw = (sw - theo_w) / n
        for i in range(n):
            done = i < len(t.sectors)
            current = t.sector == i
            val = t.sectors[i] if done else (t.last_sectors[i] if i < len(t.last_sectors) else None)
            state = sector_state(i, val, t.best_sectors) if done else "none"
            cx = x + i * cw
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.LINE))
            p.drawRect(QRectF(cx + 2, y, cw - 4, 36))
            if current:
                p.setBrush(QColor(theme.YELLOW))
                p.drawRect(QRectF(cx + 2, y, cw - 4, 3))
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(10, True))
            gap = gaps[i] if (not done and i < len(gaps)) else None
            if gap is None:
                p.drawText(QRectF(cx + 2, y + 3, cw - 4, 12), Qt.AlignCenter, f"S{i + 1}")
            else:  # última volta contra o melhor setor: "S1  +0.12" (0.00 = foi o seu melhor)
                p.drawText(QRectF(cx + 4, y + 3, cw / 2 - 4, 12), Qt.AlignLeft | Qt.AlignVCenter, f"S{i + 1}")
                p.setPen(QColor(theme.RED if gap > 0.0005 else theme.GREEN))
                p.drawText(QRectF(cx + cw / 2 - 2, y + 3, cw / 2 - 4, 12), Qt.AlignRight | Qt.AlignVCenter, f"{gap:+.2f}" if gap > 0.0005 else "0.00")
            p.setPen(QColor(_SECTOR_COLOR[state] if done else theme.GRAY))
            p.setFont(make_font(16, True))
            p.drawText(QRectF(cx + 2, y + 15, cw - 4, 20), Qt.AlignCenter, format_lap(val))
        if show_theo:
            tx = x + n * cw + 4
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(10, True))
            p.drawText(QRectF(tx, y + 3, theo_w - 4, 12), Qt.AlignCenter, tr("TEÓRICA"))
            p.setPen(QColor(theme.PURPLE))
            p.setFont(make_font(16, True))
            p.drawText(QRectF(tx, y + 15, theo_w - 4, 20), Qt.AlignCenter, format_lap(t.theoretical_s))
