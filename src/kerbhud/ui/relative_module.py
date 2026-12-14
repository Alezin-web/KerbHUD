"""Módulo RELATIVE: carros à frente e atrás na pista, no estilo dos overlays de transmissão."""
from __future__ import annotations

import math
import time
from contextlib import contextmanager

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

from ..core import alerts, badges, baritems
from ..core.i18n import tr
from ..core.animation import RowAnim, SlotAnimator, ease_out_cubic
from ..core.classes import class_style, license_color
from ..core.incidents import IncidentCounter
from ..core.irating import format_ir
from ..core.irdeltaanim import IrDeltaAnimator
from ..core.model import CarState
from ..core.relative import (RATE_FULL, RelExtra, BLOCKS, COMPACT_W, format_driver_name, DESIGN_W, FOOTER_H, HEADER_H, NAME_FONT_PX, ROW_H, STATE_ALERT, STATE_DANGER, STATE_FAVORABLE,
                             RelativeEntry, RelativeTracker, RelativeView, get_relative_options)
from ..core import numfmt, rowstyle
from ..core.weather import get_temp_unit
from ..core.relative import get_rel_extra
from . import barpaint, icons, theme
from .module_base import ModuleWindow, fit_font, make_font

BADGE_SLOT = 28.0  # sem iRating (LMU): coluna do selo de contato, no lugar onde ficaria a bandeira


class Geo:
    """Colunas do Relative (unidades de desenho). O visual compacto é mais estreito: menos largura no nome, licença numa
    pílula só e iRating sem a variação."""

    def __init__(self, compact: bool, extra: float = 0.0, order: tuple = BLOCKS) -> None:
        self.compact = compact
        self.dw = (COMPACT_W if compact else DESIGN_W) + extra  # extra = largura a mais da coluna do nome (opção)
        self.pos_x, self.pos_w = (6.0, 30.0) if compact else (8.0, 34.0)
        self.num_x, self.num_w = (38.0, 50.0) if compact else (44.0, 56.0)
        self.right = self.dw - 8.0
        self.arrow_w, self.gap_w = (14.0, 60.0) if compact else (18.0, 68.0)
        self.ir_w, self.lic_w = (62.0, 56.0) if compact else (110.0, 76.0)
        self.gap_x = self.right - self.arrow_w - self.gap_w - 2.0
        # blocos reordenáveis (número, nome, licença, iRating) ficam entre a posição e a caixa de gap
        start = 38.0 if compact else 44.0
        fixed = {"num": 46.0 if compact else 58.0, "license": self.lic_w, "irating": self.ir_w}  # largura do bloco do número
        spacing = lambda prev: 0.0 if prev == "num" else 4.0  # noqa: E731
        used, prev = 0.0, None
        for k in order:
            used += (spacing(prev) if prev else 0.0) + fixed.get(k, 0.0)
            prev = k
        free = (self.gap_x - 4.0) - start - used
        widths = dict(fixed, name=free)
        x, prev = start, None
        pos: dict = {}
        for k in order:
            if prev:
                x += spacing(prev)
            pos[k] = x
            x += widths[k]
            prev = k
        self.num_x = pos["num"]
        self.name_x, self.name_w = pos["name"], free
        self.lic_x, self.ir_x = pos["license"], pos["irating"]


_BASE_ROW_H = ROW_H


@contextmanager
def _row_height(extra: int):
    """Altura da linha escolhida pela pessoa (o texto não muda de tamanho). Vale só durante o desenho/medida."""
    global ROW_H
    old = ROW_H
    ROW_H = max(18.0, _BASE_ROW_H + extra)
    try:
        yield
    finally:
        ROW_H = old


_GEO: dict = {}


def geo_for(compact: bool, extra: float = 0.0, order: tuple = BLOCKS) -> Geo:
    key = (bool(compact), float(extra), tuple(order))
    if key not in _GEO:
        _GEO[key] = Geo(*key)
    return _GEO[key]


_ALIGN = {"left": Qt.AlignLeft, "center": Qt.AlignHCenter, "right": Qt.AlignRight}

# cor de fundo da caixa de gap por estado (texto branco; amarelo usa texto escuro)
_BOX_BG = {"lap_ahead": ("#b3262d", 0.90), "lap_behind": ("#2f6bff", 0.85), STATE_FAVORABLE: ("#14a24d", 0.80),
           STATE_DANGER: ("#e5484d", 0.85), STATE_ALERT: (theme.YELLOW, 0.95), "neutral": ("#2a2a31", 0.90)}
_TREND_COLOR = {STATE_FAVORABLE: theme.GREEN, STATE_DANGER: theme.RED, STATE_ALERT: theme.YELLOW}


class RelativeModule(ModuleWindow):
    REPAINT_HZ = 15  # muda devagar: não precisa redesenhar a cada quadro da tela
    CORNER = 8.0
    ANCHOR_TOPLEFT = True

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._tracker = RelativeTracker()
        self._view = RelativeView()
        self._view_snap = None
        self._anim = SlotAnimator()
        self._irdelta = IrDeltaAnimator()  # rolagem + pulso do ganho/perda de iRating
        self._incidents = IncidentCounter()
        self._clock = time.monotonic  # injetável nos testes
        self._alert_sig = None  # opções do aviso na última pintura (mudou: mostra um exemplo)
        self._alert_until = 0.0  # até quando o exemplo aparece
        self._split = 0.0  # parte da faixa ocupada pela classe mais rápida (0 = só a bandeira, 1 = só a classe)
        self._split_mode = "none"
        self._vis = 0.0  # 0..1: aparição/saída animada da faixa do aviso
        self._vis_t = None
        self._pf = 0.0  # presença (0..1) da bandeira na faixa: sai devagar quando a bandeira some
        self._pc = 0.0  # idem para o aviso da classe
        self._lf = None  # última bandeira / último aviso de classe (desenhados enquanto saem)
        self._lc = None

    def update_snapshot(self, snap) -> None:
        self._incidents.update(snap)  # conta a CADA snapshot (uma batida dura um instante)
        super().update_snapshot(snap)

    # ---- dados ---------------------------------------------------------- #
    def _current_view(self) -> RelativeView:
        snap = self.snapshot
        if snap is None or not snap.connected:
            self._tracker.reset()
            self._anim.reset()
            self._irdelta.reset()
            self._view, self._view_snap = RelativeView(message="Aguardando dados"), snap
        elif snap is not self._view_snap:  # só recalcula quando chega snapshot novo
            self._view = self._tracker.update(snap, get_relative_options(self.options))
            self._view_snap = snap
            if get_relative_options(self.options).ir_anim:
                self._irdelta.update(self._view.ir_deltas, time.monotonic())
            else:
                self._irdelta.reset()
        return self._view

    @staticmethod
    def _row_count(view: RelativeView) -> int:
        """Linhas realmente mostradas: carros à frente + eu + carros atrás (no mínimo 3, para caber a mensagem)."""
        if view.me is None:
            return 3
        return max(len(view.ahead) + 1 + len(view.behind), 3 if view.message else 1)

    @property
    def _geo(self) -> Geo:
        o = get_relative_options(self.options)
        return geo_for(o.compact, o.text.name_extra, o.extra.block_order)

    @property
    def _tf(self) -> numfmt.TextFormat:
        return get_relative_options(self.options).text

    def layout_size(self, avail_w: float, avail_h: float) -> tuple[float, float]:
        """O painel se ajusta ao número de linhas (poucos carros = painel baixo); o texto não muda de tamanho."""
        o = get_relative_options(self.options)
        view = self._current_view()
        _l, top, _r, bottom = alerts.alert_reserve(o.extra.alert)
        with _row_height(o.extra.row_extra):
            used = self._content_h(view, o)
        return avail_w, min(used + top + bottom, avail_h)

    def _content_h(self, view, o) -> float:
        """Altura do módulo sem as faixas do aviso (cabeçalho + linhas + rodapé). Vale dentro de `_row_height`."""
        rows = self._row_count(view) if o.adapt or view.me is None else o.ahead + 1 + o.behind
        return HEADER_H + rows * ROW_H + (FOOTER_H if o.show_footer else 0.0)

    # ---- desenho -------------------------------------------------------- #
    _rs = rowstyle.RowStyle()
    _cmap: dict = {}
    _rivals: set = set()
    _ex = RelExtra()

    def _ccolor(self, color: str) -> str:
        return self._cmap.get(color, color)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        self._rs = rowstyle.get_row_style(self.options, "relative")
        self._ex = get_relative_options(self.options).extra
        with rowstyle.themed(self._rs, theme), _row_height(self._ex.row_extra):  # tema + altura da linha
            left, top, right, bottom = alerts.alert_reserve(self._ex.alert)
            if left or top or right or bottom:  # aviso na borda ligado: o módulo fica dentro da moldura e as faixas fora dele
                view = self._current_view()
                inner_h = min(self._content_h(view, get_relative_options(self.options)), h - top - bottom)
                p.save()
                clip = QPainterPath()  # o conteúdo não passa do arredondado do painel (cantos iguais ao fundo e à borda)
                clip.addRoundedRect(QRectF(left, top, w - left - right, inner_h), self.CORNER, self.CORNER)
                p.setClipPath(clip, Qt.IntersectClip)
                p.translate(left, top)
                self._paint(p, w - left - right, h - top - bottom)
                p.restore()
            else:
                self._paint(p, w, h)
            self._alert_overlay(p, w, h)

    def _paint(self, p: QPainter, w: float, h: float) -> None:
        opts = get_relative_options(self.options)
        view = self._current_view()
        cars = [e.car for e in list(view.ahead) + list(view.behind)] + ([view.me] if view.me is not None else [])
        self._cmap = rowstyle.class_color_map(
            ((class_style(c.class_name, c.class_color, self.snapshot.sim if self.snapshot else None).color, c.position)
             for c in cars), self._rs)
        self._top_bar(p, w, view, opts)
        # sem linhas em branco: só os carros que existem (a altura do painel acompanha, ver `layout_size`)
        slots: list = list(view.ahead) + ["me"] + list(view.behind)
        # tamanho fixo (adaptar desligado): o "eu" fica sempre na mesma linha; os lugares sem carro ficam em branco
        pad_top = pad_bot = 0
        if not opts.adapt and view.me is not None:
            pad_top, pad_bot = max(opts.ahead - len(view.ahead), 0), max(opts.behind - len(view.behind), 0)
        n_rows = self._row_count(view) + pad_top + pad_bot
        me_k = len(view.ahead) + pad_top  # linha do carro logo à frente = me_k - 1, o de trás = me_k + 1
        self._rivals = {me_k - 1, me_k + 1} if (self._rs.rivals and view.me is not None) else set()

        # animação de ultrapassagem: rank 1 = ainda à frente, 0 = já passei -> passar um carro (rank cai)
        # destaca em verde; ser ultrapassado (rank sobe) destaca em vermelho
        now = self._clock()
        self._anim.enabled = opts.animations
        items = []
        for slot in slots:
            if slot == "me":
                items.append(("me", 0))
            else:
                items.append((slot.car.idx, 1 if slot.side == "ahead" else 0))
        self._anim.set_targets(items, now)

        pulse = 0.5 + 0.5 * (1 if int(time.monotonic() * 3) % 2 == 0 else 0)  # pisca ~1.5 Hz
        order = []
        for k, slot in enumerate(slots):
            if slot == "me" and view.me is None:
                continue
            key = "me" if slot == "me" else slot.car.idx
            an = self._anim.sample(key, now)
            order.append((an.moving, k, slot, an))
        order.sort(key=lambda t: t[0])  # quem se move é desenhado por último (fica por cima)
        for _moving, k, slot, an in order:
            y = HEADER_H + (k + pad_top + an.dy_rows) * ROW_H
            if slot == "me":
                self._me_row(p, w, y, view)
            else:
                self._entry_row(p, w, y, slot, view, k + pad_top, pulse, an)
        self.is_animating = self._anim.active(now)
        if view.message and not view.ahead and not view.behind:
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(13))
            p.drawText(QRectF(0, HEADER_H, w, ROW_H * 3), Qt.AlignCenter, view.message)
        if opts.show_footer:
            self._footer(p, w, HEADER_H + n_rows * ROW_H, view, opts)

    # ---- aviso na borda: bandeira e classe mais rápida --------------------------- #
    def _alert_state(self, view, opts, now: float):
        """(opções do aviso, faixa da classe ou None, faixa da bandeira ou None) deste instante; no exemplo, as duas."""
        ao = opts.extra.alert
        if not ao.show:
            self._alert_sig = None
            return ao, None, None
        if self._alert_sig is not None and ao != self._alert_sig:
            self._alert_until = now + alerts.PREVIEW_S  # mudou uma opção: mostra um exemplo
        self._alert_sig = ao
        snap = self.snapshot
        cls = alerts.class_banner(view.behind, ao, snap.sim if snap else None)
        flag = alerts.flag_banner(snap.session.flags if snap else [], ao, snap.sim if snap else None)
        if cls is None and flag is None and now < self._alert_until:
            sample = {b.kind: b for b in alerts.sample_banners(ao)}
            cls, flag = sample.get("class"), sample.get("flag")
        return ao, cls, flag

    @staticmethod
    def _strip_side(ao, cls, flag):
        """Lado da faixa colada no painel (None = nenhuma): a da classe só vale fora do centro."""
        if flag is not None or (cls is not None and ao.side != "center"):
            return alerts.flag_side(ao) if flag is not None else ao.side
        return None

    def panel_rect(self, aw: float, ah: float):
        """O painel cobre só o módulo; a faixa do aviso fica na margem transparente ao redor dele (e entra alguns pontos no
        painel, para esconder o canto arredondado e emendar com a borda)."""
        o = get_relative_options(self.options)
        left, top, right, bottom = alerts.alert_reserve(o.extra.alert)
        if not (left or top or right or bottom):
            return None
        view = self._current_view()
        with _row_height(o.extra.row_extra):
            content = self._content_h(view, o)
        x, y, wd, ht = left, top, aw - left - right, min(content, ah - top - bottom)
        ao, cls, flag = self._alert_state(view, o, self._clock())
        side, e = self._strip_side(ao, cls, flag), alerts.STRIP_EXT
        if side == "top":
            y, ht = y - e, ht + e
        elif side == "bottom":
            ht += e
        elif side == "left":
            x, wd = x - e, wd + e
        elif side == "right":
            wd += e
        return x, y, wd, ht

    def _alert_overlay(self, p: QPainter, w: float, h: float) -> None:
        opts = get_relative_options(self.options)
        now = self._clock()
        view = self._current_view()
        ao, cls, flag = self._alert_state(view, opts, now)
        self.fast_anim = False
        if not ao.show:
            self._vis, self._vis_t, self._split_mode = 0.0, None, "none"
            self._pf = self._pc = 0.0
            self._lf = self._lc = None
            return
        strip_cls = cls if ao.side != "center" else None
        active = cls is not None or flag is not None
        dt = 0.0 if self._vis_t is None else min(max(now - self._vis_t, 0.0), 0.04)  # engasgo não pula a animação
        self._vis_t = now
        k = 1.0 - math.exp(-dt * 9.0)
        # entrada em tempo fixo (com um leve "pulinho" no fim) e saída mais rápida e suave
        self._vis = min(1.0, self._vis + dt / alerts.ENTER_S) if active else max(0.0, self._vis - dt / alerts.EXIT_S)
        if active:  # troca entre avisos suave; na saída total os avisos ficam congelados até a faixa terminar de sair
            self._pf += ((1.0 if flag is not None else 0.0) - self._pf) * k
            self._pc += ((1.0 if strip_cls is not None else 0.0) - self._pc) * k
        if flag is not None:
            self._lf = flag
        if strip_cls is not None:
            self._lc = strip_cls
        if not active and self._vis < 0.02:
            self._vis, self._split_mode, self._pf, self._pc, self._lf, self._lc = 0.0, "none", 0.0, 0.0, None, None
            return
        flag_d = flag or (self._lf if self._pf > 0.03 else None)  # (quem está saindo continua sendo desenhado)
        cls_d = strip_cls or (self._lc if self._pc > 0.03 else None)
        if flag_d is None and cls_d is None and cls is None:
            self._vis, self._split_mode = 0.0, "none"  # nada para desenhar: a próxima entrada recomeça do zero
            return
        settling = (abs(self._vis - (1.0 if active else 0.0)) > 0.003 or abs(self._pf - (1.0 if flag else 0.0)) > 0.003
                    or abs(self._pc - (1.0 if strip_cls else 0.0)) > 0.003)
        if settling or (cls and cls.blink) or (flag and (flag.stripes or flag.checker)) or now < self._alert_until \
                or cls is not None:
            self.is_animating = True
        self.fast_anim = settling  # entrada/saída pedem repintura a ~60 Hz
        v = min(max(self._vis, 0.0), 1.0)
        b = min(1.0, v / alerts.BORDER_PART)  # 1ª etapa: a borda sobe pelas laterais
        s = min(1.0, max(0.0, (v - alerts.BORDER_PART) / (1.0 - alerts.BORDER_PART)))  # 2ª: a faixa chega
        e = alerts.ease_out_back(s) if active else ease_out_cubic(s)
        ec = alerts.ease_out_back(v) if active else ease_out_cubic(v)  # (pílula do centro: sem etapas)
        left, top, right, bottom = alerts.alert_reserve(ao)
        iw, ih = w - left - right, min(self._content_h(view, opts), h - top - bottom)
        side = self._strip_side(ao, cls_d, flag_d)
        base = self.effective_opacity
        p.setOpacity(base * min(1.0, v * 8.0))
        thick = 4.0 if ao.size == "large" else 3.0
        px = 18 if ao.size == "large" else 14
        p.setFont(make_font(px, True))
        ftxt = tr(flag_d.text) if flag_d is not None else ""
        ctxt = cls_d.text if cls_d is not None else ""
        fw = float(p.fontMetrics().horizontalAdvance(ftxt)) + 30.0 if flag_d else 0.0
        cw = float(p.fontMetrics().horizontalAdvance(ctxt)) + 30.0 if cls_d else 0.0
        sp = self._split_step(strip_cls is not None, flag is not None, cw, fw, dt)
        alpha = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(now * 2 * math.pi * 1.8)) if (cls and cls.blink) else 1.0
        length = iw if side in ("top", "bottom") else ih
        brush = self._edge_brush(side, cls_d, flag_d, cls_d or cls, (left, top, iw, ih), length, sp, alpha)
        p.save()
        if b < 1.0:  # a borda "cresce" a partir do lado oposto à faixa, subindo pelas duas laterais
            ext, bb = 8.0, b * b * (3.0 - 2.0 * b)  # suave nas duas pontas: dá para ver a borda começando
            if side in (None, "top"):
                hh = bb * (ih + 2 * ext)
                p.setClipRect(QRectF(left - ext, top + ih + ext - hh, iw + 2 * ext, hh), Qt.IntersectClip)
            elif side == "bottom":
                p.setClipRect(QRectF(left - ext, top - ext, iw + 2 * ext, bb * (ih + 2 * ext)), Qt.IntersectClip)
            elif side == "left":
                ww = bb * (iw + 2 * ext)
                p.setClipRect(QRectF(left + iw + ext - ww, top - ext, ww, ih + 2 * ext), Qt.IntersectClip)
            else:
                p.setClipRect(QRectF(left - ext, top - ext, bb * (iw + 2 * ext), ih + 2 * ext), Qt.IntersectClip)
        self._frame(p, left, top, iw, ih, thick, brush, side, self.CORNER)
        p.restore()
        if side is not None:
            self._strip(p, w, (left, top, right, bottom), iw, ih, side, cls_d, flag_d, ao, sp, e, base,
                        (self._pf, self._pc), ftxt, ctxt, px)
        if cls is not None and ao.side == "center":
            p.setOpacity(base * min(1.0, ec))
            self._center_pill(p, w, top, ih, cls, flag, ao)
        p.setOpacity(base)

    @staticmethod
    def _edge_brush(side, strip_cls, flag, cls, rect: tuple, length: float, sp: float, alpha: float):
        """Pincel da borda: com a faixa dividida, metade na cor da bandeira e metade na da classe (o mesmo degradê da faixa)."""
        left, top, iw, ih = rect

        def col(hex_color: str) -> QColor:
            c = QColor(hex_color)
            c.setAlphaF(alpha if (cls is not None and hex_color == cls.color) else 1.0)
            return c
        if strip_cls is not None and flag is not None:
            xb = length * (1.0 - sp)
            bz = min(30.0, length * 0.12)
            if side in ("top", "bottom"):
                grad = QLinearGradient(QPointF(left, top), QPointF(left + iw, top))
            elif side == "left":
                grad = QLinearGradient(QPointF(left, top + ih), QPointF(left, top))  # u cresce de baixo para cima
            else:
                grad = QLinearGradient(QPointF(left, top), QPointF(left, top + ih))
            grad.setColorAt(0.0, col(flag.color))
            grad.setColorAt(max(0.0, min(1.0, (xb - bz) / length)), col(flag.color))
            grad.setColorAt(max(0.0, min(1.0, (xb + bz) / length)), col(strip_cls.color))
            grad.setColorAt(1.0, col(strip_cls.color))
            return QBrush(grad)
        one = flag if (flag is not None and strip_cls is None and side is not None) else (cls if cls is not None else flag)
        if flag is not None and cls is None:
            one = flag
        return QBrush(col(one.color))

    @staticmethod
    def _frame(p: QPainter, x: float, y: float, w: float, h: float, thick: float, brush, side, corner: float) -> None:
        """Borda do painel: um anel entre dois retângulos arredondados (o de fora tem o raio do painel, então os cantos
        acompanham o fundo). No lado da faixa os cantos são retos: a borda sobe reta até encostar nela."""
        rr = corner + thick + 1.0
        outer, inner = QPainterPath(), QPainterPath()
        outer.addRoundedRect(QRectF(x, y, w, h), corner, corner)
        inner.addRoundedRect(QRectF(x + thick, y + thick, w - 2 * thick, h - 2 * thick), max(corner - thick, 0.0), max(corner - thick, 0.0))
        ring = outer.subtracted(inner)
        p.save()
        if side == "top":
            p.setClipRect(QRectF(x, y + rr, w, h - rr), Qt.IntersectClip)
        elif side == "bottom":
            p.setClipRect(QRectF(x, y, w, h - rr), Qt.IntersectClip)
        elif side == "left":
            p.setClipRect(QRectF(x + rr, y, w - rr, h), Qt.IntersectClip)
        elif side == "right":
            p.setClipRect(QRectF(x, y, w - rr, h), Qt.IntersectClip)
        p.setPen(Qt.NoPen)
        p.setBrush(brush)
        p.drawPath(ring)
        p.restore()
        if side is None:
            return
        p.setPen(Qt.NoPen)
        p.setBrush(brush)
        if side in ("top", "bottom"):
            yy = y if side == "top" else y + h - rr
            p.drawRect(QRectF(x, yy, thick, rr))
            p.drawRect(QRectF(x + w - thick, yy, thick, rr))
        else:
            xx = x if side == "left" else x + w - rr
            p.drawRect(QRectF(xx, y, rr, thick))
            p.drawRect(QRectF(xx, y + h - thick, rr, thick))

    def _split_step(self, class_on: bool, flag_on: bool, cw: float, fw: float, dt: float) -> float:
        """Divisão da faixa (fração ocupada pela classe, do lado direito), sempre suavizada: a classe entra empurrando a
        bandeira e, quando um dos avisos sai, o outro ocupa o lugar aos poucos."""
        if class_on and flag_on:
            goal = min(max(cw / max(cw + fw, 1.0), 0.3), 0.62)
        elif class_on:
            goal = 1.0
        elif flag_on:
            goal = 0.0
        else:
            goal = self._split  # nada ativo (só saindo): mantém
        if self._split_mode == "none":  # a faixa acabou de aparecer: já nasce na divisão certa
            self._split, self._split_mode = goal, "on"
        self._split += (goal - self._split) * (1.0 - math.exp(-dt * 7.0))
        return self._split

    def _strip(self, p: QPainter, w: float, res: tuple, iw: float, ih: float, side: str, cls, flag, ao, sp: float, e_vis: float,
               op: float, pres: tuple, ftxt: str, ctxt: str, px: int) -> None:
        """Faixa colada na borda do painel, no lado escolhido. Bandeira e classe dividem a faixa (bandeira de um lado, classe
        do outro) com um degradê entre elas. Desenhada num sistema de coordenadas local girado conforme o lado."""
        left, top, right, bottom = res
        t = alerts.STRIP_T.get(ao.size, alerts.STRIP_T["normal"])
        tn = t - 1.0
        e = 4.0 if ao.size == "large" else 3.0  # quanto a faixa cobre da borda do painel (a emenda)
        length = iw if side in ("top", "bottom") else ih
        p.save()
        if side == "top":
            p.translate(left, 1.0)
            body_off = 0.0
        elif side == "bottom":
            p.translate(left, top + ih - e)
            body_off = e
        elif side == "left":
            p.translate(1.0, top + ih)
            p.rotate(-90.0)
            body_off = 0.0
        else:
            p.translate(w - 1.0, top)
            p.rotate(90.0)
            body_off = 0.0
        p.setFont(make_font(px, True))
        # aparição: a faixa "desdobra" a partir da borda do painel (a espessura cresce de 0 a 1) junto com o fade
        # as pontas da borda chegam dos dois cantos, se encontram no meio e a faixa engrossa
        sv = min(1.0, max(0.0, (self._vis - alerts.BORDER_PART) / (1.0 - alerts.BORDER_PART)))
        join = ease_out_cubic(min(1.0, sv / 0.6))
        grow = 0.3 + 0.7 * alerts.ease_out_back(max(0.0, (sv - 0.35) / 0.65))
        pivot = tn if body_off == 0.0 else body_off
        p.translate(0.0, pivot)
        p.scale(1.0, max(grow, 0.05))
        p.translate(0.0, -pivot)
        if join < 1.0:
            arms = QPainterPath()
            half = length * join / 2.0
            arms.addRect(QRectF(0.0, -40.0, half, 2 * (tn + e) + 80.0))
            arms.addRect(QRectF(length - half, -40.0, half, 2 * (tn + e) + 80.0))
            p.setClipPath(arms, Qt.IntersectClip)
        full = QRectF(0, 0, length, tn + e)
        body = QRectF(0, body_off, length, tn)
        if cls and flag:
            xb = length * (1.0 - sp)
            bz = min(30.0, length * 0.12)  # meia largura do degradê
            grad = QLinearGradient(QPointF(0, 0), QPointF(length, 0))
            grad.setColorAt(0.0, QColor(flag.color))
            grad.setColorAt(max(0.0, min(1.0, (xb - bz) / length)), QColor(flag.color))
            grad.setColorAt(max(0.0, min(1.0, (xb + bz) / length)), QColor(cls.color))
            grad.setColorAt(1.0, QColor(cls.color))
            brush = QBrush(grad)
            f_rect = QRectF(0, body_off, max(xb - bz / 2, 1.0), tn)
            c_rect = QRectF(xb + bz / 2, body_off, max(length - xb - bz / 2, 1.0), tn)
        else:
            one = flag if flag else cls
            brush = QBrush(QColor(one.color))
            f_rect = c_rect = body
        p.setPen(Qt.NoPen)
        p.setBrush(brush)
        p.drawRoundedRect(full, 8, 8)
        inner = QRectF(0, tn / 2, length, tn / 2 + e) if body_off == 0.0 else QRectF(0, 0, length, e + tn / 2)
        p.drawRect(inner)  # o lado que entra no painel é reto
        v = min(1.0, max(0.0, (self._vis - alerts.BORDER_PART) / (1.0 - alerts.BORDER_PART)))
        if 0.0 < v < 1.0 and (cls or flag) and join >= 1.0:  # brilho que varre a faixa uma vez ao aparecer
            sx = length * (1.45 * v - 0.3)
            shine = QLinearGradient(QPointF(sx - 40.0, 0), QPointF(sx + 40.0, 0))
            shine.setColorAt(0.0, QColor(255, 255, 255, 0))
            shine.setColorAt(0.5, QColor(255, 255, 255, 120))
            shine.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.save()
            p.setClipRect(full)
            p.setBrush(QBrush(shine))
            p.drawRect(QRectF(sx - 40.0, body_off, 80.0, tn))
            p.restore()
            p.setBrush(brush)
        if flag is not None and (flag.stripes or flag.checker):  # listras de advertência / xadrez nas pontas
            n, sw = 6, tn
            ends = (f_rect.left() + 8.0,) if (cls and flag) else (8.0, length - 8.0 - n * sw / 2)
            for end in ends:
                for i in range(n):
                    if flag.checker:
                        for r in range(2):
                            p.setBrush(QColor("#111111" if (i + r) % 2 == 0 else "#f2f2f2"))
                            p.drawRect(QRectF(end + i * sw / 2, body_off + r * sw / 2, sw / 2, sw / 2))
                    elif i % 2 == 0:
                        p.setBrush(QColor(alerts.DEBRIS_STRIPE) if flag.flag_key == "debris" else QColor(0, 0, 0, 150))
                        p.drawRect(QRectF(end + i * sw / 2, body_off + 1.0, sw / 2, sw - 2.0))
        for banner, text, rect, pr in ((flag, ftxt, f_rect, pres[0]), (cls, ctxt, c_rect, pres[1])):
            if banner is None:
                continue
            txt_in = min(1.0, max(0.0, (v - 0.6) / 0.3))  # o texto aparece depois que a faixa abriu
            p.setOpacity(op * (pr if (cls and flag) else 1.0) * txt_in)  # o aviso que entra/sai some e aparece no texto
            tr_rect = QRectF(rect.left() + 6.0, rect.top(), max(rect.width() - 12.0, 1.0), rect.height())
            if banner.stripes or banner.checker:  # o texto fica entre as listras
                span = max(tr_rect.width() - 2 * (6 * tn / 2 + 12.0), 20.0) if not (cls and flag) else tr_rect.width()
                off = (tr_rect.width() - span) / 2 if not (cls and flag) else 0.0
                tr_rect = QRectF(tr_rect.left() + off + (6 * tn / 2 + 4.0 if (cls and flag) else 0.0), tr_rect.top(),
                                 span - (6 * tn / 2 + 4.0 if (cls and flag) else 0.0), tr_rect.height())
            p.setPen(QColor(banner.fg))
            p.setFont(fit_font(p, text, px, tr_rect.width(), True))
            p.drawText(tr_rect, Qt.AlignCenter, text)
        p.restore()

    @staticmethod
    def _center_pill(p: QPainter, w: float, top: float, ih: float, cls, flag, ao) -> None:
        """Aviso da classe no centro: pílula flutuando sobre as linhas (a bandeira, se houver, fica em cima)."""
        t = alerts.STRIP_T.get(ao.size, alerts.STRIP_T["normal"])
        p.setFont(make_font(18 if ao.size == "large" else 14, True))
        bw = float(p.fontMetrics().horizontalAdvance(cls.text)) + 44.0
        rect = QRectF((w - bw) / 2, top + ih / 2 - (t - 8.0) / 2, bw, t - 8.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(cls.color))
        p.drawRoundedRect(rect, 5, 5)
        p.setPen(QColor(cls.fg))
        p.drawText(rect, Qt.AlignCenter, cls.text)

    # ---- barras ---------------------------------------------------------- #
    def _events_bar(self, p: QPainter, w: float) -> float:
        """LMU não publica incidentes: mostra as batidas e saídas de pista contadas pela telemetria (derivadas).
        Devolve onde o desenho começa (à esquerda), para os outros itens não encostarem."""
        inc = self._incidents
        x = w - 10
        for label, n in (("FORA", inc.offs), ("BAT", inc.hits)):
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(20, True))
            txt = str(n)
            tw = p.fontMetrics().horizontalAdvance(txt)
            p.drawText(QRectF(x - tw - 2, 2, tw + 4, 32), Qt.AlignRight | Qt.AlignVCenter, txt)
            x -= tw + 8
            pw = 14 + 9 * len(label)
            icons.pill(p, QRectF(x - pw, 7, pw, 22), "#2a2a31", label, fg=theme.GRAY, px=13, radius=3)
            x -= pw + 16
        return x

    HEADER_STYLE = barpaint.BarStyle(value_px=20.0, label_px=13.0, label_pill=True, gap=22.0)
    FOOTER_STYLE = barpaint.BarStyle(value_px=18.0, label_px=16.0, label_pill=False, gap=16.0)

    def _items(self, keys) -> list:
        unit = get_temp_unit(self.options)
        return baritems.bar_items(keys, self.snapshot, self._current_view().bar, unit)

    def _top_bar(self, p: QPainter, w: float, view: RelativeView, opts) -> None:
        """Cabeçalho: itens escolhidos na ordem (o último encosta na direita). No LMU, "Incidentes" mostra as batidas e
        saídas de pista contadas pela telemetria (o jogo não publica incidentes)."""
        keys = list(opts.extra.header_items)
        x1 = w - 10
        if "incidents" in keys and not view.bar.incidents_text and self._incidents.available:
            x1 = self._events_bar(p, w) - 8
            keys.remove("incidents")
        barpaint.draw_bar(p, self._items(keys), 10.0, x1, 2.0, 32.0, self.HEADER_STYLE)

    def _footer(self, p: QPainter, w: float, y: float, view: RelativeView, opts) -> None:
        bg = QColor(theme.PANEL_ALT)
        bg.setAlphaF(0.9)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.save()  # os cantos de baixo do rodapé seguem o arredondado do painel (e da borda)
        p.setClipRect(QRectF(0, y + 2, w, FOOTER_H), Qt.IntersectClip)
        r = RelativeModule.CORNER
        p.drawRoundedRect(QRectF(0, y + 2 - r, w, FOOTER_H - 2 + r), r, r)
        p.restore()
        barpaint.draw_bar(p, self._items(opts.extra.footer_items), 10.0, w - 8, y + 2, FOOTER_H - 2, self.FOOTER_STYLE)

    # ---- linhas ---------------------------------------------------------- #
    def _common_cells(self, p: QPainter, y: float, car: CarState, view: RelativeView, bold: bool,
                      reserve: float = 0.0) -> None:
        g = self._geo
        st = class_style(car.class_name, car.class_color, self.snapshot.sim if self.snapshot else None)
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(20, True))
        p.drawText(QRectF(g.pos_x, y, g.pos_w, ROW_H), Qt.AlignCenter, str(car.class_position or car.position or "-"))
        icons.slash(p, g.num_x, y + 6, 6, ROW_H - 12, self._ccolor(st.color))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(19, True))
        p.drawText(QRectF(g.num_x + 14, y, g.num_w - 14, ROW_H), Qt.AlignLeft | Qt.AlignVCenter, car.car_number or "?")
        slot = self._badge_slot()
        if slot and car.is_player and self.snapshot.profile.contact_badge:
            icons.contact_badge(p, g.name_x + slot / 2 - 2, y + ROW_H / 2, badges.slug(self.snapshot.profile.contact_badge),
                                self.ctx.badges, ROW_H - 8)
        avail = g.name_w - reserve - slot
        p.save()
        p.setClipRect(QRectF(g.name_x + slot, y, avail, ROW_H))
        tc = self._rs.text_color("name")
        p.setPen(QColor(tc or theme.WHITE))
        # nome COMPLETO: sem abreviar nem cortar; se for muito longo, a fonte encolhe até caber
        shown = numfmt.name_case(format_driver_name(car.driver_name, get_relative_options(self.options).name_format),
                                 self._tf.name_case)
        if g.compact:  # compacto: fonte fixa e o nome é cortado com "…" (como no print de referência)
            p.setFont(make_font(NAME_FONT_PX - 1, True))
            name = p.fontMetrics().elidedText(shown, Qt.ElideRight, int(avail))
        else:
            p.setFont(fit_font(p, shown, NAME_FONT_PX, avail, True))
            name = shown
        p.drawText(QRectF(g.name_x + slot, y, avail, ROW_H), _ALIGN.get(self._tf.name_align, Qt.AlignLeft) | Qt.AlignVCenter, name)
        p.restore()
        self._license_and_rating(p, y, car, view, get_relative_options(self.options).show_sr,
                                 get_relative_options(self.options).show_irating)

    def _license_and_rating(self, p: QPainter, y: float, car: CarState, view: RelativeView, show_sr: bool = True,
                            show_irating: bool = True) -> None:
        g = self._geo
        if car.license_class and show_sr:  # [SR][letra] na cor da licença
            color = license_color(car.license_class)
            sr = f"{car.license_sr:.1f}" if car.license_sr is not None else ""
            if g.compact:  # uma pílula só: "A 2.2"
                icons.pill(p, QRectF(g.lic_x, y + 4, g.lic_w, ROW_H - 8), color, f"{car.license_class} {sr}".strip(), px=15, radius=3)
            else:
                icons.pill(p, QRectF(g.lic_x, y + 4, 46, ROW_H - 8), icons.shade(color, 0.55), sr,
                           fg=theme.WHITE, px=15, radius=3)
                icons.pill(p, QRectF(g.lic_x + 48, y + 4, 28, ROW_H - 8), color, car.license_class, px=17, radius=3)
        if car.irating is not None and show_irating:  # pílula branca com iRating e variação projetada
            rect = QRectF(g.ir_x, y + 4, g.ir_w, ROW_H - 8)
            real_delta = self._irdelta.value(car.idx, view.ir_deltas.get(car.idx))  # em rolagem (animação ligada)
            pulse = self._irdelta.pulse(car.idx, time.monotonic())
            if get_relative_options(self.options).ir_style == "tinted":  # pílula verde/vermelha com +36 / -50
                icons.ir_tinted(p, rect, format_ir(car.irating), real_delta, px=17, show_value=not g.compact)
                icons.ir_pulse(p, rect, *pulse)
                return
            icons.pill(p, rect, "#f4f4f5", "", radius=3)
            p.setPen(QColor("#111111"))
            p.setFont(make_font(17, True))
            p.drawText(QRectF(g.ir_x + 7, y + 4, 56, ROW_H - 8), Qt.AlignLeft | Qt.AlignVCenter,
                       format_ir(car.irating))
            delta = None if g.compact else real_delta
            if delta is not None:
                good = delta >= 0
                color = "#14a24d" if good else "#d63a3f"
                icons.triangle(p, g.ir_x + 70, y + ROW_H / 2, good, color, 5.5)
                p.setPen(QColor(color))
                p.setFont(make_font(15, True))
                p.drawText(QRectF(g.ir_x + 78, y + 4, g.ir_w - 80, ROW_H - 8), Qt.AlignLeft | Qt.AlignVCenter,
                           str(abs(delta)))
            icons.ir_pulse(p, rect, *pulse)

    def _me_row(self, p: QPainter, w: float, y: float, view: RelativeView) -> None:
        me = view.me
        bg = QColor(self._rs.me_hex())
        bg.setAlphaF(self._rs.me_alpha())
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
        self._column_bgs(p, y)
        self._common_cells(p, y, me, view, True)
        if not me.license_class:  # LMU: Driver Rank / Safety Rank informados (sem iRating)
            x = self._geo.lic_x
            o = get_relative_options(self.options)
            for label, value in self._ranks_parts():
                if (label == "SR" and not o.show_sr) or (label == "DR" and not o.show_dr):
                    continue
                x += icons.rank_chip(p, x, y + ROW_H / 2, label, str(value), badges.tier_color(value), h=ROW_H - 8,
                                     px=14) + 6
        icons.pill(p, QRectF(self._geo.gap_x, y + 4, self._geo.gap_w, ROW_H - 8), "#2a2a31", "0.0", fg=theme.WHITE, px=17, radius=3,
                   alpha=0.9)

    def _badge_slot(self) -> float:
        """Reserva a coluna do selo quando há selo de contato para mostrar (LMU, sem iRating): todas as linhas deslocam igual."""
        snap = self.snapshot
        if snap is None or not snap.profile.contact_badge or any(c.irating is not None for c in snap.cars):
            return 0.0
        return BADGE_SLOT

    def _ranks_parts(self) -> list[tuple[str, str]]:
        prof = self.snapshot.profile if self.snapshot else None
        if prof is None:
            return []
        parts = []
        if prof.driver_rank:
            parts.append(("DR", str(prof.driver_rank)))
        if prof.safety_rank:
            parts.append(("SR", str(prof.safety_rank)))
        return parts

    def _entry_row(self, p: QPainter, w: float, y: float, e: RelativeEntry, view: RelativeView, k: int,
                   pulse: float, an: RowAnim) -> None:
        base = self.opacity
        dim = (0.6 if e.finished_left else 0.4) if not e.present else (0.6 if e.in_pit else (1.0 if e.same_class else 0.85))  # ausente: bem apagado
        p.setOpacity(base * dim * an.alpha * an.content_alpha)
        bg = QColor(theme.PANEL_ALT)
        bg.setAlphaF(self._rs.row_alpha(k))
        if e.fight:  # destaque especial: disputa direta por posição
            bg = QColor(theme.RED)
            bg.setAlphaF(0.18 + 0.20 * pulse)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
        if k in self._rivals:  # rival direto: véu e faixa na lateral
            rv = QColor(self._rs.rival_hex())
            rv.setAlphaF(0.22)
            p.setBrush(rv)
            p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
            rv.setAlphaF(0.9)
            p.setBrush(rv)
            p.drawRect(QRectF(w - 4, y + 1, 4, ROW_H - 2))
        self._proximity_veils(p, w, y, e)
        self._column_bgs(p, y)
        if an.flash:  # ultrapassagem: verde = eu passei o carro, vermelho = ele passou por mim
            flash = QColor(theme.GREEN if an.flash > 0 else theme.RED)
            flash.setAlphaF(0.42 * abs(an.flash))
            p.setBrush(flash)
            p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
            edge = QColor(theme.GREEN if an.flash > 0 else theme.RED)
            edge.setAlphaF(min(1.0, abs(an.flash) * 1.4))
            p.setBrush(edge)
            p.drawRect(QRectF(0, y + 1, 4, ROW_H - 2))
        if e.fight:
            p.setPen(QColor(theme.WHITE))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(1, y + 1.5, w - 2, ROW_H - 3))
        warn = self._class_warning(e)
        reserve = 38.0 if (not e.present or e.in_pit or e.lap_diff != 0) else 0.0
        self._common_cells(p, y, e.car, view, e.fight, reserve + (62.0 if warn else 0.0))
        # marcas: PIT e voltas de diferença, no fim do nome
        g = self._geo
        tag_x = g.name_x + g.name_w - 34
        if warn:  # classe mais rápida chegando por trás: seta e distância
            dist = f"{abs(e.distance_m):.0f} m" if e.distance_m is not None else e.gap_text_fmt(self._tf)
            icons.pill(p, QRectF((tag_x - 64.0) if reserve else (tag_x - 26.0), y + 5, 60, ROW_H - 10), theme.YELLOW,
                       f"▲ {dist}", fg="#111111", px=13, radius=3)
        if not e.present:
            icons.pill(p, QRectF(tag_x, y + 6, 34, ROW_H - 12), "#5a5a63", "OUT", px=12, radius=3)
        elif e.in_pit:
            icons.pill(p, QRectF(tag_x, y + 6, 34, ROW_H - 12), theme.YELLOW, "PIT", px=12, radius=3)
        elif e.lap_diff != 0:
            chosen = self._ex.lapdiff_plus_color if e.lap_diff > 0 else self._ex.lapdiff_minus_color
            p.setPen(QColor(rowstyle.PALETTE[chosen][1] if chosen in rowstyle.PALETTE else (theme.BLUE if e.lap_diff > 0 else theme.GRAY)))
            p.setFont(make_font(15, True))
            p.drawText(QRectF(tag_x, y, 34, ROW_H), Qt.AlignRight | Qt.AlignVCenter, f"{e.lap_diff:+d}L")
        # caixa de gap colorida + seta de tendência
        bg_color, alpha = _BOX_BG.get(e.box, _BOX_BG["neutral"])
        fg = "#111111" if e.box == STATE_ALERT else (self._rs.text_color("gap") or theme.WHITE)
        icons.pill(p, QRectF(g.gap_x, y + 4, g.gap_w, ROW_H - 8), bg_color, e.gap_text_fmt(self._tf), fg=fg, px=18, radius=3, alpha=alpha)
        self._trend_arrow(p, g.right - g.arrow_w / 2, y + ROW_H / 2, e)
        p.setOpacity(base)

    def _proximity_veils(self, p: QPainter, w: float, y: float, e: RelativeEntry) -> None:
        """Linha acende quando o carro está perto (limites separados à frente e atrás) e, opcionalmente, tinge
        aproximando/afastando (mais forte quanto mais rápido) e avisa de classe mais rápida chegando."""
        ex = self._ex
        if not e.present:
            return

        def veil(color: str, alpha: float, edge: bool = False) -> None:
            c = QColor(color)
            c.setAlphaF(min(1.0, alpha))
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
            if edge:
                c.setAlphaF(0.9)
                p.setBrush(c)
                p.drawRect(QRectF(0, y + 1, 4, ROW_H - 2))

        if ex.approach and e.closing_rate is not None and e.trend in ("closing", "receding"):
            k = min(1.0, abs(e.closing_rate) / RATE_FULL)
            hexc = rowstyle.PALETTE[ex.closing_color if e.trend == "closing" else ex.receding_color][1]
            veil(hexc, 0.08 + 0.34 * k)
        thr = ex.prox_ahead_s if e.side == "ahead" else ex.prox_behind_s
        if thr and e.gap_s is not None and e.gap_s <= thr:
            veil(rowstyle.PALETTE[ex.prox_color][1], 0.16 + 0.32 * (1.0 - e.gap_s / thr), edge=True)

    def _class_warning(self, e: RelativeEntry) -> bool:
        ex = self._ex
        return bool(ex.class_warning and e.present and e.side == "behind" and e.faster_class and e.trend != "receding"
                    and e.gap_s is not None and e.gap_s <= ex.class_warn_s)

    def _column_bgs(self, p: QPainter, y: float) -> None:
        """Fundo próprio das colunas nome e diferença (opção de cor por coluna)."""
        g = self._geo
        for key, x, wid in (("name", g.name_x, g.name_w), ("gap", g.gap_x, g.gap_w)):
            col = self._rs.bg_color(key)
            if col:
                c = QColor(col)
                c.setAlphaF(0.45)
                p.setBrush(c)
                p.drawRect(QRectF(x, y + 1, wid, ROW_H - 2))

    @staticmethod
    def _trend_arrow(p: QPainter, cx: float, cy: float, e: RelativeEntry) -> None:
        """Seta apontando para MIM quando o carro se aproxima, para longe quando se afasta."""
        if e.trend in (None, "steady"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.GRAY))
            p.drawRect(QRectF(cx - 5, cy - 1, 10, 2))
            return
        toward_me_is_down = e.side == "ahead"  # quem está à frente fica acima de mim na lista
        down = toward_me_is_down == (e.trend == "closing")
        color = _TREND_COLOR.get(e.state, theme.WHITE)
        icons.triangle(p, cx, cy, not down, color, 6.5)
