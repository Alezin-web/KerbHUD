"""Janela base de um módulo do overlay (PySide6, QPainter).

Cada módulo é UMA janela própria: sem borda, fundo translúcido, sempre no topo,
sem roubar foco e, fora do modo de edição, transparente a cliques (o mouse
atravessa o overlay e vai para o simulador).

O conteúdo é desenhado numa grade de projeto (`spec.design_w x design_h`) e
escalado uniformemente para o tamanho real da janela; por isso redimensionar o
módulo nunca deforma o desenho.
"""
from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ..core import winapi
from ..core.layout import GRID, ModuleSpec, compute_drag, design_size, hit_test, scale_about_topleft
from ..core.model import Snapshot
from ..core.textfmt import fit_font_px
from . import theme
from .context import ModuleContext

_CURSORS = {
    "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor, "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
    "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor, "bl": Qt.SizeBDiagCursor,
    "lt": Qt.SizeFDiagCursor, "rb": Qt.SizeFDiagCursor, "rt": Qt.SizeBDiagCursor, "lb": Qt.SizeBDiagCursor,
}


_FONT_CACHE: dict = {}
_FIT_CACHE: dict = {}
_CACHE_LIMIT = 4000
VIS_FADE_S = 0.30  # duração do fade ao aparecer/sumir


def clear_font_caches() -> None:
    """Esvazia os caches de fonte e de ajuste de tamanho (os testes usam isso entre cenários)."""
    _FONT_CACHE.clear()
    _FIT_CACHE.clear()


_FAMILY = [""]  # fonte escolhida pelo usuário para o módulo que está sendo desenhado ("" = padrão do KerbHUD)


def set_font_family(name: str) -> None:
    _FAMILY[0] = name or ""


def make_font(px: float, bold: bool = False, semibold: bool = False) -> QFont:
    """Fonte esportiva (Bahnschrift). `semibold` = peso intermediário. Objetos são reaproveitados:
    criar um QFont a cada texto, 30 vezes por segundo, é desperdício."""
    key = (px, bold, semibold, _FAMILY[0])
    f = _FONT_CACHE.get(key)
    if f is None:
        f = QFont()
        f.setFamilies([_FAMILY[0]] + theme.FONT_FAMILIES if _FAMILY[0] else theme.FONT_FAMILIES)
        f.setPixelSize(max(1, int(px)))
        if bold:
            f.setBold(True)
        elif semibold:
            f.setWeight(QFont.DemiBold)
        if len(_FONT_CACHE) >= _CACHE_LIMIT:
            _FONT_CACHE.clear()
        _FONT_CACHE[key] = f
    return f


def fit_font(p: QPainter, text: str, max_px: float, avail: float, bold: bool = True,
             min_px: float = 11.0) -> QFont:
    """Fonte do maior tamanho (até `max_px`) em que `text` cabe em `avail` unidades de desenho.

    Usada nos nomes e nos números: eles aparecem inteiros e a fonte encolhe se for preciso. O
    resultado é guardado por (texto, tamanho, espaço): o texto de um piloto raramente muda.
    """
    key = (text, max_px, avail, bold, min_px, _FAMILY[0])
    px = _FIT_CACHE.get(key)
    if px is None:
        def measure(candidate: float) -> float:
            p.setFont(make_font(candidate, bold))
            return float(p.fontMetrics().horizontalAdvance(text))

        px = fit_font_px(max_px, avail, measure, min_px)
        if len(_FIT_CACHE) >= _CACHE_LIMIT:
            _FIT_CACHE.clear()
        _FIT_CACHE[key] = px
    return make_font(px, bold)


class ModuleWindow(QWidget):
    #: raio dos cantos em unidades de projeto (escala junto com o módulo)
    CORNER = 6.0
    #: True = desenho ancorado no canto superior esquerdo (módulos de altura variável)
    ANCHOR_TOPLEFT = False
    #: True enquanto o módulo tem uma animação em curso (o gerenciador pede novo desenho)
    is_animating = False
    fast_anim = False  # animação curta que pede repintura a ~60 Hz (entrada/saída de avisos)
    #: True = TEXTO DE TAMANHO FIXO: a janela só define a área visível (mais/menos linhas e colunas); o
    #: tamanho do texto vem de `options["scale"]` e só muda arrastando o quadrado vermelho (modo de edição) / menu "Tamanho do texto".
    FIXED_SCALE = False
    #: True = o módulo respeita `options["font"]` (nome de uma fonte instalada)
    USES_FONT_OPTION = False
    PROPORTIONAL = False  # True = arrastar a borda/canto muda o tamanho mantendo a proporção (a moldura vermelha não "estica")
    PANEL_BG = True  # False = sem quadro de fundo (só o conteúdo, como o Track Map)
    SCALE_PX_MIN, SCALE_PX_MAX = 0.35, 3.0  # limites de px reais por unidade de desenho

    #: emitido ao soltar o mouse após mover/redimensionar/alterar opacidade
    geometry_committed = Signal(str)

    def __init__(self, spec: ModuleSpec, ctx: Optional[ModuleContext] = None):
        flags = (Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                 | Qt.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.spec = spec
        self.module_id = spec.id
        self.ctx = ctx or ModuleContext()
        #: opções do módulo no layout ativo (mesmo dict do Layout: alterar persiste)
        self.options: dict = {}
        self.snapshot: Optional[Snapshot] = None
        self._edit = False
        self._always_on_top = True
        self._ref_width = 1920.0  # largura (px) do monitor de referência da escala de texto
        self._fade = 1.0  # fator de aparecimento (fade-in) do quadro atual
        self._vf = 1.0  # fade de aparecer/sumir (modo "só na pista" etc.): 0 = invisível, 1 = inteiro
        self._vf_target = 1.0
        self._vf_t = 0.0
        self._opacity = 1.0
        self._drag_mode: Optional[str] = None
        self._drag_origin = None
        self._drag_start = (0, 0, 0, 0)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setMouseTracking(True)
        self.setWindowTitle(f"KerbHUD - {spec.title}")
        self.resize(spec.design_w, spec.design_h)

    # ---- API para o gerenciador ---------------------------------------- #
    REPAINT_HZ: Optional[int] = None  # None = redesenha a cada quadro da tela; números baixos poupam CPU em módulos que mudam devagar

    def update_snapshot(self, snap: Snapshot) -> None:
        self.snapshot = snap
        if self.isVisible():
            self.update()

    # ---- fade de aparecer / sumir ----------------------------------------- #
    def begin_fade_in(self) -> None:
        """Chamar ao mostrar uma janela que estava escondida: começa transparente e aparece aos poucos."""
        self._vf, self._vf_target, self._vf_t = 0.0, 1.0, time.monotonic()

    def fade_show(self) -> None:
        """Voltar a aparecer no meio de um fade-out: continua de onde estava."""
        if self._vf_target != 1.0:
            self._vf_target, self._vf_t = 1.0, time.monotonic()
            self.update()

    def fade_hide(self) -> None:
        """Some com fade-out; a janela só é escondida de verdade quando o fade termina."""
        if self._vf_target == 0.0:
            return
        self._vf_target = 0.0
        self._vf_t = time.monotonic()
        self.update()

    @property
    def fading(self) -> bool:
        return self._vf != self._vf_target

    @property
    def faded_out(self) -> bool:
        return self._vf_target == 0.0 and self._vf <= 0.0

    @property
    def fading_out(self) -> bool:
        return self._vf_target == 0.0

    def _step_vis(self) -> float:
        now = time.monotonic()
        dt = max(0.0, min(now - self._vf_t, 0.25))
        self._vf_t = now
        step = dt / VIS_FADE_S
        if self._vf < self._vf_target:
            self._vf = min(self._vf_target, self._vf + step)
        elif self._vf > self._vf_target:
            self._vf = max(self._vf_target, self._vf - step)
        return self._vf

    def set_opacity(self, value: float) -> None:
        self._opacity = min(max(value, 0.1), 1.0)
        self.update()

    @property
    def opacity(self) -> float:
        """Transparência escolhida pelo usuário (é a que fica salva no layout)."""
        return self._opacity

    @property
    def effective_opacity(self) -> float:
        """Transparência do usuário vezes o fade-in em curso: use esta ao desenhar."""
        return self._opacity * self._fade

    def frame_alpha(self, w: float, h: float) -> float:
        """Fator 0..1 aplicado a TODO o desenho do quadro (fade-in). Módulos com fade sobrescrevem."""
        return 1.0

    def set_edit_mode(self, on: bool) -> None:
        self._edit = on
        self._drag_mode = None
        self.unsetCursor()
        self._apply_click_through()
        self.update()

    def apply_native_flags(self) -> None:
        """Chamar depois de show(): o HWND só existe a partir daí."""
        hwnd = int(self.winId())
        winapi.set_no_activate(hwnd)
        winapi.set_topmost(hwnd, self._always_on_top)
        self._apply_click_through()

    def set_always_on_top(self, on: bool) -> None:
        self._always_on_top = on
        if self.isVisible():
            winapi.set_topmost(int(self.winId()), on)

    def lower_below_shell(self) -> None:
        """Sai do "sempre no topo" por um momento (barra de tarefas/bandeja em uso); `reassert_topmost` volta."""
        if self.isVisible():
            winapi.set_topmost(int(self.winId()), False)

    def reassert_topmost(self) -> None:
        if self.isVisible() and self._always_on_top:
            winapi.set_topmost(int(self.winId()), True)

    def _apply_click_through(self) -> None:
        through = not self._edit
        if winapi.IS_WIN:
            winapi.set_click_through(int(self.winId()), through)
        # Fallback para outros SOs (desenvolvimento): ignora eventos do mouse.
        self.setAttribute(Qt.WA_TransparentForMouseEvents, through)

    # ---- desenho -------------------------------------------------------- #
    def design_size(self) -> tuple[float, float]:
        """Tamanho de projeto atual (pode depender das opções do módulo)."""
        return design_size(self.module_id, self.options)

    # ---- escala de texto fixa ----------------------------------------------- #
    def set_reference_width(self, px: float) -> None:
        """Largura do monitor em que o módulo está: a escala é guardada como fração dela (independe de resolução)."""
        self._ref_width = float(px) if px and px > 0 else 1920.0

    def fixed_scale_px(self) -> float:
        """Pixels reais por unidade de desenho. Sem `options["scale"]` (módulo criado fora de um layout),
        cai no comportamento antigo: ajustar o conteúdo à janela."""
        k = self.options.get("scale")
        if isinstance(k, (int, float)) and k > 0:
            return min(max(k * self._ref_width, self.SCALE_PX_MIN), self.SCALE_PX_MAX)
        dw, dh = self.design_size()
        return max(min(self.width() / dw, self.height() / dh), 0.01)

    def min_design(self) -> tuple[float, float]:
        """Tamanho mínimo (unidades de desenho) que o conteúdo precisa para não ficar cortado; (0, 0) = sem mínimo."""
        return 0.0, 0.0

    def fit_min_size(self) -> None:
        """Cresce a janela até caber o conteúdo na escala de texto atual. A escala é fração da LARGURA do monitor e a
        altura da janela é fração da ALTURA: em monitores de outra proporção (16:10, ultrawide...) a janela ficava baixa
        demais e o conteúdo, cortado embaixo."""
        mw, mh = self.min_design()
        if not (self.FIXED_SCALE and mw and mh):
            return
        s = self.fixed_scale_px()
        need_w, need_h = int(mw * s + 0.999), int(mh * s + 0.999)
        x, y, w, h = self._geom()
        if w < need_w or h < need_h:
            self.setGeometry(x, y, max(w, need_w), max(h, need_h))

    def layout_size(self, avail_w: float, avail_h: float) -> tuple[float, float]:
        """Área (em unidades de desenho) que o conteúdo realmente usa dentro da área disponível; o painel de
        fundo cobre só isso. Módulos de escala fixa sobrescrevem."""
        return avail_w, avail_h

    def zoom(self, factor: float) -> None:
        """Aumenta/diminui o conteúdo. Em módulos de escala fixa muda o tamanho do TEXTO (e a janela acompanha
        na mesma proporção, para o que aparece continuar igual); nos demais, escala a janela mantendo a proporção."""
        f = factor
        if self.FIXED_SCALE:
            cur = self.fixed_scale_px()
            new = min(max(cur * factor, self.SCALE_PX_MIN), self.SCALE_PX_MAX)
            f = new / cur
            self.options["scale"] = new / self._ref_width
        x, y, w, h = scale_about_topleft(self._geom(), f, (self.spec.min_w, self.spec.min_h))
        self.setGeometry(x, y, w, h)
        self.update()

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        """Subclasses desenham aqui, em coordenadas de projeto (0..w, 0..h)."""

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        w, h = self.width(), self.height()
        self._fade = self.frame_alpha(w, h) * self._step_vis()
        self.render_to(p, w, h)
        p.end()

    def render_image(self, w: int, h: int, dpr: float = 1.0):
        """Desenha o módulo numa imagem transparente (Link de OBS): o mesmo desenho da tela, sem a moldura do modo de
        edição e sem o fade de aparecer/sumir da janela (a visibilidade no OBS é decidida antes). `dpr` = escala do
        Windows (125%, 150%...): a imagem sai em pixels reais, nítida no OBS."""
        img = QImage(max(1, int(round(w * dpr))), max(1, int(round(h * dpr))), QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.transparent)
        p = QPainter(img)
        keep_fade, keep_edit = self._fade, self._edit
        try:
            self._fade, self._edit = self.frame_alpha(w, h), False
            self.render_to(p, float(w), float(h))
        finally:
            self._fade, self._edit = keep_fade, keep_edit
            p.end()
        return img

    def render_to(self, p: QPainter, w: float, h: float) -> None:
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)  # logos reduzidas com suavização
        p.setOpacity(self.effective_opacity)
        if self.FIXED_SCALE:
            self._paint_fixed(p, w, h)
            return
        dw, dh = self.design_size()
        s = min(w / dw, h / dh)
        radius = self.CORNER * s

        # O painel de fundo abraça a área de projeto (e não a janela inteira): se a
        # janela tiver outra proporção, sobra margem transparente em vez de um painel gordo.
        ox, oy = (0.0, 0.0) if self.ANCHOR_TOPLEFT else ((w - dw * s) / 2, (h - dh * s) / 2)
        uw, uh = self.layout_size(dw, dh)  # área realmente usada (o painel não cobre linhas que não existem)
        px0, py0, pw, ph = self.panel_rect(dw, dh) or (0.0, 0.0, uw, uh)
        bg = QColor(theme.PANEL)
        bg.setAlphaF(self.panel_alpha())
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        if self.PANEL_BG and uw > 0 and uh > 0:
            p.drawRoundedRect(QRectF(ox + px0 * s + 0.5, oy + py0 * s + 0.5, pw * s - 1, ph * s - 1), radius, radius)

        p.save()
        p.translate(ox, oy)
        p.scale(s, s)
        p.setClipRect(QRectF(0, 0, dw, dh))
        self.paint_content(p, dw, dh)
        p.restore()

        if self._edit:
            self._paint_edit_chrome(p, w, h, radius)

    def panel_alpha(self) -> float:
        """Opacidade do fundo do painel (0..1). Módulos com a opção "Opacidade do fundo" sobrescrevem."""
        return theme.PANEL_BG_ALPHA

    def hidden_by_state(self, snap) -> bool:
        """True = o próprio módulo pede para sumir agora (ex.: Clima e Vento desligado na garagem/replay)."""
        return False

    def panel_rect(self, aw: float, ah: float) -> Optional[tuple]:
        """Retângulo (x, y, largura, altura), em unidades de desenho, que o painel de fundo cobre quando não é a área
        toda de `layout_size` (ex.: Relative com as faixas do aviso na margem). None (padrão) = a área de `layout_size`."""
        return None

    def panel_segments(self, aw: float, ah: float) -> Optional[list]:
        """Módulos de escala fixa podem ter um painel com larguras diferentes por trecho: lista de (y0, y1, largura) em
        unidades de desenho, de cima para baixo. None (padrão) = um retângulo só."""
        return None

    @staticmethod
    def _stepped_panel(segs: list, uw: float, uh: float, s: float, radius: float) -> QPainterPath:
        """União (sem sobreposição de transparência) de um corpo estreito de altura toda com faixas mais largas."""
        narrow = min(wd for _y0, _y1, wd in segs) * s
        path = QPainterPath()
        path.setFillRule(Qt.WindingFill)
        path.addRoundedRect(QRectF(0.5, 0.5, narrow - 1, uh * s - 1), radius, radius)
        x0 = max(0.5, narrow - 2 * radius)
        for y0, y1, wd in segs:
            if wd * s > narrow + 0.5:
                path.addRoundedRect(QRectF(x0, y0 * s + 0.5, wd * s - x0 - 0.5, (y1 - y0) * s - 1), radius, radius)
        return path

    def _paint_fixed(self, p: QPainter, w: float, h: float) -> None:
        """Módulos de escala fixa: o texto tem tamanho constante e a janela define a área visível."""
        s = self.fixed_scale_px()
        mw, mh = self.min_design()
        if mw and mh:  # janela menor que o conteúdo: reduz o texto em vez de cortar
            s = max(min(s, w / mw, h / mh), 0.01)
        aw, ah = w / s, h / s  # área disponível em unidades de desenho
        uw, uh = self.layout_size(aw, ah)
        radius = self.CORNER * s
        if uw <= 0 or uh <= 0:  # módulo sem nada para mostrar agora: não desenha nada (só a moldura no modo de edição)
            if self._edit:
                self._paint_edit_chrome(p, w, h, radius)
            return
        bg = QColor(theme.PANEL)
        bg.setAlphaF(self.panel_alpha())
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        segs = self.panel_segments(aw, ah)
        if segs:  # painel "em degraus": trechos mais estreitos que o resto (ex.: classe sem NRG no Standings)
            p.drawPath(self._stepped_panel(segs, uw, uh, s, radius))
        else:
            p.drawRoundedRect(QRectF(0.5, 0.5, uw * s - 1, uh * s - 1), radius, radius)  # só a área usada
        p.save()
        p.scale(s, s)
        p.setClipRect(QRectF(0, 0, aw, ah))
        if self.USES_FONT_OPTION:
            font = self.options.get("font")
            set_font_family(font if isinstance(font, str) else "")
        try:
            self.paint_content(p, aw, ah)
        finally:
            set_font_family("")  # o próximo módulo volta para a fonte padrão
        p.restore()
        if self._edit:
            self._paint_edit_chrome(p, w, h, radius)

    def chrome_rect(self, w: Optional[float] = None, h: Optional[float] = None) -> tuple[float, float, float, float]:
        """Onde o módulo está DESENHADO dentro da janela (px): é ali que fica o quadrado vermelho do modo de edição e
        de onde se puxa para mudar a escala. A janela pode ser maior (margem transparente), então o quadrado segue o
        painel, não a janela. Sem nada desenhado: a janela toda."""
        w = float(self.width() if w is None else w)
        h = float(self.height() if h is None else h)
        try:
            if self.FIXED_SCALE:
                s = self.fixed_scale_px()
                mw, mh = self.min_design()
                if mw and mh:
                    s = max(min(s, w / mw, h / mh), 0.01)
                uw, uh = self.layout_size(w / s, h / s)
                x0, y0, x1, y1 = 0.0, 0.0, uw * s, uh * s
            else:
                dw, dh = self.design_size()
                s = min(w / dw, h / dh)
                ox, oy = (0.0, 0.0) if self.ANCHOR_TOPLEFT else ((w - dw * s) / 2, (h - dh * s) / 2)
                uw, uh = self.layout_size(dw, dh)
                px0, py0, pw, ph = self.panel_rect(dw, dh) or (0.0, 0.0, uw, uh)
                x0, y0 = ox + min(0.0, px0) * s, oy + min(0.0, py0) * s
                x1, y1 = ox + max(uw, px0 + pw) * s, oy + max(uh, py0 + ph) * s
            x0, y0 = max(0.0, x0), max(0.0, y0)
            x1, y1 = min(w, x1), min(h, y1)
            if x1 - x0 < 24 or y1 - y0 < 16:
                return 0.0, 0.0, w, h
            return x0, y0, x1 - x0, y1 - y0
        except (TypeError, ValueError, ZeroDivisionError, AttributeError):
            return 0.0, 0.0, w, h

    def _paint_edit_chrome(self, p: QPainter, w: int, h: int, radius: float = 6.0) -> None:
        x, y, cw, ch = self.chrome_rect(w, h)
        pen = QPen(QColor(theme.RED), 1.5, Qt.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(x + 1, y + 1, cw - 2, ch - 2), radius, radius)
        # etiqueta com nome e tamanho (do que aparece, não da janela)
        label = f"{self.spec.title}  {int(round(cw))}x{int(round(ch))}  op {int(self._opacity * 100)}%"
        p.setFont(make_font(11, True))
        fm = p.fontMetrics()
        tw = float(fm.horizontalAdvance(label)) + 12
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRoundedRect(QRectF(x, y, min(tw, cw), 18), 4, 4)
        p.setPen(QColor(theme.WHITE))
        p.drawText(QPointF(x + 6, y + 13), label)
        # cantos de redimensionamento (nos cantos do quadrado, não da janela)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        for hx, hy in ((x + cw - 8, y), (x, y + ch - 8), (x + cw - 8, y + ch - 8)):
            p.drawRect(QRectF(hx, hy, 8, 8))

    # ---- mouse (apenas no modo de edição) ------------------------------ #
    def _geom(self) -> tuple[int, int, int, int]:
        g = self.geometry()
        return g.x(), g.y(), g.width(), g.height()

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if not self._edit or e.button() != Qt.LeftButton:
            return
        pos = e.position().toPoint()
        self._drag_mode = self._hit(pos.x(), pos.y())
        self._drag_origin = e.globalPosition().toPoint()
        self._drag_start = self._geom()
        self._drag_chrome = self.chrome_rect()
        self._drag_scale = self.fixed_scale_px() if self.FIXED_SCALE else None

    def _hit(self, px: float, py: float) -> str:
        """Borda/canto do QUADRADO VERMELHO (o painel); clicar fora dele, na margem transparente, só move."""
        x, y, cw, ch = self.chrome_rect()
        m = 10
        if not (x - m <= px <= x + cw + m and y - m <= py <= y + ch + m):
            return "move"
        return hit_test(int(px - x), int(py - y), int(cw), int(ch))

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if not self._edit:
            return
        if self._drag_mode is None:
            mode = self._hit(e.position().toPoint().x(), e.position().toPoint().y())
            if mode == "move":
                self.setCursor(Qt.SizeAllCursor)
            else:
                self.setCursor(_CURSORS.get(mode, Qt.ArrowCursor))
            return
        d = e.globalPosition().toPoint() - self._drag_origin
        if self.FIXED_SCALE and self._drag_mode != "move" and self._drag_scale:
            self._scale_by_drag(d.x(), d.y())  # borda ou canto do quadrado vermelho = muda a escala (texto + janela)
            return
        if self._drag_mode != "move":  # todos: a escala muda mantendo a proporção do desenho (sem esticar a janela)
            self._resize_proportional(d.x(), d.y())
            return
        grid = None if (e.modifiers() & Qt.AltModifier) else GRID
        x, y, w, h = compute_drag(self._drag_mode, self._drag_start, d.x(), d.y(),
                                  (self.spec.min_w, self.spec.min_h), grid)
        self.setGeometry(x, y, w, h)

    def _drag_factor(self, dx: int, dy: int) -> float:
        """Quanto o quadrado vermelho cresceu: a borda puxada manda (borda esquerda/direita e cantos seguem a
        largura; de cima/baixo, a altura)."""
        _x, _y, cw, ch = getattr(self, "_drag_chrome", None) or (0, 0, self._drag_start[2], self._drag_start[3])
        mode = self._drag_mode
        if "l" in mode or "r" in mode:
            f = (cw + (dx if "r" in mode else -dx)) / max(cw, 1)
        else:
            f = (ch + (dy if "b" in mode else -dy)) / max(ch, 1)
        return max(f, 0.05)

    def _anchored(self, f: float, nw: float, nh: float, inner: tuple) -> tuple[int, int, int, int]:
        """Nova geometria com o lado OPOSTO do quadrado vermelho parado no mesmo lugar da tela."""
        x, y, _w, _h = self._drag_start
        cx, cy, cw, ch = getattr(self, "_drag_chrome", None) or (0, 0, _w, _h)
        ix, iy = inner  # onde o quadrado fica dentro da nova janela
        mode = self._drag_mode
        fx = x + cx + cw if "l" in mode else x + cx  # ponto da tela que não se mexe
        fy = y + cy + ch if "t" in mode else y + cy
        nx = fx - (ix + cw * f) if "l" in mode else fx - ix
        ny = fy - (iy + ch * f) if "t" in mode else fy - iy
        return int(round(nx)), int(round(ny)), int(round(nw)), int(round(nh))

    def _resize_proportional(self, dx: int, dy: int) -> None:
        """Borda ou canto: o módulo cresce/encolhe mantendo a proporção do DESENHO e o lado oposto fica parado. A
        janela passa a ter exatamente o formato do desenho, então o quadrado vermelho fica colado no módulo."""
        x, y, w, h = self._drag_start
        f = self._drag_factor(dx, dy)
        try:
            dw, dh = self.design_size()
            s0 = min(w / dw, h / dh)
        except (TypeError, ValueError, ZeroDivisionError):
            dw, dh, s0 = w, h, 1.0
        f = max(f, self.spec.min_w / max(dw * s0, 1), self.spec.min_h / max(dh * s0, 1))
        nw, nh = dw * s0 * f, dh * s0 * f
        # dentro da janela nova (no formato do desenho) o quadrado começa onde o painel começa, já escalado
        cx, cy, _cw, _ch = getattr(self, "_drag_chrome", None) or (0, 0, w, h)
        ox, oy = (0.0, 0.0) if self.ANCHOR_TOPLEFT else ((w - dw * s0) / 2, (h - dh * s0) / 2)
        inner = ((cx - ox) * f, (cy - oy) * f)
        self.setGeometry(*self._anchored(f, nw, nh, inner))
        self.update()

    def _scale_by_drag(self, dx: int, dy: int) -> None:
        """Arrastar uma borda ou um canto muda a escala mantendo a proporção; o lado oposto fica parado.
        Borda direita/esquerda e cantos seguem a largura; borda de cima/baixo segue a altura."""
        x, y, w, h = self._drag_start
        f = self._drag_factor(dx, dy)  # puxar para fora aumenta
        new = min(max(self._drag_scale * f, self.SCALE_PX_MIN), self.SCALE_PX_MAX)
        f = new / self._drag_scale
        nw, nh = max(w * f, self.spec.min_w), max(h * f, self.spec.min_h)
        cx, cy, _cw, _ch = getattr(self, "_drag_chrome", None) or (0, 0, w, h)
        self.options["scale"] = new / self._ref_width
        self.setGeometry(*self._anchored(f, nw, nh, (cx * f, cy * f)))
        self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if self._edit and self._drag_mode is not None and e.button() == Qt.LeftButton:
            self._drag_mode = None
            self.geometry_committed.emit(self.module_id)

    def wheelEvent(self, e) -> None:  # noqa: N802
        """Só Ctrl + roda (transparência). A escala NÃO muda mais pela roda: arraste o quadrado vermelho (borda ou canto)."""
        if not self._edit:
            return
        steps = e.angleDelta().y() / 120.0
        if steps == 0 or not (e.modifiers() & Qt.ControlModifier):
            return
        self.set_opacity(self._opacity + 0.05 * steps)
        self.geometry_committed.emit(self.module_id)
