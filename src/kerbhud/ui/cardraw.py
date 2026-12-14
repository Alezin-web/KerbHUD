"""Carro de corrida visto de cima, desenhado pelo Kerb (bússola do Clima e Vento, módulo Freios)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

from . import theme

#: posição das rodas no desenho (fração da meia-largura u, e do comprimento v: 0 = bico, 1 = traseira)
WHEEL_V = {"fl": 0.19, "fr": 0.19, "rl": 0.75, "rr": 0.75}
WHEEL_U = {"fl": -0.98, "fr": 0.98, "rl": -0.98, "rr": 0.98}
HALF_W = 0.25  # meia-largura do carro em fração do comprimento


def wheel_point(cx: float, cy: float, length: float, corner: str) -> tuple[float, float]:
    """Centro da roda `corner` (fl/fr/rl/rr) no desenho de `draw_car`."""
    return cx + WHEEL_U[corner] * length * HALF_W, cy - length / 2 + WHEEL_V[corner] * length


def smooth_path(pts: list) -> QPainterPath:
    """Contorno fechado e suave passando pelos pontos (Catmull-Rom)."""
    path = QPainterPath()
    n = len(pts)
    path.moveTo(QPointF(*pts[0]))
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0, p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0, p2[1] - (p3[1] - p1[1]) / 6.0)
        path.cubicTo(QPointF(*c1), QPointF(*c2), QPointF(*p2))
    path.closeSubpath()
    return path


def draw_car(p: QPainter, cx: float, cy: float, length: float) -> None:
    """Carro de corrida (GT) visto de cima, de bico para cima — desenho próprio do Kerb: para-lamas largos,
    cintura fina, cockpit de vidro, retrovisores, aerofólio e as faixas vermelhas do Kerb."""
    L, hw = length, length * 0.25  # comprimento e meia-largura
    top = cy - L / 2

    def pt(u, v):  # u: -1 (esq.) .. 1 (dir.) da meia-largura; v: 0 (bico) .. 1 (traseira)
        return (cx + u * hw, top + v * L)
    p.setPen(Qt.NoPen)
    for v0, v1 in ((0.11, 0.27), (0.66, 0.84)):  # pneus (aparecem para fora da carroceria)
        for side in (-1, 1):
            x0, y0 = pt(side * 0.8 if side > 0 else -1.16, v0)
            p.setBrush(QColor(58, 60, 68))
            p.drawRoundedRect(QRectF(x0, y0, hw * 0.36, L * (v1 - v0)), hw * 0.12, hw * 0.12)
            p.setBrush(QColor(30, 31, 37))  # banda de rodagem
            p.drawRoundedRect(QRectF(x0 + hw * 0.07, y0 + L * 0.015, hw * 0.22, L * (v1 - v0 - 0.03)), hw * 0.08,
                              hw * 0.08)
    right = [(0.14, 0.0), (0.5, 0.025), (0.8, 0.09), (0.93, 0.19), (0.86, 0.31), (0.66, 0.42), (0.68, 0.54),
             (0.9, 0.66), (0.97, 0.79), (0.92, 0.93), (0.76, 1.0)]
    outline = [pt(u, v) for u, v in right] + [pt(-u, v) for u, v in reversed(right)]
    body = smooth_path(outline)
    shade = QLinearGradient(QPointF(cx - hw, cy), QPointF(cx + hw, cy))  # volume: bordas mais escuras
    shade.setColorAt(0.0, QColor(110, 113, 124))
    shade.setColorAt(0.5, QColor(214, 217, 225))
    shade.setColorAt(1.0, QColor(110, 113, 124))
    p.setBrush(QBrush(shade))
    p.drawPath(body)
    def quad(pts, color):
        path = QPainterPath()
        path.moveTo(QPointF(*pt(*pts[0])))
        for q in pts[1:]:
            path.lineTo(QPointF(*pt(*q)))
        path.closeSubpath()
        p.setBrush(color)
        p.drawPath(path)
    glass = QLinearGradient(QPointF(cx, top + L * 0.3), QPointF(cx, top + L * 0.42))  # para-brisa com reflexo
    glass.setColorAt(0.0, QColor(84, 98, 118))
    glass.setColorAt(1.0, QColor(24, 26, 33))
    quad([(-0.5, 0.3), (0.5, 0.3), (0.62, 0.42), (-0.62, 0.42)], QBrush(glass))
    quad([(-0.62, 0.42), (0.62, 0.42), (0.6, 0.6), (-0.6, 0.6)], QBrush(shade))  # teto (mesmo volume da carroceria)
    quad([(-0.6, 0.6), (0.6, 0.6), (0.48, 0.68), (-0.48, 0.68)], QColor(30, 32, 40))  # vidro traseiro
    for side in (-1, 1):  # vidros laterais
        quad([(side * 0.62, 0.43), (side * 0.7, 0.44), (side * 0.68, 0.59), (side * 0.6, 0.59)], QColor(30, 32, 40))
    p.setBrush(QColor(theme.RED))  # faixas do Kerb de ponta a ponta (passam por cima do teto)
    for v0, v1 in ((0.02, 0.3), (0.42, 0.6), (0.68, 0.93)):
        for u in (-0.17, 0.07):
            x0, y0 = pt(u, v0)
            p.drawRect(QRectF(x0, y0, hw * 0.1, L * (v1 - v0)))
    p.setPen(QPen(QColor(255, 255, 255, 110), 1.0))  # reflexo no para-brisa
    p.drawLine(QPointF(*pt(-0.3, 0.325)), QPointF(*pt(0.2, 0.32)))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(60, 62, 72))  # retrovisores
    for side in (-1, 1):
        x0, y0 = pt(side * 0.62 if side > 0 else -0.86, 0.37)
        p.drawRoundedRect(QRectF(x0, y0, hw * 0.24, L * 0.035), 1.0, 1.0)
    p.setBrush(QColor(255, 244, 214, 230))  # faróis
    for side in (-1, 1):
        p.drawEllipse(QPointF(*pt(side * 0.5, 0.06)), hw * 0.13, L * 0.018)
    p.setBrush(QColor(38, 40, 48))  # splitter dianteiro
    x0, y0 = pt(-0.62, -0.012)
    p.drawRoundedRect(QRectF(x0, y0, hw * 1.24, L * 0.022), 1.0, 1.0)
    p.setBrush(QColor(38, 40, 48))  # aerofólio com as placas laterais
    x0, y0 = pt(-1.02, 0.93)
    p.drawRoundedRect(QRectF(x0, y0, hw * 2.04, L * 0.065), 1.5, 1.5)
    for side in (-1, 1):
        x0, y0 = pt(side * 0.96 if side > 0 else -1.06, 0.9)
        p.drawRect(QRectF(x0, y0, hw * 0.1, L * 0.11))
