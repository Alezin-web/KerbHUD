"""Módulo INDICADORES (antigo STATUS): faixas que acendem quando algo importa (largada, amarela, azul, bandeirada, box,
reparo, pouco combustível, tráfego...). A versão e a conexão ficam na janela principal.

Dois modos: só as faixas ACESAS (o painel some quando nada importa) ou TODAS sempre visíveis (apagadas quando inativas).
"""
from __future__ import annotations

import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core.i18n import tr
from ..core.indicators import (COLORS, FADE_S, DESIGN_W, PAD, ROW_GAP, ROW_H, IndicatorTracker, enabled_keys, get_mode, max_rows, visible_rows)
from ..core.model import Snapshot
from . import theme
from .module_base import ModuleWindow, fit_font, make_font


class IndicatorsModule(ModuleWindow):
    PANEL_BG = False  # sem quadro de fundo: só as faixas
    PROPORTIONAL = True  # a moldura vermelha abraça as faixas e o tamanho muda só a escala

    def __init__(self, *a, **k) -> None:
        super().__init__(*a, **k)
        self._tracker = IndicatorTracker()
        self._inds: list = []
        self._alpha: dict[str, float] = {}  # opacidade atual de cada faixa (fade)
        self._ghost: dict = {}  # última versão acesa de cada faixa, para ela poder apagar suavemente
        self._t_prev = time.monotonic()

    def update_snapshot(self, snap: Snapshot) -> None:
        now = time.monotonic()
        self._inds = self._tracker.update(snap, now, self.options)
        step = max(now - self._t_prev, 0.0) / FADE_S
        self._t_prev = now
        always = get_mode(self.options) == "all"
        for i in self._inds:
            a = self._alpha.get(i.key, 0.0)
            if i.lit:
                self._ghost[i.key] = i
                a = min(1.0, a + step)
            else:
                a = max(0.0, a - step)
            self._alpha[i.key] = a
        super().update_snapshot(snap)

    def _rows(self) -> list:
        """Faixas a desenhar: acesas + as que ainda estão apagando (fade). No modo "todos" não há fade de presença."""
        if get_mode(self.options) == "all":
            return visible_rows(self._inds, self.options)
        on = set(enabled_keys(self.options))
        rows = []
        for i in self._inds:
            if i.key not in on:
                continue
            if i.lit:
                rows.append(i)
            elif self._alpha.get(i.key, 0.0) > 0.01 and i.key in self._ghost:
                rows.append(self._ghost[i.key])
        return rows[:max_rows(self.options)]

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        rows = self._rows()
        always = get_mode(self.options) == "all"
        y = PAD
        for ind in rows:
            if y + ROW_H > h + 0.5:
                break
            lit = ind.lit or not always
            al = 1.0 if always else self._alpha.get(ind.key, 1.0)
            p.save()
            p.setOpacity(p.opacity() * al)
            bg, fg = COLORS[ind.key]
            rect = QRectF(0, y, w, ROW_H)
            p.setPen(Qt.NoPen)
            if lit:
                p.setBrush(QColor(bg))
            else:  # modo "sempre visível": faixa apagada
                dim = QColor(theme.PANEL_ALT)
                dim.setAlphaF(0.85)
                p.setBrush(dim)
            p.drawRect(rect)  # bloco chapado, sem cantos arredondados (estilo "placa")
            if not lit:
                p.setBrush(QColor(bg))
                p.drawRect(QRectF(0, y, 5, ROW_H))  # só a marca de cor
            p.setPen(QColor(fg if lit else theme.GRAY))
            text = ind.label
            if lit and ind.detail:
                d = tr(ind.detail) if ind.key == "start" and ind.detail in ("READY", "SET", "GO") else ind.detail
                text = f"{ind.label}  {d}"
            p.setFont(fit_font(p, text, 16, w - 12, True))
            p.drawText(rect, Qt.AlignCenter, text)  # texto centralizado em negrito
            p.restore()
            y += ROW_H + ROW_GAP
