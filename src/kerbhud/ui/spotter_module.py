"""Módulo SPOTTER: aviso visual de carro ao lado (sem áudio). Estilo padrão: CÁPSULA vertical com contorno laranja e uma
pílula dentro que sobe e desce conforme a posição do carro (topo = à frente, base = atrás; no iRacing a posição é estimada pela
distância na pista do carro mais próximo); ao sair o carro, tudo some com fade. Estilo clássico (opção): duas barras altas, uma em cada borda da janela
(estique a janela para ficarem nas laterais da tela, com a sua visão do carro no meio). Cada barra acende em laranja
quando há carro ao lado, com animação: a barra entra deslizando da borda, a moldura pulsa e um brilho sobe pela barra
como um carro passando; a linha fina marca onde ele está (mais alto = à frente, mais baixo = atrás; no iRacing a posição
não é informada e a linha fica fixa). Barras apagadas somem com fade; ao editar o layout ficam sempre visíveis."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

from ..core.spotter import CAR_HALF_LEN_M, SpotterTracker, get_bar_w, get_gap, get_mode, get_style, pill_entry, pill_exit, pill_goal, pill_target
from . import theme
from .module_base import ModuleWindow, make_font

BAR_W = 46.0
FADE_S = 0.18
DEFAULT_MARK = 0.78  # posição da linha (0 = topo, 1 = base) quando não se sabe onde está o carro
TOP, BOTTOM = "#ffb347", "#e8650a"


class SpotterModule(ModuleWindow):
    PANEL_BG = False
    PROPORTIONAL = True  # a moldura vermelha abraça as cápsulas e escala junto com elas
    COMPANION = False  # True na janela de apoio (cápsula da direita no modo "separados")

    @property
    def sides(self) -> tuple[int, ...]:
        """Lados desenhados nesta janela: 0 = esquerda, 1 = direita."""
        if self.COMPANION:
            return (1,)
        return (0,) if get_mode(self.options) == "separate" else (0, 1)

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._tracker = SpotterTracker()
        self._sides = None
        self._alpha = [0.0, 0.0]
        self._pill = [0.5, 0.5]  # posição animada da pílula em cada cápsula (passa de 0..1 ao entrar/sair: é cortada)
        self._was_live = [False, False]
        self._dt = 0.0
        self._t = time.monotonic()

    def update_snapshot(self, snap) -> None:
        self._sides = self._tracker.update(snap)  # a cada snapshot: o tempo de espera conta em tempo real
        self._refresh_animating()
        super().update_snapshot(snap)

    def _targets(self) -> list[float]:
        n = self._sides if (self._sides is not None and self.snapshot is not None) else (0, 0)
        return [1.0 if c > 0 else 0.0 for c in n]

    def _refresh_animating(self) -> None:
        # animando enquanto alguma barra está visível (brilho/pulso contínuos) ou em fade
        self.is_animating = any(a > 0.0 or a != t for a, t in zip(self._alpha, self._targets()))

    def _step_fade(self) -> None:
        now = time.monotonic()
        dt = max(0.0, min(now - self._t, 0.25))
        self._dt = dt
        self._t = now
        for i, t in enumerate(self._targets()):
            a = self._alpha[i]
            self._alpha[i] = min(t, a + dt / FADE_S) if a < t else max(t, a - dt / FADE_S)
        self._refresh_animating()

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        self._step_fade()
        sides = self._sides if self.snapshot is not None else None
        if sides is None and self.snapshot is not None and self.snapshot.connected and self._edit:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(13, True))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, "spotter sem dados")
        draw_sides = self.sides
        single = len(draw_sides) == 1
        bw = min(float(get_bar_w(self.options)), w - 8.0)  # a janela já abraça as cápsulas (ver spotter_design_size)
        top, bh = 4.0, max(20.0, h - 8.0)
        offs = self._tracker.offsets
        xs = (4.0, w - 4.0 - bw)
        for i, x in ((0, xs[0]), (1, xs[1])):  # 0 = esquerda, 1 = direita
            if i not in draw_sides:
                continue
            if single:
                x = (w - bw) / 2  # janela só de um lado: a cápsula fica centralizada
            alpha = max(self._alpha[i], 0.28 if self._edit else 0.0)
            if alpha <= 0.01:
                continue
            n = sides[i] if sides is not None else 0
            a = self._alpha[i]
            slide = (1.0 - a) ** 2 * bw * 0.9  # entra deslizando da borda e sai de volta para ela
            p.save()
            p.setOpacity(p.opacity() * alpha)
            live = self._tracker.live[i]
            if live and not self._was_live[i]:
                self._pill[i] = pill_entry(offs[i])  # carro chegando: a barra entra pela ponta de onde ele vem
            self._was_live[i] = live
            if n >= 2:
                goal = pill_target(offs[i], n)
            elif live:
                goal = pill_goal(offs[i])
            else:
                goal = pill_exit(self._pill[i])  # o carro saiu da lateral: a barra sai pela ponta e a moldura some
            if n:  # só persegue a posição enquanto há carro; sem carro, fica onde estava e some com o fade
                self._pill[i] += (goal - self._pill[i]) * (1.0 - math.exp(-self._dt * 14.0))
            if get_style(self.options) == "capsule":
                self._capsule(p, x + (-slide if i == 0 else slide), top, bw, bh, n, self._pill[i], time.monotonic())
            else:
                self._bar(p, x + (-slide if i == 0 else slide), top, bw, bh, n, offs[i], time.monotonic(), self._pill[i])
            p.restore()

    @staticmethod
    def _capsule(p: QPainter, x: float, y0: float, bw: float, bh: float, n: int, frac: float, now: float) -> None:
        """Cápsula vertical com contorno laranja; a pílula de dentro sobe e desce conforme a posição do carro."""
        pulse = 0.5 + 0.5 * math.sin(now * 2 * math.pi * 1.8) if n else 0.0
        edge = QColor(TOP)
        edge.setAlphaF(0.75 + 0.25 * pulse if n else 0.35)
        p.setPen(QPen(edge, 2.5))
        p.setBrush(QColor(8, 8, 12, 150))
        p.drawRoundedRect(QRectF(x, y0, bw, bh), bw / 2, bw / 2)
        pad = 6.0
        ix, iy, iw, ih = x + pad, y0 + pad, bw - 2 * pad, bh - 2 * pad
        two = n >= 2
        ph = ih * (0.30 if two else 0.38)
        spots = [0.0, 1.0] if two else [frac]  # a pílula pode passar das pontas: ela é cortada pela cápsula (entra e sai)
        grad = QLinearGradient(QPointF(ix, iy), QPointF(ix, iy + ih))
        grad.setColorAt(0.0, QColor(TOP))
        grad.setColorAt(1.0, QColor(BOTTOM))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(ix, iy, iw, ih), iw / 2, iw / 2)
        p.save()
        p.setClipPath(clip)
        for f in spots:
            p.drawRoundedRect(QRectF(ix, iy + f * (ih - ph), iw, ph), iw / 2, iw / 2)
        p.restore()

    @staticmethod
    def _bar(p: QPainter, x: float, y0: float, bw: float, bh: float, n: int, off, now: float, frac: float = 0.5) -> None:
        pulse = 0.5 + 0.5 * math.sin(now * 2 * math.pi * 1.8) if n else 0.0
        edge = QColor(TOP) if n else QColor(255, 255, 255)
        edge.setAlphaF(0.16 + 0.34 * pulse if n else 0.16)
        p.setPen(QPen(edge, 1.5 + 1.5 * pulse))  # moldura que pulsa enquanto há carro ao lado
        p.setBrush(QColor(8, 8, 12, 165))
        p.drawRoundedRect(QRectF(x, y0, bw, bh), 10, 10)  # caixa escura translúcida
        pad = 6.0
        ix, iy, iw, ih = x + pad, y0 + pad, bw - 2 * pad, bh - 2 * pad
        grad = QLinearGradient(QPointF(ix, iy), QPointF(ix, iy + ih))
        grad.setColorAt(0.0, QColor(TOP))
        grad.setColorAt(1.0, QColor(BOTTOM))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        inner = QPainterPath()
        inner.addRoundedRect(QRectF(ix, iy, iw, ih), 6, 6)
        p.save()
        p.setClipPath(inner)  # a barra entra e sai pelas pontas: o que passa da moldura é cortado
        if n >= 2:  # dois carros: dois blocos
            gap = 6.0
            hh = (ih - gap) / 2
            for y in (iy, iy + hh + gap):
                p.drawRoundedRect(QRectF(ix, y, iw, hh), 6, 6)
            fill = QRectF(ix, iy, iw, ih)
        else:
            shift = max(-1.0, min(1.0, (frac - 0.5) / 1.3)) * ih  # 0 = barra cheia (carro ao lado); ±ih = toda fora
            fill = QRectF(ix, iy + shift, iw, ih)
            p.drawRoundedRect(fill, 6, 6)
        p.setClipRect(fill, Qt.IntersectClip)  # brilho e linha do carro andam junto com a barra
        if n:  # brilho que sobe pela barra, como um carro passando
            band = ih * 0.5
            top_y = iy + ih - ((now % 1.1) / 1.1) * (ih + band)
            sweep = QLinearGradient(QPointF(ix, top_y), QPointF(ix, top_y + band))
            sweep.setColorAt(0.0, QColor(255, 255, 255, 0))
            sweep.setColorAt(0.5, QColor(255, 255, 255, 120))
            sweep.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(sweep))
            p.drawRect(QRectF(ix, top_y, iw, band))
        # linha fina: onde está o carro (topo = 5,5 m à frente; base = 5,5 m atrás)
        lf = DEFAULT_MARK if off is None else 0.5 - max(-1.0, min(1.0, off / CAR_HALF_LEN_M)) * 0.5
        y = iy + 4 + lf * (ih - 8)
        p.setPen(QPen(QColor(255, 255, 255, 215), 1.5))
        p.drawLine(QPointF(ix + 2, y), QPointF(ix + iw - 2, y))
        p.restore()


class SpotterRightModule(SpotterModule):
    """Janela de apoio do SPOTTER no modo "separados": só a cápsula da DIREITA (a principal fica com a esquerda).
    Usa as mesmas opções do SPOTTER."""
    COMPANION = True
