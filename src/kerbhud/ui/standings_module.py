"""Módulo STANDINGS: tabela por classe, no estilo dos overlays de transmissão.

**Texto de tamanho fixo:** redimensionar a janela NÃO encolhe nem aumenta o texto. Janela mais baixa = menos
linhas; mais estreita = menos colunas (somem primeiro as menos importantes: NRG, voltas, pneu...); maior =
mais linhas e colunas, até o que você ativou. O tamanho do texto muda arrastando o quadrado vermelho (modo de edição) ou
pelo menu da bandeja (Tamanho do texto).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field, replace
from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

from ..core import badges
from ..core.animation import RowAnim, SlotAnimator, ease_out_cubic
from ..core.classes import license_color, text_on
from ..core.gridtracker import StartGridTracker
from ..core.standings import (FOOTER_H, IR_DELTA_W, SR_W, WIDTHS, INFO_BADGE_R, INFO_FONT_PX, INFO_HELMET_PX, INFO_LABEL_PX, NAME_FONT_PX, NRG_ICON_X, NRG_TEXT_X, NUM2_FONT_PX, NUM_FONT_PX, PAD_BOTTOM,
                              ROW_H, TITLE_FONT_PX, TITLE_ROW_H, TITLE_ROW_Y, TOP_H,
                              ColumnSpec,
                              HeaderLine, Spacer, StandingsOptions, StandingsRow, StandingsView, build_standings,
                              columns_width, nrg_line_widths, fit_columns, fit_rows, get_standings_options, select_lines_by_counts, NrgTracker, LapGainTracker, TIME_COLUMNS, times_hidden)
from ..core.i18n import tr
from ..core.irating import format_ir
from ..core.irdeltaanim import IrDeltaAnimator
from ..core.weather import format_temp, get_temp_unit
from ..core import baritems
from ..core import carstats, laphistory, numfmt, rowstyle, standings_struct, tags
from . import barpaint, icons, theme
from .module_base import ModuleWindow, fit_font, make_font

_ALIGN = {"left": Qt.AlignLeft | Qt.AlignVCenter, "right": Qt.AlignRight | Qt.AlignVCenter,
          "center": Qt.AlignCenter}
_TITLES = {"delta": "", "tire": "Tire", "laps": "Laps", "int": "Int", "gap": "Gap", "best": "Fastest",
           "last": "Last", "lastdiff": "Δ Last", "recent": "Best N", "trend": "Δ N", "model": "Car", "stops": "Stops", "stint": "Stint", "pen": "Pen",
           "pitreq": "Pit?", "integrity": "Dmg", "ptrend": "Δ Pos", "nrg": "NRG"}
_DIM = {"none": 1.0, "other_class": 0.66, "pit": 0.78, "left": 0.60, "out": 0.40}
_TAG_BG = {"PIT": theme.YELLOW, "OUT": "#5a5a63", "GAR": "#5a5a63", "DSQ": theme.RED, "FIN": theme.WHITE}
LOGO_SIZE = 30.0  # logos das marcas: bem visíveis dentro da linha de 30
FLAG_W, FLAG_H = 28.0, 19.0
EMPTY_W = 520.0  # largura do painel quando ainda não há dados
TIMES_IN_S = 0.8  # as colunas de tempo entram deslizando e com fade quando eu completo a 1ª volta
TIMES_SLIDE = 18.0  # distância (unidades de projeto) que elas deslizam
FADE_IN_S = 0.6  # o Standings aparece com fade-in (não surge de repente quando alguém faz a primeira volta)


@dataclass
class _Prep:
    """Tudo o que depende da janela e do snapshot (calculado uma vez por combinação)."""
    opts: StandingsOptions
    cols: list[ColumnSpec]
    view: Optional[StandingsView] = None
    lines: list = field(default_factory=list)
    used_w: float = EMPTY_W
    used_h: float = TOP_H + 3 * ROW_H
    message: str = ""
    hidden: bool = False  # treino/qualy sem nenhum tempo ainda: o módulo não aparece
    times_hidden: bool = False  # treino/qualy: colunas de tempo escondidas até a minha 1ª volta


_NAME_ALIGN = {"left": Qt.AlignLeft, "center": Qt.AlignHCenter, "right": Qt.AlignRight}


class StandingsModule(ModuleWindow):
    REPAINT_HZ = 10  # muda devagar: não precisa redesenhar a cada quadro da tela
    CORNER = 8.0
    ANCHOR_TOPLEFT = True
    FIXED_SCALE = True
    USES_FONT_OPTION = True

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        self._grid = StartGridTracker()
        self._anim = SlotAnimator()
        self._irdelta = IrDeltaAnimator()  # rolagem + pulso do ganho/perda de iRating
        self._clock = time.monotonic  # injetável nos testes
        self._tag_t0: dict = {}  # (piloto, etiqueta) -> quando apareceu (animação de entrada)
        self._prep: Optional[_Prep] = None
        self._prep_snap = None
        self._prep_key = None
        self._stats = carstats.CarStats()  # paradas, voltas no stint e tendência de posição
        self._pit = tags.PitTimer()  # tempo parado nos boxes (etiqueta do cronômetro de pit)
        self._hist = laphistory.LapHistory()  # melhor volta recente e variação em N voltas
        self._gain = LapGainTracker()  # ganho/perda da última volta de cada carro
        self._nrg = NrgTracker()  # a coluna NRG existe se alguma categoria da sessão tem energia virtual
        self._had_content = False
        self._fade_t0: Optional[float] = None
        self._times_prev_hidden = False
        self._times_t0: Optional[float] = None  # início da animação das colunas de tempo
        self._tcol = 1.0  # progresso 0..1 da entrada das colunas de tempo

    # ---- layout (depende da área disponível) ---------------------------- #
    def _prepare(self, aw: float, ah: float) -> _Prep:
        snap = self.snapshot
        opts = get_standings_options(self.options)
        if snap is not None and snap.connected:  # colunas diferentes em treino / qualificação / corrida (opção)
            opts = replace(opts, columns=standings_struct.effective_columns(opts.columns, opts.struct, snap.session.session_type))
        key = (round(aw, 1), round(ah, 1), opts)
        if self._prep is not None and self._prep_snap is snap and self._prep_key == key:
            return self._prep
        df, hf = opts.driver_factor, opts.header_factor
        gu = tags.gutter_units(opts.tags)  # faixa à direita do painel para as etiquetas
        cols = fit_columns(opts, aw / df - gu)  # colunas que cabem SEM encolher a fonte (em unidades já sem o tamanho dos pilotos)
        if snap is None or not snap.connected:
            self._grid.reset()
            self._anim.reset()
            self._nrg.reset()
            self._gain.reset()
            self._hist.reset()
            self._stats.reset()
            self._pit.reset()
            self._irdelta.reset()
            prep = _Prep(opts, cols, message="SEM DADOS")
        else:
            view = build_standings(snap, opts, self._grid.update(snap), self.ctx.flag_resolver, self._gain.update(snap), self._hist.update(snap), self._stats.update(snap),
                                   self._pit.update(snap))
            if opts.ir_anim:
                self._irdelta.update({r.car.idx: r.ir_delta for r in view.rows if r.ir_delta is not None}, self._clock())
            else:
                self._irdelta.reset()
            if view.hidden:
                self._anim.reset()
                prep = _Prep(opts, cols, view, message=tr("Aparece quando alguém fizer um tempo de volta"), hidden=True)
            elif not view.groups:
                self._anim.reset()
                prep = _Prep(opts, cols, view, message=tr("AGUARDANDO CLASSIFICAÇÃO"))
            else:
                drop = set()
                th = times_hidden(snap, opts)
                if not self._nrg.visible(snap):  # nenhuma categoria da sessão tem NRG: a coluna some
                    drop.add("nrg")
                if th:  # treino/qualy: sem tempos até eu completar uma volta
                    drop |= TIME_COLUMNS
                if drop:
                    cols = fit_columns(replace(opts, columns=opts.columns - drop), aw / df - gu)
                lines = select_lines_by_counts(view.groups, fit_rows(opts, ah), opts)  # linhas que cabem na altura
                used_h = opts.top_h + len(lines) * opts.row_h + (FOOTER_H if opts.show_footer else 0.0) + PAD_BOTTOM
                prep = _Prep(opts, cols, view, lines, columns_width(cols) * df, used_h, times_hidden=th)
        self._prep, self._prep_snap, self._prep_key = prep, snap, key
        return prep

    def _tick_times(self, hidden: bool, now: float) -> None:
        """Quando as colunas de tempo passam de escondidas a visíveis, inicia a animação de entrada (fade + deslize)."""
        if self._times_prev_hidden and not hidden:
            self._times_t0 = now
        self._times_prev_hidden = hidden
        if hidden or self._times_t0 is None:
            self._tcol = 1.0 if self._times_t0 is None else self._tcol
            return
        t = (now - self._times_t0) / TIMES_IN_S
        if t >= 1.0:
            self._times_t0, self._tcol = None, 1.0
        else:
            self._tcol = ease_out_cubic(max(t, 0.0))

    def _times_anim(self, p: QPainter, key: str):
        """Aplica opacidade e deslocamento da entrada nas colunas de tempo (devolve True se precisa p.restore())."""
        if self._tcol >= 1.0 or key not in TIME_COLUMNS:
            return False
        p.save()
        p.setOpacity(p.opacity() * self._tcol)
        p.translate((1.0 - self._tcol) * TIMES_SLIDE, 0)
        return True

    def frame_alpha(self, w: float, h: float) -> float:
        """Fade-in quando a classificação passa a ter conteúdo (primeira volta em treino/qualy, início da corrida...).

        Só a CHEGADA do conteúdo dispara o fade; redimensionar a janela ou trocar de linhas não repete."""
        scale = self.fixed_scale_px()
        prep = self._prepare(w / scale, h / scale)
        now = self._clock()
        has_content = bool(prep.lines)
        if has_content and not self._had_content:
            self._fade_t0 = now
        self._had_content = has_content
        if self._fade_t0 is None:
            return 1.0
        t = (now - self._fade_t0) / FADE_IN_S
        if t >= 1.0:
            self._fade_t0 = None
            return 1.0
        return ease_out_cubic(t)

    def layout_size(self, avail_w: float, avail_h: float) -> tuple[float, float]:
        prep = self._prepare(avail_w, avail_h)
        if prep.hidden and not self._edit:
            return 0.0, 0.0  # nada a mostrar: nem o painel aparece
        return min(prep.used_w + tags.gutter_units(prep.opts.tags) * prep.opts.driver_factor, max(avail_w, 1.0)), prep.used_h

    def panel_segments(self, aw: float, ah: float):
        """Painel mais estreito nas classes sem NRG (a linha dessas classes termina antes da coluna NRG)."""
        prep = self._prepare(aw, ah)
        if prep.message or (prep.hidden and not self._edit):
            return None
        o, df = prep.opts, prep.opts.driver_factor
        widths = [x * df for x in nrg_line_widths(prep.lines, prep.cols, prep.used_w / df)]
        if not widths or (min(widths) >= prep.used_w - 0.5 and not o.tags.show):
            return None  # painel retangular (com as etiquetas ligadas o painel nunca cobre a faixa delas: segue abaixo)
        segs = [(0.0, o.top_h, prep.used_w)]  # barra de cima: largura toda (tem os títulos das colunas)
        for k, wd in enumerate(widths):
            y0, y1 = o.top_h + k * o.row_h, o.top_h + (k + 1) * o.row_h
            if segs[-1][2] == wd and abs(segs[-1][1] - y0) < 0.01:
                segs[-1] = (segs[-1][0], y1, wd)
            else:
                segs.append((y0, y1, wd))
        if prep.used_h > segs[-1][1] + 0.01:  # rodapé (perfil): largura toda
            segs.append((segs[-1][1], prep.used_h, prep.used_w))
        return segs

    # ---- desenho -------------------------------------------------------- #
    def paint_content(self, p: QPainter, aw: float, ah: float) -> None:
        self._rs = rowstyle.get_row_style(self.options, "standings")
        with rowstyle.themed(self._rs, theme):  # tema claro / alto contraste / daltônicos
            self._paint(p, aw, ah)

    def _paint(self, p: QPainter, aw: float, ah: float) -> None:
        prep = self._prepare(aw, ah)
        w = prep.used_w
        if prep.message:
            self.is_animating = False
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(20, True))
            p.drawText(QRectF(0, prep.opts.top_h, w, prep.used_h - prep.opts.top_h), Qt.AlignCenter, prep.message)
            return
        view, opts, cols = prep.view, prep.opts, prep.cols
        self._cmap = rowstyle.class_color_map(((r.class_color, r.car.position) for r in view.rows), self._rs)
        df, hf = opts.driver_factor, opts.header_factor
        self._tick_times(prep.times_hidden, self._clock())
        lines = prep.lines
        # a 1ª classe da lista não tem NRG: o título "NRG" não aparece sobre ela (as outras classes seguem com a coluna)
        nrg_w = nrg_line_widths(lines, cols, w / df)
        self._top_bar(p, w, view, cols, hf, df, hide_nrg=bool(nrg_w) and nrg_w[0] < w / df - 0.01)
        self._rivals = self._rival_rows(lines) if self._rs.rivals else set()
        now = self._clock()
        self._anim.enabled = opts.animations
        keys = self._keys(lines)
        self._anim.set_targets([(key, rank) for key, rank in keys], now)
        order = []
        for k, line in enumerate(lines):
            an = self._anim.sample(keys[k][0], now)
            order.append((an.moving, k, line, an))
        widths = nrg_line_widths(lines, cols, w / df)  # classe sem NRG: a linha termina antes da coluna NRG
        seen_tags = {(ln.car.idx, tg.kind) for ln in lines if hasattr(ln, "tags") for tg in ln.tags}
        self._tag_t0 = {k: self._tag_t0.get(k, now) for k in seen_tags}  # etiqueta nova: começa a animação de entrada
        tag_w = tags.gutter_units(opts.tags) - 6.0
        order.sort(key=lambda t: t[0])  # quem está se movendo é desenhado por último (fica por cima)
        for _moving, k, line, an in order:
            y = opts.top_h + (k + an.dy_rows) * opts.row_h
            p.save()
            p.translate(0, y)  # cada linha é desenhada no tamanho de sempre e ampliada/reduzida por "Tamanho dos pilotos"
            p.scale(df, df)
            if isinstance(line, HeaderLine):
                self._group_header(p, widths[k], 0.0, line, an)
            elif isinstance(line, Spacer):
                pass  # linha em branco entre classes
            elif line is None:
                self._separator(p, widths[k], 0.0)
            else:
                self._row(p, widths[k], 0.0, line, cols, k, an)
                if opts.tags.show and line.tags:
                    self._row_tags(p, line, widths[k] + 6.0, 0.0, tag_w, now)  # logo depois do fim da linha (classes sem NRG: mais perto)
            p.restore()
        self.is_animating = (self._anim.active(now) or self._fade_t0 is not None or self._tcol < 1.0
                             or any(k[1] in ("finish", "black", "pit_live") or now - t0 < 0.6 for k, t0 in self._tag_t0.items()))  # o fade também pede repintura
        if opts.show_footer:
            self._footer(p, w, opts.top_h + len(lines) * opts.row_h, view, opts)

    @staticmethod
    def _keys(lines: list) -> list[tuple]:
        """Chave estável e posição na classe de cada linha (base da animação de ultrapassagem)."""
        out, seps = [], 0
        for ln in lines:
            if isinstance(ln, HeaderLine):
                out.append((("h", ln.label), 0))
            elif isinstance(ln, Spacer):
                out.append((("sp", seps), 0))
                seps += 1
            elif ln is None:
                out.append((("sep", seps), 0))
                seps += 1
            else:
                out.append((ln.car.idx, int(ln.pos_text) if ln.pos_text.isdigit() else 0))
        return out

    # ---- barra superior -------------------------------------------------- #
    HEADER_STYLE = barpaint.BarStyle(value_px=INFO_FONT_PX, label_px=INFO_LABEL_PX, gap=24.0, icon_px=INFO_HELMET_PX,
                                     x_color=theme.RED, x_px=12.0)
    FOOTER_STYLE = barpaint.BarStyle(value_px=19.0, label_px=15.0, gap=18.0, icon_px=20.0, x_color=theme.RED)

    @staticmethod
    def _text(p: QPainter, x: float, text: str, px: int, color: str, bold: bool = True, draw: bool = True) -> float:
        """Desenha um texto na linha de cima da barra e devolve a posição logo depois dele."""
        p.setPen(QColor(color))
        p.setFont(make_font(px, bold))
        tw = p.fontMetrics().horizontalAdvance(text)
        if draw:
            p.drawText(QRectF(x, 1, tw + 4, 24), Qt.AlignLeft | Qt.AlignVCenter, text)
        return x + tw

    def _info_row(self, p: QPainter, bar, draw: bool) -> float:
        """Itens da linha de cima da barra (tempo, incidentes, volta, pilotos), da esquerda para a direita conforme a
        largura real de cada texto. Com `draw=False` só mede e devolve onde a linha termina (em unidades de projeto)."""
        o = get_standings_options(self.options)
        style = o.session_style
        items = o.struct.header_items
        x0 = 14.0
        if style in ("icon", "both"):
            if draw:
                icons.session_badge(p, 14 + INFO_BADGE_R, 13, INFO_BADGE_R, bar.letter)
            x0 = 14 + 2 * INFO_BADGE_R + 8
        if style in ("name", "both") and bar.name and bar.time_text:  # nome da sessão (RACE, QUALIFY, PRACTICE) antes do tempo
            x0 = self._text(p, x0, bar.name, INFO_FONT_PX, theme.GRAY, draw=draw) + 10
        x = x0
        unit = get_temp_unit(self.options)
        drawn = False
        for it in baritems.bar_items(items, self.snapshot, bar, unit):  # na ordem escolhida (aba "Cabeçalho e rodapé")
            x += barpaint.draw_item(p, x, 1.0, 24.0, it, self.HEADER_STYLE, 1.0, draw) + 24.0
            drawn = True
        return x - 24.0 if drawn else x

    def _top_bar(self, p: QPainter, w: float, view: StandingsView, cols: list[ColumnSpec], hf: float = 1.0,
                 df: float = 1.0, hide_nrg: bool = False) -> None:
        bar = view.bar
        # a linha de cima nunca invade os títulos das colunas: se o "Tamanho do cabeçalho" não couber, encolhe só o
        # necessário (mínimo 60% do tamanho de sempre)
        titled = [(c.x + (NRG_ICON_X if c.key == "nrg" else 0.0)) * df for c in cols if self._title(c.key, get_standings_options(self.options)) and not (hide_nrg and c.key == "nrg")]
        info_scale = hf
        if titled:
            width = float(self._info_row(p, bar, draw=False))
            if width > 0:
                info_scale = min(hf, max((min(titled) - 14) / width, 0.6))
        p.save()
        p.scale(info_scale, info_scale)  # "Tamanho do cabeçalho": tempo, incidentes, volta e pilotos
        self._info_row(p, bar, draw=True)
        p.restore()
        # títulos das colunas: maiores (17), encolhem só se a coluna for estreita demais (ex.: "Tire").
        # Ficam sobre as colunas (que seguem o "Tamanho dos pilotos") e usam o tamanho do cabeçalho.
        p.setPen(QColor(theme.GRAY))
        for c in cols:
            title = self._title(c.key, get_standings_options(self.options))
            if title and not (hide_nrg and c.key == "nrg"):
                shift = NRG_ICON_X if c.key == "nrg" else 0.0  # o título fica sobre a bateria
                avail = (c.w - 4 - shift) * df
                moved = self._times_anim(p, c.key)
                p.setFont(fit_font(p, title, TITLE_FONT_PX * hf, avail, True, 12.0 * hf))
                p.drawText(QRectF((c.x + shift) * df, TITLE_ROW_Y * hf, avail, TITLE_ROW_H * hf), _ALIGN[c.align], title)
                if moved:
                    p.restore()

    def _row_tags(self, p: QPainter, row, x0: float, y: float, avail: float, now: float) -> None:
        """Etiquetas do piloto na faixa à direita do painel (fora das colunas), com animação de entrada."""
        cy = y + ROW_H / 2
        f = tags.TAG_SIZES.get(get_standings_options(self.options).tags.size, 1.0)
        p.save()
        p.translate(x0, cy)  # "Etiquetas: tamanho": cresce/encolhe a partir da ponta da linha, na vertical centrada
        p.scale(f, f)
        p.translate(0.0, -cy)
        x, right = 0.0, avail / f
        base = self.effective_opacity
        for tag in row.tags:
            age = now - self._tag_t0.get((row.car.idx, tag.kind), now)
            dx, alpha = tags.enter_motion(age)
            if tag.kind in ("finish", "black", "purple", "green"):
                wd = 28.0 if tag.kind == "finish" else 24.0
            else:
                wd = min(right - x, 14.0 + 9.0 * len(tag.text))
                if wd < 30.0:
                    break
            if x + wd > right + 0.5:
                break
            p.save()
            p.setOpacity(base * alpha)
            p.translate(dx, 0.0)
            if tag.kind == "finish":
                icons.checker_flag(p, x + 2.0, cy, 24.0, 16.0, wave=now * 7.0)  # ondula enquanto estiver na tela
            elif tag.kind == "black":
                p.setOpacity(base * alpha * (0.78 + 0.22 * math.sin(now * 5.0)))  # pulsa devagar
                icons.black_flag(p, x + 3.0, cy)
            elif tag.kind in ("purple", "green"):
                sc = tags.pop_scale(age)  # salta ao aparecer
                p.translate(x + 10.0, cy)
                p.scale(sc, sc)
                p.translate(-(x + 10.0), -cy)
                if tag.kind == "purple":
                    icons.stopwatch(p, x, cy, icons.PURPLE_BG, icons.PURPLE_FG)
                else:
                    icons.stopwatch(p, x, cy, "#14532d", "#86efac")
            else:  # pit_live (verde, contando) / pit_last (cinza: "L6 32s")
                live = tag.kind == "pit_live"
                if live:
                    p.setOpacity(base * alpha * (0.85 + 0.15 * math.sin(now * 6.0)))
                icons.pill(p, QRectF(x, y + 5, wd, ROW_H - 10), theme.GREEN if live else "#3a3a44", tag.text,
                           fg="#0b2a14" if live else "#d0d0d8", px=13, radius=4, fit=True)
            p.restore()
            x += wd + 4.0
        p.restore()

    def _small_stat_cell(self, p: QPainter, key: str, row, c, y: float, rect, gray) -> None:
        """Paradas, voltas no stint, penalidades, integridade e tendência de posição (sem valor = "—" cinza)."""
        color, text = QColor(theme.WHITE), "—"
        if key == "stops" and row.stops is not None:
            text = str(row.stops)
        elif key == "stint" and row.stint_laps is not None:
            text = str(row.stint_laps)
        elif key == "pen" and row.penalties is not None:
            text = str(row.penalties)
            color = QColor(theme.RED if row.penalties > 0 else theme.GRAY)
        elif key == "integrity" and row.integrity is not None:
            v = row.integrity
            text = f"{v:.0f}%"
            color = QColor(theme.GREEN if v >= 80 else theme.YELLOW if v >= 50 else theme.RED)
        elif key == "ptrend" and row.pos_gain is not None:
            g = row.pos_gain
            text = f"▲{g}" if g > 0 else f"▼{-g}" if g < 0 else "="
            color = QColor(theme.GREEN if g > 0 else theme.RED if g < 0 else theme.GRAY)
        if text == "—":
            color = QColor(gray)
        elif key not in ("pen", "integrity", "ptrend"):
            color = self._tcolor(key, theme.WHITE)
        p.setPen(color)
        p.setFont(fit_font(p, text, NUM2_FONT_PX, c.w - 6, True))
        p.drawText(rect, Qt.AlignHCenter | Qt.AlignVCenter, text)

    @staticmethod
    def _title(key: str, opts) -> str:
        n = opts.laps.recent_laps
        if key == "recent":
            return f"Best {n}"  # melhor volta entre as últimas N
        if key == "trend":
            return f"Δ {n}L"  # variação do ritmo em N voltas
        return _TITLES.get(key, "")

    # ---- estilo das linhas (cores, destaque, fundo) ------------------------ #
    _rs = rowstyle.RowStyle()
    _cmap: dict = {}
    _rivals: set = set()

    def _ccolor(self, color: str) -> str:
        """Cor da classe escolhida pela pessoa (ou a automática)."""
        return self._cmap.get(color, color)

    @staticmethod
    def _rival_rows(lines) -> set:
        """Índices das linhas do carro logo à frente e logo atrás de mim (na mesma classe)."""
        me = next((k for k, l in enumerate(lines) if isinstance(l, StandingsRow) and l.is_player), None)
        near = rowstyle.neighbours(me, len(lines))
        return {k for k in near if isinstance(lines[k], StandingsRow)}

    def _tcolor(self, key: str, default: str) -> QColor:
        c = self._rs.text_color(key)
        return QColor(c if c else default)

    # ---- linhas ---------------------------------------------------------- #
    def _group_header(self, p: QPainter, w: float, y: float, line: HeaderLine, an: RowAnim) -> None:
        base = self.effective_opacity
        p.setOpacity(base * an.alpha * an.content_alpha)
        bg = QColor(theme.PANEL_ALT)
        bg.setAlphaF(0.9)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, y + 2, w, ROW_H - 2))
        cc = self._ccolor(line.color)
        p.setBrush(QColor(cc))
        p.drawRect(QRectF(0, y + ROW_H - 2, w, 2))  # linha na cor da classe
        # selo da classe: [capacete] quantidade de pilotos da classe + nome. O texto e o capacete usam a
        # cor de maior contraste com a classe; a viseira "vazada" mostra a cor da classe por trás.
        icons.pill(p, QRectF(8, y + 4, 128, ROW_H - 8), cc, "", radius=3)
        fg = text_on(cc)
        icons.helmet(p, 16, y + ROW_H / 2 - 8, 16, fg, visor=cc)
        p.setPen(QColor(fg))
        p.setFont(make_font(17, True))
        p.drawText(QRectF(42, y + 4, 30, ROW_H - 8), Qt.AlignLeft | Qt.AlignVCenter, str(line.count))
        p.drawText(QRectF(72, y + 4, 62, ROW_H - 8), Qt.AlignLeft | Qt.AlignVCenter, line.label)
        if line.sof:  # SOF da classe (opção), ao lado do selo
            p.setPen(QColor(theme.WHITE))
            p.setFont(make_font(16, True))
            p.drawText(QRectF(146, y + 4, 110, ROW_H - 8), Qt.AlignLeft | Qt.AlignVCenter, f"SOF {format_ir(line.sof)}")
        p.setOpacity(base)

    @staticmethod
    def _separator(p: QPainter, w: float, y: float) -> None:
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(16, True))
        p.drawText(QRectF(0, y, w, ROW_H), Qt.AlignCenter, "···")

    def _row(self, p: QPainter, w: float, y: float, row: StandingsRow, cols: list[ColumnSpec], k: int,
             an: RowAnim) -> None:
        base = self.effective_opacity
        p.setOpacity(base * _DIM[row.dim] * an.alpha * an.content_alpha)
        rs = self._rs
        bg = QColor(theme.PANEL_ALT)
        bg.setAlphaF(rs.row_alpha(k))
        if row.is_player:
            bg = QColor(rs.me_hex())
            bg.setAlphaF(rs.me_alpha())
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
        if row.favorite:  # favorito: véu e faixa na cor escolhida (à esquerda)
            fv = QColor(rowstyle.PALETTE[get_standings_options(self.options).struct.fav_color][1])
            fv.setAlphaF(0.22)
            p.setBrush(fv)
            p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
            fv.setAlphaF(0.95)
            p.setBrush(fv)
            p.drawRect(QRectF(0, y + 1, 4, ROW_H - 2))
        if k in self._rivals:  # rival direto (carro da frente e de trás): faixa na lateral e véu na linha
            rv = QColor(rs.rival_hex())
            rv.setAlphaF(0.22)
            p.setBrush(rv)
            p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
            rv.setAlphaF(0.9)
            p.setBrush(rv)
            p.drawRect(QRectF(w - 4, y + 1, 4, ROW_H - 2))
        for c in cols:  # fundo próprio de colunas de texto
            bgc = rs.bg_color(c.key)
            if bgc:
                cb = QColor(bgc)
                cb.setAlphaF(0.45)
                p.setBrush(cb)
                p.drawRect(QRectF(c.x, y + 1, c.w, ROW_H - 2))
        if an.flash:  # ultrapassagem: destaque verde (ganhou) ou vermelho (perdeu) que some em ~1 s
            flash = QColor(theme.GREEN if an.flash > 0 else theme.RED)
            flash.setAlphaF(0.42 * abs(an.flash))
            p.setBrush(flash)
            p.drawRect(QRectF(0, y + 1, w, ROW_H - 2))
            edge = QColor(theme.GREEN if an.flash > 0 else theme.RED)
            edge.setAlphaF(min(1.0, abs(an.flash) * 1.4))
            p.setBrush(edge)
            p.drawRect(QRectF(0, y + 1, 4, ROW_H - 2))
        for c in cols:
            moved = self._times_anim(p, c.key)
            self._cell(p, c, y, row)
            if moved:
                p.restore()
        p.setOpacity(base)

    def _cell(self, p: QPainter, c: ColumnSpec, y: float, row: StandingsRow) -> None:
        key = c.key
        rect = QRectF(c.x + 2, y, c.w - 4, ROW_H)
        white, gray = QColor(theme.WHITE), QColor(theme.GRAY)
        cy = y + ROW_H / 2
        if key == "pos":
            p.setPen(white)
            p.setFont(make_font(20, True))
            p.drawText(rect, Qt.AlignCenter, row.pos_text)
        elif key == "num":
            icons.slash(p, c.x + 3, y + 6, 6, ROW_H - 12, self._ccolor(row.class_color))
            p.setPen(white)
            p.setFont(make_font(19, True))
            p.drawText(QRectF(c.x + 17, y, c.w - 18, ROW_H), Qt.AlignLeft | Qt.AlignVCenter, row.number_text or "?")
        elif key == "flag":
            if row.country and self.ctx.flags is not None:  # bandeira do país (nada se o arquivo não existir)
                self.ctx.flags.draw(p, row.country, c.x + (c.w - FLAG_W) / 2, cy - FLAG_H / 2, FLAG_W, FLAG_H)
            elif row.badge:  # sem bandeira (LMU): o selo de contato ocupa o lugar dela
                icons.contact_badge(p, c.x + c.w / 2, cy, row.badge, self.ctx.badges, ROW_H - 8)
        elif key == "name":
            avail = c.w - 4
            p.save()
            p.setClipRect(QRectF(c.x, y, c.w, ROW_H))
            p.setPen(self._tcolor("name", theme.WHITE))
            # nome COMPLETO: sem abreviar nem cortar; se for muito longo, a fonte encolhe até caber
            p.setFont(fit_font(p, row.name, NAME_FONT_PX, avail, True))
            p.drawText(QRectF(c.x + 2, y, avail + 2, ROW_H), _NAME_ALIGN.get(get_standings_options(self.options).text.name_align, Qt.AlignLeft) | Qt.AlignVCenter, row.name)
            p.restore()
        elif key == "status":  # PIT / OUT / GAR / DSQ / FIN: coluna própria (a pessoa põe onde quiser em "Ordem das colunas")
            if row.status_tag:
                icons.pill(p, QRectF(c.x + (c.w - 34) / 2, y + 6, 34, ROW_H - 12), _TAG_BG.get(row.status_tag, "#5a5a63"),
                           row.status_tag, px=12, radius=3)
        elif key == "license":
            prof = self.snapshot.profile if self.snapshot else None
            if row.is_player and not row.license_class and not row.irating_text and prof is not None:
                x = c.x + 2  # LMU: seus ranks [DR | B2] [SR | S3] (só o seu é conhecido)
                for label, value in (("DR", prof.driver_rank), ("SR", prof.safety_rank)):
                    if value:
                        x += icons.rank_chip(p, x, cy, label, str(value), badges.tier_color(value), h=ROW_H - 8,
                                             px=12, compact=True) + 4
            o = get_standings_options(self.options)
            sh = SR_W if o.show_sr else 0.0  # com o SR ligado, a letra e o iRating deslocam para a direita
            if row.license_class:
                if o.show_sr and row.license_sr_text:  # [SR][letra]: pontos da licença (como no Relative)
                    icons.pill(p, QRectF(c.x + 2, y + 4, SR_W - 6, ROW_H - 8), icons.shade(license_color(row.license_class), 0.55),
                               row.license_sr_text, fg=theme.WHITE, px=15, radius=3)
                icons.pill(p, QRectF(c.x + 2 + sh, y + 4, 26, ROW_H - 8), license_color(row.license_class),
                           row.license_class, px=17, radius=3)
            if row.irating_text:
                show_d = row.ir_delta is not None and c.w >= WIDTHS["license"] + IR_DELTA_W + sh - 0.5  # coluna alargada = opção ligada
                pw = 66 + (IR_DELTA_W if show_d else 0)
                shown = self._irdelta.value(row.car.idx, row.ir_delta) if show_d else None  # número em rolagem
                pulse = self._irdelta.pulse(row.car.idx, self._clock()) if show_d else (0.0, 0)
                pill_rect = QRectF(c.x + 33 + sh, y + 4, pw, ROW_H - 8)
                if o.ir_style == "tinted":  # pílula verde/vermelha com o valor assinado (+36 / -50)
                    icons.ir_tinted(p, pill_rect, row.irating_text, shown, px=16)
                else:
                    icons.pill(p, QRectF(c.x + 33 + sh, y + 4, pw, ROW_H - 8), "#f4f4f5",
                               "" if show_d else row.irating_text, fg="#111111", px=16, radius=3)
                    if show_d:
                        p.setPen(QColor("#111111"))
                        p.setFont(make_font(16, True))
                        p.drawText(QRectF(c.x + 39 + sh, y + 4, 56, ROW_H - 8), Qt.AlignLeft | Qt.AlignVCenter, row.irating_text)
                        good = shown >= 0  # variação projetada (estimativa), como no Relative
                        col = "#14a24d" if good else "#d63a3f"
                        icons.triangle(p, c.x + 33 + sh + 66 - 2, cy, good, col, 5.0)
                        p.setPen(QColor(col))
                        p.setFont(make_font(14, True))
                        p.drawText(QRectF(c.x + 33 + sh + 66 + 5, y + 4, IR_DELTA_W - 6, ROW_H - 8),
                                   Qt.AlignLeft | Qt.AlignVCenter, str(abs(shown)))
                icons.ir_pulse(p, pill_rect, *pulse)
        elif key == "brand":
            logos = self.ctx.logos
            if row.brand is not None:  # logo REAL da marca (nada é desenhado se o arquivo não existir)
                icons.brand_logo(p, c.x + c.w / 2, cy, row.brand, logos, LOGO_SIZE)
            elif logos is not None:
                logos.note_unrecognized(row.car.team_name, row.car.vehicle_raw, row.car.class_name)
        elif key == "delta":
            if row.pos_change is not None:
                icons.pos_change(p, rect, row.pos_change)
        elif key == "tire":
            if row.tire and row.tire_letters:  # estilo de letras: MMMM, cada letra na cor do composto
                px = 15
                p.setFont(make_font(px, True))
                step = (c.w - 6) / 4
                for k, ch in enumerate(row.tire_letters):
                    p.setPen(QColor(icons.compound_color(ch)))
                    p.drawText(QRectF(c.x + 3 + k * step, y, step, ROW_H), Qt.AlignCenter, ch)
            elif row.tire:
                draw = icons.tire if icons.get_tire_style(self.options) == "classic" else icons.tire_ring
                if row.tire_rear:  # LMU: composto da frente e o de trás são diferentes -> dois pneus menores lado a lado
                    draw(p, c.x + c.w / 2 - 8.5, cy, row.tire, 7.5)
                    draw(p, c.x + c.w / 2 + 8.5, cy, row.tire_rear, 7.5)
                else:
                    draw(p, c.x + c.w / 2, cy, row.tire)
        elif key == "laps":
            p.setPen(white)
            p.setFont(fit_font(p, row.laps_text, NUM2_FONT_PX, c.w - 8, True))  # encolhe só se não couber
            p.drawText(rect, Qt.AlignCenter, row.laps_text)
        elif key == "nrg":
            if row.energy_pct is not None:
                icons.battery(p, c.x + NRG_ICON_X, cy - 8, row.energy_pct)
                lvl = row.energy_pct
                p.setPen(QColor(theme.GREEN if lvl > 50 else theme.YELLOW if lvl >= 20 else theme.RED)
                         if self.options.get("level_colors") is True else white)  # opção: % na cor do nível
                pct = f"{row.energy_pct:.0f}%"
                p.setFont(fit_font(p, pct, NUM2_FONT_PX, c.w - NRG_TEXT_X - 4, True))
                p.drawText(QRectF(c.x + NRG_TEXT_X, y, c.w - NRG_TEXT_X, ROW_H), Qt.AlignLeft | Qt.AlignVCenter, pct)
        elif key == "lastdiff":
            g = row.last_gain
            if g is None:
                p.setPen(gray)
                text = "—"
            else:  # verde = bateu a própria melhor volta, vermelho = ficou atrás dela
                p.setPen(QColor(theme.GREEN if g < -0.0005 else theme.RED if g > 0.0005 else theme.GRAY))
                text = f"{g:+.3f}" if abs(g) >= 0.0005 else "0.000"
            p.setFont(fit_font(p, text, NUM2_FONT_PX, c.w - 8, True))
            p.drawText(rect, Qt.AlignRight | Qt.AlignVCenter, text)
        elif key == "model":  # modelo do carro (LMU: nome do carro publicado pelo jogo)
            text = row.model or (row.car.vehicle_raw or "")
            p.save()
            p.setClipRect(QRectF(c.x, y, c.w, ROW_H))
            p.setPen(self._tcolor("model", theme.WHITE) if text else gray)
            p.setFont(fit_font(p, text or "—", NUM2_FONT_PX, c.w - 6, True))
            p.drawText(QRectF(c.x + 2, y, c.w - 4, ROW_H), Qt.AlignLeft | Qt.AlignVCenter, text or "—")
            p.restore()
        elif key in ("stops", "stint", "ptrend", "integrity", "pen"):
            self._small_stat_cell(p, key, row, c, y, rect, gray)
        elif key == "pitreq":  # pediu parada: pílula amarela
            if row.pit_request:
                icons.pill(p, QRectF(c.x + (c.w - 40) / 2, y + 6, 40, ROW_H - 12), theme.YELLOW, "PIT", fg="#111111", px=12, radius=3)
        elif key == "recent":  # melhor volta entre as últimas N voltas
            text = row.recent_text
            p.setPen(gray if text == "—" else self._tcolor("recent", theme.WHITE))
            p.setFont(fit_font(p, text, NUM_FONT_PX, c.w - 8, True))
            p.drawText(rect, Qt.AlignRight | Qt.AlignVCenter, text)
        elif key == "trend":  # última volta menos a de N voltas antes: verde = ficou mais rápido, vermelho = mais lento
            v = row.trend_s
            if v is None:
                p.setPen(gray)
                text = "—"
            else:
                p.setPen(QColor(theme.GREEN if v < -0.0005 else theme.RED if v > 0.0005 else theme.GRAY))
                text = f"{v:+.3f}" if abs(v) >= 0.0005 else "0.000"
            p.setFont(fit_font(p, text, NUM2_FONT_PX, c.w - 8, True))
            p.drawText(rect, Qt.AlignRight | Qt.AlignVCenter, text)
        else:  # int, gap, best, last
            lap_style = get_standings_options(self.options).laps
            text = {"int": row.int_text, "gap": row.gap_text, "best": row.best_text, "last": row.last_text}[key]
            if key == "best" and row.best_flag == "class" and text != "—" and lap_style.best_style == "pill":
                icons.pill(p, QRectF(c.x + 2, y + 2, c.w - 4, ROW_H - 4), icons.PURPLE_BG, text,
                           fg=icons.PURPLE_FG, px=NUM_FONT_PX, radius=3, fit=True)
                return
            blank = text in ("—", "") or (key in ("int", "gap") and text == numfmt.leader(get_standings_options(self.options).text)
                                          and row.pos_text in ("1", "—"))
            p.setPen(gray if blank else self._tcolor(key, theme.WHITE))
            if not blank and key == "best" and row.best_flag == "class" and lap_style.best_style == "text":
                p.setPen(QColor(icons.PURPLE_FG))  # melhor da classe: texto roxo, sem pílula
            if not blank and key == "last" and lap_style.last_colors and row.last_flag:
                p.setPen(QColor(icons.PURPLE_FG if row.last_flag == "class" else theme.GREEN))  # roxa = melhor da classe; verde = bateu a própria
            px = NUM_FONT_PX if key in ("best", "last") else NUM2_FONT_PX
            p.setFont(fit_font(p, text, px, c.w - 8, True))  # encolhe só se não couber
            p.drawText(rect, Qt.AlignRight | Qt.AlignVCenter, text)

    # ---- rodapé: meu perfil ------------------------------------------------ #
    def _footer(self, p: QPainter, w: float, y: float, view: StandingsView, opts=None) -> None:
        bg = QColor(theme.PANEL_ALT)
        bg.setAlphaF(0.9)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, y + 2, w, FOOTER_H - 2))
        opts = opts or get_standings_options(self.options)
        x = 12.0
        if opts.show_profile:
            x = self._profile_chips(p, y, view)
        if opts.struct.footer_items:  # itens escolhidos: depois do perfil; o último encosta na direita
            items = baritems.bar_items(opts.struct.footer_items, self.snapshot, view.bar, get_temp_unit(self.options))
            barpaint.draw_bar(p, items, x + (6.0 if opts.show_profile else 0.0), w - 14.0, y + 2, FOOTER_H - 2,
                              self.FOOTER_STYLE)

    def _profile_chips(self, p: QPainter, y: float, view: StandingsView) -> float:
        """Meu perfil (iRating, licença / DR, SR, selo). Devolve onde terminou."""
        x = 12.0
        for chip in view.chips:
            if chip.rank:  # LMU: chip colorido [DR | B2]; o "*" avisa que o valor é manual
                x += icons.rank_chip(p, x, y + 1 + FOOTER_H / 2, chip.rank, chip.value, badges.tier_color(chip.value))
                if chip.label.endswith("*"):
                    p.setPen(QColor(theme.GRAY))
                    p.setFont(make_font(13, True))
                    p.drawText(QRectF(x + 2, y + 2, 12, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter, "*")
                    x += 12
                x += 22
                continue
            p.setPen(QColor(theme.GRAY))
            p.setFont(make_font(13, True))
            p.drawText(QRectF(x, y + 2, 70, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter, chip.label)
            x += 10 + 9 * len(chip.label)
            if chip.badge and icons.contact_badge(p, x + 15, y + 1 + FOOTER_H / 2, chip.badge, self.ctx.badges, 30.0):
                x += 44 + 22  # selo de contato: o ícone no lugar do texto
                continue
            p.setPen(QColor(chip.color if chip.available else theme.GRAY))
            p.setFont(make_font(20 if chip.available else 16, True))
            p.drawText(QRectF(x, y + 2, 110, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter, chip.value)
            x += 14 + 11 * len(chip.value)
            if chip.delta is not None:  # variação projetada de iRating (estimativa)
                good = chip.delta >= 0
                icons.triangle(p, x + 5, y + FOOTER_H / 2 + 1, good, theme.GREEN if good else theme.RED)
                p.setPen(QColor(theme.GREEN if good else theme.RED))
                p.setFont(make_font(18, True))
                p.drawText(QRectF(x + 14, y + 2, 56, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter,
                           f"{abs(chip.delta)}")
                p.setPen(QColor(theme.GRAY))
                p.setFont(make_font(12))
                p.drawText(QRectF(x + 56, y + 2, 44, FOOTER_H - 2), Qt.AlignLeft | Qt.AlignVCenter, "est.")
                x += 100
            x += 22
        return x
