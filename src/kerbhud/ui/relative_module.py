"""Módulo RELATIVE: carros à frente e atrás na pista, no estilo dos overlays de transmissão."""
from __future__ import annotations

import time
from contextlib import contextmanager

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core import badges
from ..core.animation import RowAnim, SlotAnimator
from ..core.classes import class_style, license_color
from ..core.incidents import IncidentCounter
from ..core.irating import format_ir
from ..core.irdeltaanim import IrDeltaAnimator
from ..core.model import CarState
from ..core.relative import (RATE_FULL, RelExtra, BLOCKS, COMPACT_W, format_driver_name, DESIGN_W, FOOTER_H, HEADER_H, NAME_FONT_PX, ROW_H, STATE_ALERT, STATE_DANGER, STATE_FAVORABLE,
                             RelativeEntry, RelativeTracker, RelativeView, get_relative_options)
from ..core import numfmt, rowstyle
from ..core.weather import format_temp
from ..core.relative import get_rel_extra
from . import icons, theme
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
        rows = self._row_count(view) if o.adapt or view.me is None else o.ahead + 1 + o.behind
        with _row_height(o.extra.row_extra):
            used = HEADER_H + rows * ROW_H + (FOOTER_H if o.show_footer else 0.0)
        return avail_w, min(used, avail_h)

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
            self._paint(p, w, h)

    def _paint(self, p: QPainter, w: float, h: float) -> None:
        opts = get_relative_options(self.options)
        view = self._current_view()
        cars = [e.car for e in list(view.ahead) + list(view.behind)] + ([view.me] if view.me is not None else [])
        self._cmap = rowstyle.class_color_map(
            ((class_style(c.class_name, c.class_color, self.snapshot.sim if self.snapshot else None).color, c.position)
             for c in cars), self._rs)
        self._top_bar(p, w, view)
        if self._incidents.available and not view.bar.incidents_text:
            self._events_bar(p, w)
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
            self._footer(p, w, HEADER_H + n_rows * ROW_H, view, opts, self._temps_text(opts))

    # ---- barras ---------------------------------------------------------- #
    def _events_bar(self, p: QPainter, w: float) -> None:
        """LMU não publica incidentes: mostra as batidas e saídas de pista contadas pela telemetria (derivadas)."""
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

    @staticmethod
    def _top_bar(p: QPainter, w: float, view: RelativeView) -> None:
        bar = view.bar
        if bar.sof_text:  # força do grid
            icons.pill(p, QRectF(8, 7, 46, 22), "#2a2a31", "SOF", fg=theme.GRAY, px=13, radius=3)
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(20, True))
            p.drawText(QRectF(60, 2, 90, 32), Qt.AlignLeft | Qt.AlignVCenter, bar.sof_text)
        if bar.incidents_text:  # X tomados / limite: número em branco e ícone colado a ele
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(20, True))
            tw = p.fontMetrics().horizontalAdvance(bar.incidents_text)
            p.drawText(QRectF(w - 10 - tw - 2, 2, tw + 4, 32), Qt.AlignRight | Qt.AlignVCenter, bar.incidents_text)
            icons.x_icon(p, w - 10 - tw - 10, 18, 10, theme.GRAY)

    def _temps_text(self, opts) -> str:
        """"Trk 33°C  Air 24°C" conforme a opção; vazio sem dado do clima."""
        mode = get_rel_extra(self.options).temps
        wx = self.snapshot.weather if self.snapshot is not None else None
        if mode == "off" or wx is None:
            return ""
        parts = []
        if mode in ("track", "both") and wx.track_c is not None:
            parts.append("Trk " + format_temp(wx.track_c, "c"))
        if mode in ("air", "both") and wx.air_c is not None:
            parts.append("Air " + format_temp(wx.air_c, "c"))
        return "   ".join(parts)

    @staticmethod
    def _footer(p: QPainter, w: float, y: float, view: RelativeView, opts, temps: str = "") -> None:
        bar = view.bar
        bg = QColor(theme.PANEL_ALT)
        bg.setAlphaF(0.9)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, y + 2, w, FOOTER_H - 2))
        # "RACE" e o tempo da corrida logo ao lado, sem vão
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(18, True))
        name_w = p.fontMetrics().horizontalAdvance(bar.name)
        p.drawText(QRectF(10, y + 2, name_w + 2, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter, bar.name)
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(17, semibold=True))
        if opts.show_race_time:
            p.drawText(QRectF(10 + name_w + 7, y + 2, 220, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter, bar.time_text)
        if temps:  # temperatura da pista/ar entre o tempo de corrida e a volta (só se couber)
            p.setFont(make_font(17, semibold=True))
            tw = float(p.fontMetrics().horizontalAdvance(temps))
            x0 = float( 10 + name_w + 7 + (p.fontMetrics().horizontalAdvance(bar.time_text) + 18 if opts.show_race_time else 12))
            lap_w_all = (float(p.fontMetrics().horizontalAdvance(bar.lap_text)) + 50) if (bar.lap_text and opts.show_lap) else 0
            if x0 + tw <= w - 8 - lap_w_all:
                p.setPen(QColor(theme.WHITE))
                p.drawText(QRectF(x0, y + 2, tw + 4, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter, temps)
        if bar.lap_text and opts.show_lap:  # "Lap" colado ao valor, ambos encostados na direita
            p.setFont(make_font(18, True))
            val_w = p.fontMetrics().horizontalAdvance(bar.lap_text)
            p.setPen(QColor(theme.WHITE))
            p.drawText(QRectF(w - 8 - val_w - 2, y + 2, val_w + 4, FOOTER_H - 2), Qt.AlignRight | Qt.AlignVCenter,
                       bar.lap_text)
            p.setFont(make_font(16))
            lap_w = p.fontMetrics().horizontalAdvance("Lap")
            p.setPen(QColor(theme.GRAY))
            p.drawText(QRectF(w - 8 - val_w - 5 - lap_w - 2, y + 2, lap_w + 4, FOOTER_H - 2),
                       Qt.AlignRight | Qt.AlignVCenter, "Lap")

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
