"""Gerencia as janelas dos módulos, o layout ativo e o modo de edição."""
from __future__ import annotations

from typing import Optional

import copy
import time

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication

from ..core import brands, spotter, visibility, winapi
from ..core.autoprofile import AutoProfileSwitcher, parse_rules
from ..core.log import get_logger
from ..core.paths import config_dir
from ..core.engine import Engine
from ..core.layout import (COMPANIONS, layout_screen, set_layout_screen, MODULES, design_size, hug_size, refit_size, refit_offset, Layout, LayoutStore, ScreenInfo, pick_screen, pixels_to_rect,
                           preset_corrida, rect_to_pixels)
from ..core.model import Snapshot
from .context import ModuleContext
from .modules import create_module


def current_screens() -> tuple[list[ScreenInfo], Optional[str]]:
    screens = []
    for s in QGuiApplication.screens():
        g = s.geometry()
        screens.append(ScreenInfo(s.name(), g.x(), g.y(), g.width(), g.height()))
    primary = QGuiApplication.primaryScreen()
    return screens, (primary.name() if primary else None)


class OverlayManager(QObject):
    def __init__(self, engine: Engine, store: LayoutStore, settings: dict,
                 ctx: Optional[ModuleContext] = None):
        super().__init__()
        self.engine = engine
        self.store = store
        self.settings = settings
        self.ctx = ctx or ModuleContext(settings=settings)
        self.windows = {mid: create_module(mid, self.ctx) for mid in MODULES}
        for mid, w in self.windows.items():
            w.geometry_committed.connect(self._on_geometry)
        self.layout: Layout = preset_corrida()
        self.edit_mode = False
        self.overlay_visible = True
        self.obs_active: set = set()  # módulos que o Link de OBS está desenhando agora (recebem dados mesmo escondidos)
        self.obs_hide_screen = False  # "só no OBS": as janelas não aparecem na tela (só no modo de edição)
        self._last_snap: Optional[Snapshot] = None
        self._auto = AutoProfileSwitcher()  # perfis automáticos (jogo / pista / carro -> layout)
        self._auto_text, self._auto_rules = None, []

        self._tick = QTimer(self)
        self._tick.setTimerType(Qt.PreciseTimer)  # o padrão (grosso) tem erro de vários ms e deixa o ritmo irregular
        self._pending: dict = {}  # módulo -> snapshot que ainda não foi entregue (módulos com REPAINT_HZ)
        self._last_push: dict = {}
        self._tick.timeout.connect(self._on_tick)
        self._tick.start(max(5, int(1000 / max(1, int(settings.get("ui_hz", 30))))))

        self._fast = QTimer(self)  # repintura rápida (~60 Hz) só enquanto algum módulo faz uma animação curta
        self._fast.setTimerType(Qt.PreciseTimer)
        self._fast.timeout.connect(self._on_fast)
        self._fast.start(16)

        self._topmost = QTimer(self)  # reafirma o topo (o jogo pode reorganizar o z-order) sem cobrir a barra de tarefas
        self._topmost.timeout.connect(self._reassert_topmost)
        self._topmost.start(400)
        self._topmost_ticks = 0
        self._shell_lowered = False
        self.external_menu_open = lambda: False  # o app informa se o menu da bandeja está aberto

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(500)
        self._save_timer.timeout.connect(self._flush_save)

    # ---- layouts -------------------------------------------------------- #
    def load_active(self) -> None:
        names = self.store.list_names()
        name = self.store.get_active()
        if name not in names:
            name = names[0] if names else None
        if name is None:
            self.apply_layout(preset_corrida())
            return
        try:
            self.apply_layout(self.store.load(name))
        except (OSError, ValueError):
            self.apply_layout(preset_corrida())

    def apply_layout(self, layout: Layout) -> None:
        self.layout = layout
        screens, primary = current_screens()
        for mid, w in self.windows.items():
            st = layout.modules[mid]
            x, y, wd, ht = rect_to_pixels(st, MODULES[mid], screens, primary)
            w.setGeometry(x, y, wd, ht)
            w.set_opacity(st.opacity)
            w.options = layout.modules[COMPANIONS[mid]].options if mid in COMPANIONS else st.options  # mesmo dict do layout: mudanças são persistidas
            w.set_reference_width(pick_screen(st.screen, screens, primary).w)  # base da escala de texto fixa
            hug = hug_size(mid, w.options, wd, ht)
            if hug is not None:  # moldura colada no desenho (layout salvo com outra proporção)
                w.setGeometry(x, y, int(round(hug[0])), int(round(hug[1])))
            w.fit_min_size()  # monitor de outra proporção: não deixa o conteúdo cortado
            w.set_always_on_top(layout.always_on_top)
        self._sync_visibility()
        self.store.set_active(layout.name)

    def screen_choice(self) -> Optional[str]:
        """Monitor atual das janelas (None = principal do Windows; MIXED = espalhadas)."""
        return layout_screen(self.layout)

    def move_all_to_screen(self, name: Optional[str]) -> None:
        """Escolhe o monitor da overlay: todas as janelas vão para ele mantendo a disposição (frações da tela)."""
        self._capture_all()  # guarda onde cada janela está agora (posições ainda não salvas)
        set_layout_screen(self.layout, name)
        self.apply_layout(self.layout)
        self._flush_save()

    def switch_layout(self, name: str) -> None:
        self._flush_save()
        try:
            self.apply_layout(self.store.load(name))
        except (OSError, ValueError):  # arquivo do layout sumiu ou foi corrompido: fica no layout atual
            get_logger().warning("Não foi possível abrir o layout %r", name, exc_info=True)

    def switch_layout_by_index(self, index: int) -> None:
        names = self.store.list_names()
        if 0 <= index < len(names):
            self.switch_layout(names[index])

    def save_as(self, name: str) -> None:
        self._capture_all()
        self.layout.name = name.strip()
        self.store.save(self.layout)
        self.store.set_active(self.layout.name)

    def reset_default_layouts(self) -> None:
        """Restaura os 4 presets e reaplica o layout ativo."""
        active = self.layout.name
        self.store.reset_defaults()
        names = self.store.list_names()
        self.apply_layout(self.store.load(active if active in names else names[0]))

    def next_layout(self, step: int = 1) -> None:
        """Passa para o próximo (step=1) ou o anterior (step=-1) layout da lista, em círculo."""
        names = self.store.list_names()
        if len(names) < 2:
            return
        cur = names.index(self.layout.name) if self.layout.name in names else -1
        self.switch_layout(names[(cur + step) % len(names)])

    def rename_layout(self, old: str, new: str) -> None:
        self._flush_save()
        if old == self.layout.name:
            self._capture_all()
            self.store.save(self.layout)
        lay = self.store.rename(old, new)
        if old == self.layout.name:
            self.layout.name = lay.name

    def duplicate_layout(self, name: str) -> str:
        """Copia um layout para `nome (2)` e devolve o nome novo (não ativa a cópia)."""
        self._flush_save()
        if name == self.layout.name:
            self._capture_all()
            self.store.save(self.layout)
        new = self.store.unique_name(name)
        self.store.duplicate(name, new)
        return new

    def export_layout(self, name: str, path) -> None:
        self._flush_save()
        if name == self.layout.name:
            self._capture_all()
            self.store.save(self.layout)
        self.store.export_layout(name, path)

    def import_layout(self, path) -> str:
        """Importa um arquivo de layout (valida e nunca sobrescreve) e devolve o nome criado."""
        return self.store.import_layout(path).name

    def set_ui_hz(self, hz: int) -> None:
        self.settings["ui_hz"] = int(hz)
        self._tick.start(max(5, int(1000 / max(1, int(hz)))))

    def delete_layout(self, name: str) -> None:
        self.store.delete(name)
        if name == self.layout.name:
            self.load_active()

    # ---- visibilidade / edição ----------------------------------------- #
    def obs_wants(self, mid: str) -> bool:
        """O módulo apareceria agora (mesmas regras da tela, menos o "só no OBS" e o modo de edição)?"""
        w = self.windows[mid]
        return (self.overlay_visible and self._module_visible(mid)
                and visibility.allowed(self.module_show_mode(mid), self._last_snap)
                and not w.hidden_by_state(self._last_snap))

    def _sync_visibility(self) -> None:
        for mid, w in self.windows.items():
            want = self.overlay_visible and self._module_visible(mid)
            if want and not self.edit_mode:  # em edição tudo aparece, para poder posicionar
                want = visibility.allowed(self.module_show_mode(mid), self._last_snap) and not w.hidden_by_state(self._last_snap)
                want = want and not self.obs_hide_screen
            if want and not w.isVisible():
                w.begin_fade_in()
                w.show()
                w.apply_native_flags()
                w.set_edit_mode(self.edit_mode)
                if self._last_snap:
                    w.update_snapshot(self._last_snap)
            elif want and w.fading_out:
                w.fade_show()  # voltou a valer no meio do fade-out
            elif not want and w.isVisible():
                w.fade_hide()  # some com fade-out; `_on_tick` esconde a janela quando termina

    def _module_visible(self, mid: str) -> bool:
        main = COMPANIONS.get(mid)
        if main is None:
            return self.layout.modules[mid].visible
        # janela de apoio: só existe com o módulo principal ligado e no modo "separados"
        m = self.layout.modules[main]
        return m.visible and spotter.get_mode(m.options) == "separate"

    def module_show_mode(self, mid: str) -> str:
        mid = COMPANIONS.get(mid, mid)
        return visibility.effective_mode(self.settings.get("visibility"),
                                         self.layout.modules[mid].options.get("show_when"))

    def set_global_visibility(self, mode: str) -> None:
        self.settings["visibility"] = visibility.normalize(mode)
        self.ctx.save_setting("visibility", self.settings["visibility"])
        self._sync_visibility()

    def set_module_show_when(self, mid: str, mode: str) -> None:
        self.layout.modules[mid].options["show_when"] = mode
        self._sync_visibility()
        self._schedule_save()

    def set_module_visible(self, mid: str, visible: bool) -> None:
        self.layout.modules[mid].visible = visible
        self._sync_visibility()
        self._schedule_save()

    def toggle_overlay(self) -> None:
        self.overlay_visible = not self.overlay_visible
        self._sync_visibility()

    def set_edit_mode(self, on: bool) -> None:
        self.edit_mode = on
        if on and not self.overlay_visible:
            self.overlay_visible = True
        self._sync_visibility()
        for w in self.windows.values():
            w.set_edit_mode(on)
        if not on:
            self._flush_save()

    def toggle_edit_mode(self) -> None:
        self.set_edit_mode(not self.edit_mode)

    # ---- opções dos módulos --------------------------------------------- #
    def set_option(self, mid: str, key: str, value) -> None:
        old = dict(self.layout.modules[mid].options)
        self.layout.modules[mid].options[key] = value
        self._refit_window(mid, old)
        self.windows[mid].update()
        for comp, main in COMPANIONS.items():
            if main == mid:
                if key == "mode":
                    self._regroup_companion(mid, comp, value)
                if key in ("mode", "bar_w", "gap"):
                    self._refit_spotter(mid, comp)
                self.windows[comp].update()
                self._sync_visibility()  # a janela de apoio liga/desliga conforme o modo
        self._schedule_save()

    def _refit_window(self, mid: str, old_options: dict) -> None:
        """Opção que muda o tamanho do desenho (colunas do Standings, visual do Car Damage/Pneus): a janela expande
        junto, mantendo o texto no mesmo tamanho, em vez de esconder as últimas colunas."""
        try:
            win = self.windows[mid]
            x, y, w, h = win._geom()
            new = refit_size(mid, old_options, self.layout.modules[mid].options, w, h,
                             win.fixed_scale_px() if win.FIXED_SCALE else 1.0)
            if new is not None:
                dx, dy = refit_offset(mid, old_options, self.layout.modules[mid].options, w, h)  # o painel fica onde estava
                win.setGeometry(int(round(x + dx)), int(round(y + dy)), int(round(new[0])), int(round(new[1])))
        except (AttributeError, TypeError, ValueError, KeyError):
            get_logger().warning("Não foi possível reajustar a janela de %s", mid, exc_info=True)

    def _regroup_companion(self, main: str, comp: str, mode: str) -> None:
        """Ao trocar o SPOTTER entre "juntas" e "separadas", reaproveita a posição atual: separando, a janela principal
        fica com o lado esquerdo e a de apoio assume o lado direito; juntando, a principal volta a cobrir as duas."""
        try:
            mx, my, mw, mh = self.windows[main]._geom()
            cx, cy, cw, ch = self.windows[comp]._geom()
            if mode == "separate":
                self.windows[comp].setGeometry(mx + mw - cw, my, cw, mh)
            elif cx > mx:
                self.windows[main].setGeometry(mx, my, cx + cw - mx, mh)
        except (AttributeError, TypeError, ValueError):
            get_logger().warning("Não foi possível reposicionar as janelas do spotter", exc_info=True)

    def _refit_spotter(self, main: str, comp: str) -> None:
        """A moldura abraça as cápsulas: depois de mudar modo, largura ou distância, a janela ganha a largura do novo
        desenho na escala atual (a altura não muda); a esquerda da principal e a borda direita da de apoio ficam."""
        try:
            opts = self.layout.modules[main].options
            mx, my, mw, mh = self.windows[main]._geom()
            s = mh / design_size(main, opts)[1]
            if spotter.get_mode(opts) == "separate":
                cx, cy, cw, ch = self.windows[comp]._geom()
                right = cx + cw if self.windows[comp].isVisible() else mx + mw
                nw = max(MODULES[main].min_w, round(design_size(comp, opts)[0] * s))
                self.windows[main].setGeometry(mx, my, nw, mh)
                self.windows[comp].setGeometry(right - nw, my, nw, mh)
            else:
                nw = max(MODULES[main].min_w, round(design_size(main, opts)[0] * s))
                self.windows[main].setGeometry(mx, my, nw, mh)
            self._capture(main)
            self._capture(comp)
        except (AttributeError, TypeError, ValueError, ZeroDivisionError):
            get_logger().warning("Não foi possível reajustar as janelas do spotter", exc_info=True)

    def set_column(self, mid: str, key: str, on: bool) -> None:
        """Liga/desliga uma coluna (módulo Standings)."""
        opts = self.layout.modules[mid].options
        old = copy.deepcopy(opts)
        cols = opts.get("columns")
        if not isinstance(cols, dict):
            cols = opts["columns"] = {}
        cols[key] = bool(on)
        self._refit_window(mid, old)  # a janela alarga (ou estreita) junto: a coluna nova não fica por cima das outras
        self.windows[mid].update()
        self._schedule_save()

    def set_channel(self, channel: str, on: bool) -> None:
        opts = self.layout.modules["telemetry"].options
        channels = opts.get("channels")
        if not isinstance(channels, dict):
            channels = opts["channels"] = {}
        channels[channel] = bool(on)
        self.windows["telemetry"].update()
        self._schedule_save()

    def set_units(self, units: str) -> None:
        units = "mph" if units == "mph" else "kmh"
        self.settings["units"] = units
        self.ctx.save_setting("units", units)
        for w in self.windows.values():
            w.update()

    # ---- persistência --------------------------------------------------- #
    def _capture(self, mid: str) -> None:
        w = self.windows[mid]
        g = w.geometry()
        screens, _ = current_screens()
        rect, screen = pixels_to_rect((g.x(), g.y(), g.width(), g.height()), screens)
        st = self.layout.modules[mid]
        st.rect, st.screen, st.opacity = rect, screen, w.opacity

    def _capture_all(self) -> None:
        for mid in self.windows:
            self._capture(mid)

    def _on_geometry(self, mid: str) -> None:
        self._capture(mid)
        self._schedule_save()

    def _schedule_save(self) -> None:
        self._save_timer.start()

    def _flush_save(self) -> None:
        self._save_timer.stop()
        try:
            self.store.save(self.layout)
        except OSError:
            pass  # falha de disco não pode derrubar o overlay

    # ---- dados ---------------------------------------------------------- #
    @staticmethod
    def _vis_key(snap: Optional[Snapshot]):
        """O que decide a visibilidade por regra (se isto muda, os módulos precisam ser reavaliados)."""
        if snap is None:
            return None
        me = snap.player()
        return (snap.connected, snap.in_garage, snap.driving, me is not None, snap.is_demo,
                me.status if me is not None else None,  # entrou/saiu do pit lane (Limitador de pit)
                bool(snap.inputs and snap.inputs.pit_limiter))

    def _auto_profile(self, snap: Optional[Snapshot]) -> None:
        """Perfis automáticos: troca o layout quando o contexto (jogo + pista + carro) muda e fica estável."""
        text = self.settings.get("auto_profiles") or ""
        if text != self._auto_text:
            self._auto_text, self._auto_rules = text, parse_rules(text)
        name = self._auto.update(snap, self._auto_rules, bool(self.settings.get("auto_profiles_enabled", False)),
                                 self.layout.name, set(self.store.list_names()), time.monotonic())
        if name:
            get_logger().info("Perfil automático: layout %r", name)
            self.switch_layout(name)

    def _on_tick(self) -> None:
        snap = self.engine.latest()
        if snap is not self._last_snap:
            before = self._vis_key(self._last_snap)
            self._last_snap = snap
            self._auto_profile(snap)
            if self._vis_key(snap) != before:
                self._sync_visibility()  # entrou/saiu da pista, da garagem ou dos menus: "só pista"/"só garagem" aparecem/somem
            for mid, w in self.windows.items():
                if w.isVisible() or mid in self.obs_active:
                    self._pending[mid] = snap
        now = time.monotonic()
        for mid in list(self._pending):
            w = self.windows[mid]
            if not w.isVisible() and mid not in self.obs_active:
                del self._pending[mid]
                continue
            hz = w.REPAINT_HZ
            if hz and now - self._last_push.get(mid, 0.0) < 1.0 / hz:
                continue  # ainda não é a vez deste módulo; o último snapshot fica guardado e é entregue depois
            self._last_push[mid] = now
            w.update_snapshot(self._pending.pop(mid))
        # animações de ultrapassagem continuam mesmo sem snapshot novo (jogo pausado, por exemplo)
        for w in self.windows.values():
            if w.isVisible() and (w.is_animating or w.fading):
                w.update()
            if w.fading_out and w.isVisible() and w.faded_out:
                w.hide()  # fade-out terminou

    def _on_fast(self) -> None:
        for w in self.windows.values():
            if w.fast_anim and w.isVisible():
                w.update()

    def zoom_module(self, mid: str, factor: float) -> None:
        """Aumenta/diminui o texto do módulo (a janela acompanha na mesma proporção) e salva no layout."""
        self.windows[mid].zoom(factor)
        self._on_geometry(mid)

    def reload_flags(self) -> None:
        """Relê as bandeiras da pasta (depois de baixá-las) e redesenha os módulos."""
        if self.ctx.flags is not None:
            self.ctx.flags.clear()
        for w in self.windows.values():
            w.update()

    def reload_logos(self) -> None:
        """Relê os logotipos da pasta (depois de baixá-los) e redesenha os módulos."""
        brands.load_overrides_file(config_dir() / "brand_overrides.json")  # regras de marca do usuário
        if self.ctx.logos is not None:
            self.ctx.logos.clear()
        for w in self.windows.values():
            w.update()

    def _reassert_topmost(self) -> None:
        """Mantém o overlay no topo, EXCETO enquanto a pessoa usa a barra de tarefas, a bandeja, um menu ou o Iniciar:
        aí ele sai do topo (fica por baixo deles) e volta sozinho quando o foco retorna ao jogo."""
        busy = winapi.shell_has_focus() or bool(self.external_menu_open())
        if busy:
            if not self._shell_lowered:
                self._shell_lowered = True
                for w in self.windows.values():
                    w.lower_below_shell()
            return
        self._topmost_ticks += 1
        if self._shell_lowered or self._topmost_ticks % 5 == 0:  # volta na hora; no resto, a cada ~2 s
            self._shell_lowered = False
            for w in self.windows.values():
                w.reassert_topmost()

    def set_always_on_top(self, on: bool) -> None:
        self.layout.always_on_top = on
        for w in self.windows.values():
            w.set_always_on_top(on)
        self._schedule_save()

    def shutdown(self) -> None:
        self._flush_save()
        for w in self.windows.values():
            w.hide()
