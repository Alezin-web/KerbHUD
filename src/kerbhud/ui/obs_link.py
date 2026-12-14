"""Link de OBS no app: desenha os módulos pedidos pelo OBS em PNG transparente e mostra a janela com os links.

A parte sem Qt (servidor, páginas, quem pediu o quê) fica em `core/obslink.py`."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSpinBox, QVBoxLayout)

from ..core import obslink as OL
from ..core.i18n import get_language, module_title, tr
from ..core.layout import COMPANIONS, MODULES, _pick_screen, layout_screen
from ..core.log import get_logger

OBS_MODULES = [m for m in MODULES if m not in COMPANIONS]


def png_bytes(img) -> bytes:
    """QImage -> PNG (compressão leve: rápido de gerar a 30 quadros por segundo)."""
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG", 95)  # 95 = compressão mínima: bem mais rápido (o arquivo maior não importa dentro do PC)
    buf.close()
    return bytes(data)


class ObsController:
    """Liga/desliga o servidor e, enquanto o OBS estiver olhando, desenha os quadros no ritmo escolhido."""
    BUDGET_S = 0.006  # tempo máximo de desenho por passo (o overlay da tela e o jogo vêm primeiro)

    def __init__(self, manager, settings: dict, save_setting=None) -> None:
        self.manager, self.settings = manager, settings
        self._save = save_setting or (lambda k, v: None)
        self.frames, self.interest = OL.FrameStore(), OL.Interest()
        titles = {m: module_title(m, MODULES[m].title) for m in OBS_MODULES}
        self.server = OL.ObsServer(self.frames, self.interest, OBS_MODULES, titles, lambda: self.opts.fps,
                                   lang_en=get_language() == "en")
        self.error: Optional[str] = None
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="kerbhud-obs-png")
        self._lock = threading.Lock()
        self._busy: set = set()
        self._futures: list = []
        self._last: dict = {}  # módulo -> assinatura do último quadro (dados, tamanho)
        self._last_t: dict = {}
        self._turn = 0
        self._map_t = 0.0
        self._timer = QTimer()
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._render)
        self.apply()

    @property
    def opts(self) -> OL.ObsOpts:
        return OL.get_obs_options(self.settings)

    def set_option(self, key: str, value) -> None:
        self.settings[key] = value
        self._save(key, value)
        self.apply()

    def apply(self) -> None:
        """Aplica as opções: liga/desliga o servidor, troca a porta e o ritmo, e esconde/mostra o overlay na tela."""
        o = self.opts
        self.error = None
        if o.enabled:
            if not self.server.running or self.server.port != o.port:
                self.error = self.server.start(o.port)
                if self.error:
                    get_logger().warning("Link de OBS: não foi possível abrir a porta %s: %s", o.port, self.error)
            self._timer.start(max(10, int(1000 / o.fps)))
        else:
            self.server.stop()
            self._timer.stop()
            self.manager.obs_active = set()
        self.manager.obs_hide_screen = bool(o.enabled and o.hide_screen and self.server.running)
        self.manager._sync_visibility()

    def stop(self) -> None:
        self._timer.stop()
        self.server.stop()
        self._pool.shutdown(wait=False)

    @staticmethod
    def _dpr() -> float:
        """Escala do Windows no monitor principal (1.0 = 100%, 1.25 = 125%...)."""
        try:
            scr = QGuiApplication.primaryScreen()
            v = float(scr.devicePixelRatio()) if scr is not None else 1.0
            return v if 0.5 <= v <= 4.0 else 1.0
        except (TypeError, ValueError, AttributeError):
            return 1.0

    def _render(self) -> None:
        """Um passo do desenho para o OBS. Para não pesar no jogo nem no overlay da tela:
        * só redesenha o módulo que MUDOU (dados novos, animação ou tamanho) — parado, reaproveita o último quadro;
        * respeita o ritmo de cada módulo (os que mudam devagar não são redesenhados 30 vezes por segundo);
        * gasta no máximo ~6 ms por passo (o resto fica para o próximo, em rodízio);
        * a compressão em PNG (a parte cara) roda em outra thread, nunca na do desenho."""
        if not self.server.running:
            return
        m = self.manager
        now = time.monotonic()
        wanted = set(self.interest.active())
        m.obs_active = wanted
        geoms = {mid: m.windows[mid]._geom() for mid in OBS_MODULES if m.obs_wants(mid)}
        dpr = self._dpr()
        if now - self._map_t >= 0.5:  # mapa do /overlay (onde cada módulo fica na tela), em pixels reais
            self._map_t = now
            try:
                from .overlay_manager import current_screens
                screens, primary = current_screens()
                ref = _pick_screen(layout_screen(m.layout), screens, primary) if screens else None
                sw, sh, rects = OL.overlay_rects(geoms, screens, ref)
                rects = {k: tuple(v * dpr for v in r) for k, r in rects.items()}
                self.frames.set_layout(OL.overlay_layout(sw * dpr, sh * dpr, rects))
            except Exception:  # noqa: BLE001  (o mapa é só um extra: nunca derruba o desenho)
                get_logger().debug("Link de OBS: mapa do overlay", exc_info=True)
        order = sorted(wanted)
        if order:  # rodízio: quem ficou sem vez no passo anterior começa este
            k = self._turn % len(order)
            order = order[k:] + order[:k]
            self._turn += 1
        t0 = time.perf_counter()
        for mid in order:
            if mid not in geoms:
                if self._last.get(mid) != "blank":
                    self.frames.put(mid, OL.BLANK_PNG)  # escondido agora (regra "Mostrar quando", garagem...)
                    self._last[mid] = "blank"
                continue
            if time.perf_counter() - t0 > self.BUDGET_S:
                break
            win = m.windows[mid]
            _x, _y, w, h = geoms[mid]
            sig = (id(win.snapshot), w, h, round(dpr, 3))
            moving = bool(win.is_animating or win.fast_anim)
            last_t = self._last_t.get(mid, 0.0)
            hz = win.REPAINT_HZ
            if not moving and sig == self._last.get(mid) and now - last_t < 1.0:
                continue  # nada mudou: o OBS continua com o último quadro
            if hz and not moving and now - last_t < 1.0 / hz:
                continue
            with self._lock:
                if mid in self._busy:
                    continue  # o quadro anterior ainda está sendo comprimido: pula este (não acumula atraso)
                self._busy.add(mid)
            try:
                img = win.render_image(w, h, dpr)
            except Exception:  # noqa: BLE001
                get_logger().warning("Link de OBS: falha ao desenhar %s", mid, exc_info=True)
                with self._lock:
                    self._busy.discard(mid)
                continue
            self._last[mid], self._last_t[mid] = sig, now
            self._futures = [f for f in self._futures if not f.done()]
            self._futures.append(self._pool.submit(self._encode, mid, img))

    def _encode(self, mid: str, img) -> None:
        try:
            self.frames.put(mid, png_bytes(img))
        except Exception:  # noqa: BLE001
            get_logger().warning("Link de OBS: falha ao comprimir %s", mid, exc_info=True)
        finally:
            with self._lock:
                self._busy.discard(mid)

    def flush(self) -> None:
        """Espera as compressões em andamento (testes)."""
        for f in list(self._futures):
            f.result()


class ObsDialog(QDialog):
    """Janela "Link de OBS": liga o servidor, porta, quadros por segundo, "só no OBS" e os links para copiar."""

    def __init__(self, ctrl: ObsController, parent=None) -> None:
        super().__init__(parent)
        self.ctrl = ctrl
        self.setWindowTitle(tr("Link de OBS (Browser Source)"))
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Mostra o overlay no OBS sem capturar a tela: no OBS, adicione uma Fonte → Navegador e cole "
                          "um link abaixo. O fundo já vem transparente. Funciona só neste PC."))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        form = QFormLayout()
        o = ctrl.opts
        self.enabled = QCheckBox(tr("Ligar o Link de OBS"))
        self.enabled.setChecked(o.enabled)
        self.enabled.toggled.connect(lambda v: self._set("obs_enabled", bool(v)))
        form.addRow(self.enabled)
        self.port = QSpinBox()
        self.port.setRange(*OL.PORT_RANGE)
        self.port.setValue(o.port)
        self.port.editingFinished.connect(lambda: self._set("obs_port", int(self.port.value())))
        form.addRow(tr("Porta"), self.port)
        self.fps = QComboBox()
        for f in OL.FPS_CHOICES:
            self.fps.addItem(f"{f}", f)
        self.fps.setCurrentIndex(self.fps.findData(o.fps))
        self.fps.currentIndexChanged.connect(lambda _i: self._set("obs_fps", int(self.fps.currentData())))
        form.addRow(tr("Quadros por segundo"), self.fps)
        self.hide_screen = QCheckBox(tr("Esconder o overlay na minha tela (aparece só no OBS)"))
        self.hide_screen.setChecked(o.hide_screen)
        self.hide_screen.toggled.connect(lambda v: self._set("obs_hide_screen", bool(v)))
        form.addRow(self.hide_screen)
        lay.addLayout(form)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.links = QVBoxLayout()
        self._link_widgets: list = []  # o que foi posto na lista de links (para trocar quando a porta muda)
        self._rows: list = []
        lay.addLayout(self.links)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self._refresh()

    def _set(self, key: str, value) -> None:
        self.ctrl.set_option(key, value)
        self._refresh()

    def _link_row(self, title: str, url: str) -> QHBoxLayout:
        row = QHBoxLayout()
        label = QLabel(title)
        edit = QLineEdit(url)
        edit.setReadOnly(True)
        copy = QPushButton(tr("Copiar"))
        copy.clicked.connect(lambda _c=False, u=url: QGuiApplication.clipboard().setText(u))
        open_b = QPushButton(tr("Abrir"))
        open_b.clicked.connect(lambda _c=False, u=url: QDesktopServices.openUrl(QUrl(u)))
        for wdg, stretch in ((label, 0), (edit, 1), (copy, 0), (open_b, 0)):
            row.addWidget(wdg, stretch)
            self._link_widgets.append(wdg)
        self._rows.append(row)
        return row

    def _refresh(self) -> None:
        for wdg in self._link_widgets:  # limpa os links antigos (a porta pode ter mudado)
            wdg.setParent(None)
            wdg.deleteLater()
        self._link_widgets = []
        for row in self._rows:
            self.links.removeItem(row)
        self._rows = []
        o = self.ctrl.opts
        if not o.enabled:
            self.status.setText(tr("Desligado."))
            return
        if self.ctrl.error:
            self.status.setText(tr("Não foi possível usar a porta {}: escolha outra.").format(o.port) + f"\n{self.ctrl.error}")
            return
        self.status.setText(tr("Ligado. Use o tamanho da sua tela na fonte do overlay inteiro (ex.: 1920 x 1080) e o "
                               "tamanho da janela do módulo nos links de um módulo só."))
        self.links.addLayout(self._link_row(tr("Overlay inteiro"), OL.overlay_url(o.port)))
        for mid in OBS_MODULES:
            if self.ctrl.manager.layout.modules[mid].visible:
                self.links.addLayout(self._link_row(module_title(mid, MODULES[mid].title), OL.module_url(o.port, mid)))
