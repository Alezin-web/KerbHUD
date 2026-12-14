"""Módulo CLIMA E VENTO, no visual do Kerb (faixa vermelha no topo, rótulos cinza em caixa alta, valores em branco).

Clássico (vertical), de cima para baixo: temperatura da pista em destaque + chuva; linhas (ar, umidade, borracha,
céu); barra seca -> molhada com a descrição; bússola com o carro visto de cima, a seta do lado de onde o vento vem,
"de onde vem" e a velocidade. Barra (horizontal): a mesma coisa lado a lado. Só aparece o que o simulador informa e o
painel encolhe junto. A seta, a bússola e os números deslizam entre as leituras (o jogo manda aos saltos)."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

from ..core import windmon as W
from ..core.i18n import get_language, tr
from . import theme
from .module_base import ModuleWindow, make_font
from .cardraw import draw_car
from .weather_module import draw_sky

CARDINALS = {"pt-BR": ("N", "L", "S", "O"), "en": ("N", "E", "S", "W")}
WATER = "#4cb3ee"  # azul da chuva / pista molhada / vento
CAR = "#b4b7c2"
LABEL_PX, VALUE_PX = 14.0, 18.0


def _ang_step(cur, target, k):
    """Aproxima um ângulo do alvo pelo caminho mais curto (sem dar a volta inteira em 359° -> 0°)."""
    if target is None:
        return None
    if cur is None:
        return target
    d = (target - cur + 540.0) % 360.0 - 180.0
    return (cur + d * k) % 360.0


def _num_step(cur, target, k):
    if target is None:
        return None
    return target if cur is None else cur + (target - cur) * k


class WindMonitorModule(ModuleWindow):
    REPAINT_HZ = None  # a cada quadro: a bússola gira suave junto com o carro
    ANCHOR_TOPLEFT = True  # o painel encolhe a partir do canto de cima (não flutua no meio da janela)
    SMOOTH = 6.0  # quão rápido a seta/bússola alcançam o valor novo (maior = mais rápido)

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._s = {}  # valores suavizados: rel, head, ms, wet
        self._s_t = None

    def _clock(self) -> float:
        return time.monotonic()

    # ---- dados suavizados ------------------------------------------------- #
    def _smooth(self) -> dict:
        w = self.snapshot.weather if self.snapshot is not None else None
        now = self._clock()
        dt = 0.0 if self._s_t is None else min(max(now - self._s_t, 0.0), 0.1)
        self._s_t = now
        k = 1.0 - math.exp(-dt * self.SMOOTH)
        s = self._s
        tgt = {"rel": None, "head": None, "ms": None, "wet": None}
        if w is not None:
            tgt = {"rel": w.wind_rel_deg, "head": w.heading_deg, "ms": w.wind_ms, "wet": w.wetness_pct}
        s["rel"] = _ang_step(s.get("rel"), tgt["rel"], k)
        s["head"] = _ang_step(s.get("head"), tgt["head"], k)
        s["ms"] = _num_step(s.get("ms"), tgt["ms"], k * 0.6)
        s["wet"] = _num_step(s.get("wet"), tgt["wet"], k * 0.6)

        def far(key, ang):
            a, b = s.get(key), tgt[key]
            if a is None or b is None:
                return False
            return abs((a - b + 540.0) % 360.0 - 180.0) > 0.3 if ang else abs(a - b) > 0.05
        self.fast_anim = far("rel", True) or far("head", True) or far("wet", False)
        self.is_animating = self.is_animating or self.fast_anim
        return s

    def _opts(self) -> W.WindOpts:
        return W.get_wind_options(self.options)

    # ---- painel ----------------------------------------------------------- #
    def panel_alpha(self) -> float:
        return self._opts().bg_pct / 100.0

    def hidden_by_state(self, snap) -> bool:
        return W.hidden_now(snap, self._opts())

    def layout_size(self, aw: float, ah: float) -> tuple[float, float]:
        o = self._opts()
        sec = W.sections(self.snapshot, o)
        if sec.empty:
            return aw, min(ah, 48.0)  # só a mensagem "sem dados"
        if o.design == "bar":
            return min(aw, W.bar_width(sec)), ah
        return aw, min(ah, W.classic_height(sec))

    # ---- desenho ---------------------------------------------------------- #
    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        o = self._opts()
        sec = W.sections(self.snapshot, o)
        uw = self.layout_size(w, h)[0]
        p.setPen(Qt.NoPen)  # faixa vermelha do Kerb (fora da opacidade dos dados: é a moldura)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, uw, W.TOP))
        p.setOpacity(self.effective_opacity * o.data_pct / 100.0)  # "Opacidade dos dados": só o conteúdo
        if sec.empty:
            snap = self.snapshot
            msg = "Aguardando dados" if snap is None or not snap.connected else "Sem dados de clima"
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(8, W.TOP, w - 16, 45), Qt.AlignCenter, tr(msg))
            return
        s = self._smooth()
        rows = {r.key: r for r in W.item_rows(self.snapshot, o)}
        if o.design == "bar":
            self._paint_bar(p, h, o, sec, rows, s)
        else:
            self._paint_classic(p, w, o, sec, rows, s)

    # ---- Clássico ---------------------------------------------------------- #
    def _paint_classic(self, p: QPainter, w: float, o: W.WindOpts, sec: W.Sections, rows: dict, s: dict) -> None:
        x0, x1 = W.PAD, w - W.PAD
        y = W.TOP + W.PAD
        wd = self.snapshot.weather
        first = True
        if sec.track or sec.rain:
            if sec.track:
                self._label(p, QRectF(x0, y, w / 2, 18), W.ITEM_SHORT["track"])
                self._road_icon(p, x0 + 1, y + 26, 16, 26)
                num, unit = W.temp_parts(wd.track_c, o.temp_unit)
                self._big_number(p, x0 + 24, y + 22, 34.0, num, unit, 14.0)
            if sec.rain:
                self._label(p, QRectF(w / 2, y, x1 - w / 2, 18), W.ITEM_SHORT["rain"], Qt.AlignRight)
                num = f"{wd.rain_pct:.0f}"
                p.setFont(make_font(15, True))
                uw_ = float(p.fontMetrics().horizontalAdvance("%"))
                p.setFont(make_font(24, True))
                nw = float(p.fontMetrics().horizontalAdvance(num))
                nx = x1 - uw_ - 3 - nw
                self._big_number(p, nx, y + 24, 24.0, num, "%", 15.0)
                draw_sky(p, nx - 22, y + 39, 12, "rain" if wd.rain_pct >= W.RAIN_NOW_PCT else (wd.sky or "cloudy"))
            y += W.HERO_H
            first = False
        for key in sec.rows:
            if not first:
                self._sep(p, x0, x1, y)
            first = False
            row = rows[key]
            self._label(p, QRectF(x0, y, w / 2, W.ROW_H), row.label)
            text = tr(row.value).upper() if key in ("grip", "sky") else row.value
            vx1 = x1
            p.setFont(make_font(VALUE_PX, True))
            p.setPen(QColor(theme.WHITE))
            p.drawText(QRectF(w / 2 - 40, y, vx1 - (w / 2 - 40), W.ROW_H), Qt.AlignRight | Qt.AlignVCenter, text)
            if key == "sky":
                tw = float(p.fontMetrics().horizontalAdvance(text))
                draw_sky(p, vx1 - tw - 16, y + W.ROW_H / 2, 10, wd.sky)
            y += W.ROW_H
        if sec.wet:
            if not first:
                self._sep(p, x0, x1, y)
            first = False
            self._label(p, QRectF(x0, y + 6, w, 18), W.ITEM_SHORT["wet"])
            self._wet_bar(p, x0, x1, y + 34, s.get("wet") or 0.0)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(17, True))
            p.drawText(QRectF(x0, y + 44, x1 - x0, 24), Qt.AlignCenter, tr(W.wet_text(wd.wetness_pct)))
            y += W.WET_H
        if sec.wind:
            if not first:
                self._sep(p, x0, x1, y)
            self._label(p, QRectF(x0, y + 6, w, 18), W.ITEM_SHORT["wind"])
            r = W.COMPASS_R
            self._compass(p, w / 2, y + 30 + r + 2, r, o, s)
            kind = W.wind_kind(s.get("rel"))
            if kind:
                p.setPen(QColor("#c9cad3"))
                p.setFont(make_font(16, True))
                p.drawText(QRectF(x0, y + 30 + 2 * r + 8, x1 - x0, 22), Qt.AlignCenter, tr(kind))
            self._wind_speed(p, x0, y + 30 + 2 * r + 34, s.get("ms"), o, 34.0)

    # ---- Barra ------------------------------------------------------------ #
    def _paint_bar(self, p: QPainter, h: float, o: W.WindOpts, sec: W.Sections, rows: dict, s: dict) -> None:
        wd = self.snapshot.weather
        x = W.PAD
        top, bot = W.TOP + 6, h - 8
        if sec.wind:
            r = 36.0
            self._compass(p, x + W.BAR_COMPASS_W / 2, (top + bot) / 2, r, o, s, small=True)
            x += W.BAR_COMPASS_W
            self._label(p, QRectF(x, top + 2, W.BAR_WIND_W, 18), W.ITEM_SHORT["wind"])
            self._wind_speed(p, x - 2, top + 22, s.get("ms"), o, 28.0, icon=18.0)
            kind = W.wind_kind(s.get("rel"))
            if kind:
                p.setPen(QColor(theme.GRAY))
                p.setFont(make_font(12, True))
                p.drawText(QRectF(x, bot - 20, W.BAR_WIND_W, 18), Qt.AlignLeft | Qt.AlignVCenter, tr(kind))
            x += W.BAR_WIND_W

        def tile(width: float) -> QRectF:
            r = QRectF(x + 3, top, width - 6, bot - top)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.PANEL_ALT))
            p.drawRoundedRect(r, 6, 6)
            return r
        if sec.track:
            t = tile(W.BAR_TILE_W)
            self._label(p, QRectF(t.left(), t.top() + 6, t.width(), 16), "PISTA", Qt.AlignHCenter, 12.0)
            num, unit = W.temp_parts(wd.track_c, o.temp_unit)
            self._center_number(p, t, num, unit, 26.0)
            x += W.BAR_TILE_W
        if sec.rain:
            t = tile(W.BAR_TILE_W)
            self._label(p, QRectF(t.left(), t.top() + 6, t.width(), 16), W.ITEM_SHORT["rain"], Qt.AlignHCenter, 12.0)
            draw_sky(p, t.left() + 20, t.top() + 24 + (t.height() - 24) / 2, 11,
                     "rain" if wd.rain_pct >= W.RAIN_NOW_PCT else (wd.sky or "cloudy"))
            self._center_number(p, QRectF(t.left() + 22, t.top(), t.width() - 22, t.height()), f"{wd.rain_pct:.0f}", "%",
                                22.0)
            x += W.BAR_TILE_W
        for key in sec.rows:
            t = tile(W.BAR_TILE_W)
            row = rows[key]
            self._label(p, QRectF(t.left(), t.top() + 6, t.width(), 16), row.label.replace("TEMP DO ", ""),
                        Qt.AlignHCenter, 12.0)
            text = tr(row.value).upper() if key in ("grip", "sky") else row.value
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(15.0 if key in ("grip", "sky") else 20.0, True))
            p.drawText(QRectF(t.left() + 2, t.top() + 24, t.width() - 4, t.height() - 28), Qt.AlignCenter, text)
            x += W.BAR_TILE_W
        if sec.wet:
            t = tile(W.BAR_WET_W)
            self._label(p, QRectF(t.left(), t.top() + 6, t.width(), 16), W.ITEM_SHORT["wet"], Qt.AlignHCenter, 12.0)
            self._wet_bar(p, t.left() + 8, t.left() + t.width() - 8, t.top() + 38, s.get("wet") or 0.0, small=True)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(14, True))
            p.drawText(QRectF(t.left(), t.top() + 46, t.width(), t.height() - 50), Qt.AlignCenter,
                       tr(W.wet_text(wd.wetness_pct)))

    # ---- peças ------------------------------------------------------------ #
    @staticmethod
    def _label(p: QPainter, rect: QRectF, text: str, align=Qt.AlignLeft, px: float = LABEL_PX) -> None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(px, True))
        p.drawText(rect, align | Qt.AlignVCenter, tr(text))

    @staticmethod
    def _sep(p: QPainter, x0: float, x1: float, y: float) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
        p.drawLine(QPointF(x0, y), QPointF(x1, y))

    @staticmethod
    def _big_number(p: QPainter, x: float, y: float, px: float, num: str, unit: str, upx: float) -> float:
        """Número grande com a unidade pequena logo depois (alinhada pelo alto do número)."""
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(px, True))
        nw = float(p.fontMetrics().horizontalAdvance(num))
        p.drawText(QRectF(x, y, nw + 4, px * 1.25), Qt.AlignLeft | Qt.AlignVCenter, num)
        if unit:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(upx, True))
            p.drawText(QRectF(x + nw + 3, y + px * 0.2, upx * 4, upx * 1.3), Qt.AlignLeft | Qt.AlignVCenter, unit)
        return nw

    def _center_number(self, p: QPainter, t: QRectF, num: str, unit: str, px: float) -> None:
        p.setFont(make_font(px, True))
        nw = float(p.fontMetrics().horizontalAdvance(num))
        p.setFont(make_font(12, True))
        uw = float(p.fontMetrics().horizontalAdvance(unit))
        x = t.left() + (t.width() - nw - uw - 3) / 2
        body = t.height() - 24  # abaixo do rótulo, centralizado como os outros blocos
        self._big_number(p, x, t.top() + 24 + (body - px * 1.25) / 2, px, num, unit, 12.0)

    @staticmethod
    def _road_icon(p: QPainter, x: float, y: float, w: float, h: float) -> None:
        """Estrada em perspectiva (temperatura da pista)."""
        p.setPen(QPen(QColor(theme.GRAY), 1.6))
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(QPointF(x + w * 0.32, y))
        path.lineTo(QPointF(x, y + h))
        path.moveTo(QPointF(x + w * 0.68, y))
        path.lineTo(QPointF(x + w, y + h))
        p.drawPath(path)
        for k in range(3):
            yy = y + h * (0.12 + k * 0.32)
            p.drawLine(QPointF(x + w / 2, yy), QPointF(x + w / 2, yy + h * 0.16))

    def _wet_bar(self, p: QPainter, x0: float, x1: float, cy: float, pct: float, small: bool = False) -> None:
        """Sol (seco) à esquerda, gota (molhado) à direita e a barra entre os dois."""
        sun_r = 4.5 if small else 5.5
        p.setPen(QPen(QColor(theme.GRAY), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(x0 + sun_r + 1, cy), sun_r * 0.55, sun_r * 0.55)
        for k in range(8):
            a = math.pi / 4 * k
            p.drawLine(QPointF(x0 + sun_r + 1 + math.cos(a) * sun_r * 0.8, cy + math.sin(a) * sun_r * 0.8),
                       QPointF(x0 + sun_r + 1 + math.cos(a) * sun_r * 1.15, cy + math.sin(a) * sun_r * 1.15))
        drop = QPainterPath()  # gota
        dx, dh = x1 - 5, (11.0 if small else 13.0)
        drop.moveTo(QPointF(dx, cy - dh / 2))
        drop.cubicTo(QPointF(dx + 6, cy + 1), QPointF(dx + 5, cy + dh / 2), QPointF(dx, cy + dh / 2))
        drop.cubicTo(QPointF(dx - 5, cy + dh / 2), QPointF(dx - 6, cy + 1), QPointF(dx, cy - dh / 2))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(WATER))
        p.drawPath(drop)
        bx0, bx1 = x0 + sun_r * 2 + 8, x1 - 16
        bh = 5.0 if small else 7.0
        p.setBrush(QColor(255, 255, 255, 25))
        p.drawRoundedRect(QRectF(bx0, cy - bh / 2, bx1 - bx0, bh), bh / 2, bh / 2)
        frac = min(max(pct / 100.0, 0.0), 1.0)
        if frac > 0.005:
            p.setBrush(QColor(WATER))
            p.drawRoundedRect(QRectF(bx0, cy - bh / 2, max((bx1 - bx0) * frac, bh), bh), bh / 2, bh / 2)

    def _wind_speed(self, p: QPainter, x: float, y: float, ms, o: W.WindOpts, px: float, icon: float = 24.0) -> None:
        """Ícone de vento (traços com curvinhas) + velocidade grande + unidade."""
        cy = y + px * 0.62
        p.setPen(QPen(QColor(WATER), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for k, (ln, off) in enumerate(((0.75, -0.3), (1.0, 0.0), (0.6, 0.3))):
            yy = cy + off * icon
            path = QPainterPath()
            path.moveTo(QPointF(x, yy))
            path.lineTo(QPointF(x + icon * ln, yy))
            if k != 2:
                path.arcTo(QRectF(x + icon * ln - icon * 0.12, yy - icon * 0.24, icon * 0.24, icon * 0.24), -90, 270)
            p.drawPath(path)
        num, unit = W.wind_parts(ms, o.wind_unit)
        self._big_number(p, x + icon + 10, y, px, num, unit, px * 0.45)

    # ---- bússola ---------------------------------------------------------- #
    def _compass(self, p: QPainter, cx: float, cy: float, r: float, o: W.WindOpts, s: dict, small: bool = False) -> None:
        p.save()
        p.setPen(QPen(QColor(255, 255, 255, 38), 1.4))
        p.setBrush(QColor(0, 0, 0, 55))
        p.drawEllipse(QPointF(cx, cy), r, r)
        heading = s.get("head")
        north = None if heading is None else -heading  # onde fica o norte, em graus a partir do bico (horário)
        if o.compass == "cardinal" and north is not None:  # N/L/S/O (só o iRacing tem norte); o N em vermelho
            self._bezel(p, cx, cy, r, north, small)
        else:  # sem norte: marquinhas discretas a cada 45°
            p.setPen(QPen(QColor(255, 255, 255, 50), 1.2))
            for k in range(8):
                a = math.radians(k * 45.0)
                p.drawLine(QPointF(cx + math.sin(a) * r * 0.86, cy - math.cos(a) * r * 0.86),
                           QPointF(cx + math.sin(a) * r * 0.96, cy - math.cos(a) * r * 0.96))
        car_l = r * (0.95 if small else 0.98)
        self._car(p, cx, cy, car_l)
        if s.get("rel") is not None:
            self._arrow(p, cx, cy, r, s["rel"], small, car_l)
        p.restore()

    @staticmethod
    def _bezel(p: QPainter, cx: float, cy: float, r: float, north: float, small: bool) -> None:
        """Aro de bússola: marquinhas a cada 15° (maiores a cada 45°), as letras giradas com o aro (como numa bússola
        de verdade) e um triângulo vermelho marcando o norte."""
        letters = CARDINALS.get(get_language(), CARDINALS["pt-BR"])
        for k in range(24):
            if k % 6 == 0 or k % 6 in (1, 5):
                continue  # onde ficam as letras (e um respiro dos lados)
            a = math.radians(north + k * 15.0)
            big = k % 3 == 0
            p.setPen(QPen(QColor(255, 255, 255, 110 if big else 45), 1.6 if big else 1.0, Qt.SolidLine, Qt.RoundCap))
            r0 = r * (0.86 if big else 0.91)
            p.drawLine(QPointF(cx + math.sin(a) * r0, cy - math.cos(a) * r0),
                       QPointF(cx + math.sin(a) * r * 0.97, cy - math.cos(a) * r * 0.97))
        px = 12.0 if small else 19.0
        rl = r - px * 0.72  # as letras dentro do aro
        for k, letter in enumerate(letters):
            ang = north + k * 90.0
            a = math.radians(ang)
            p.save()
            p.translate(cx + math.sin(a) * rl, cy - math.cos(a) * rl)
            p.rotate(ang)  # o "em cima" da letra aponta para fora do aro
            p.setFont(make_font(px, True))
            p.setPen(QColor(0, 0, 0, 140))  # sombra leve: a letra não some sobre a pista clara
            p.drawText(QRectF(-px + 1, -px * 0.62 + 1, px * 2, px * 1.24), Qt.AlignCenter, letter)
            p.setPen(QColor(theme.RED if k == 0 else theme.WHITE))
            p.drawText(QRectF(-px, -px * 0.62, px * 2, px * 1.24), Qt.AlignCenter, letter)
            p.restore()
        a = math.radians(north)  # arco vermelho do norte na borda do aro
        p.setPen(QPen(QColor(theme.RED), 2.6, Qt.SolidLine, Qt.RoundCap))
        arc = QPainterPath()
        span = 14.0
        arc.moveTo(QPointF(cx + math.sin(a - math.radians(span)) * r, cy - math.cos(a - math.radians(span)) * r))
        for i in range(1, 9):
            b = a - math.radians(span) + math.radians(2 * span) * i / 8
            arc.lineTo(QPointF(cx + math.sin(b) * r, cy - math.cos(b) * r))
        p.setBrush(Qt.NoBrush)
        p.drawPath(arc)

    @staticmethod
    def _car(p: QPainter, cx: float, cy: float, length: float) -> None:
        draw_car(p, cx, cy, length)

    @staticmethod
    def _arrow(p: QPainter, cx: float, cy: float, r: float, rel_deg: float, small: bool, car_l: float = 0.0) -> None:
        """Seta do lado de onde o vento VEM, encostando no carro (para onde o ar vai), com um rastro para fora."""
        a = math.radians(rel_deg)
        ux, uy = math.sin(a), -math.cos(a)  # direção "de onde vem" na tela (bico = para cima)
        px_, py_ = -uy, ux  # perpendicular
        # a ponta para logo antes da carroceria (elipse do carro), venha o vento de onde vier
        ea, eb = car_l * 0.27, car_l * 0.5
        edge = 1.0 / math.sqrt((ux / ea) ** 2 + (uy / eb) ** 2) if ea > 0 else r * 0.3
        tip_d, head = min(edge + 3.0, r * 0.45), r * (0.3 if small else 0.27)
        tip = QPointF(cx + ux * tip_d, cy + uy * tip_d)
        base = QPointF(cx + ux * (tip_d + head), cy + uy * (tip_d + head))
        tail = QPointF(cx + ux * r * 0.78, cy + uy * r * 0.78)
        col = QColor(WATER)
        trail = QColor(WATER)
        trail.setAlpha(150)
        p.setPen(QPen(trail, 4.0 if small else 5.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(base, tail)
        path = QPainterPath()  # ponta: triângulo com o fundo recortado (chevron)
        path.moveTo(tip)
        path.lineTo(QPointF(base.x() + px_ * head * 0.62, base.y() + py_ * head * 0.62))
        path.lineTo(QPointF(cx + ux * (tip_d + head * 0.7), cy + uy * (tip_d + head * 0.7)))
        path.lineTo(QPointF(base.x() - px_ * head * 0.62, base.y() - py_ * head * 0.62))
        path.closeSubpath()
        p.setPen(QPen(QColor(10, 40, 60, 200), 1.0))
        p.setBrush(col)
        p.drawPath(path)
