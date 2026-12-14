"""Módulo NOTAS DE PISTA e a janela para escrever as notas de cada curva (salvas por circuito).

O módulo mostra a nota da próxima curva quando o carro se aproxima (com a distância até o ápice e uma barra que enche
até a curva), a da curva seguinte em menor e a nota geral do circuito. As curvas vêm do traçado gravado pelo Track Map."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QScrollArea,
                               QVBoxLayout, QWidget)

from ..core import tracknotes as TN
from ..core.corners import detect_corners
from ..core.i18n import tr
from ..core.trackmap import TrackRecorder, TrackStore, track_key
from . import theme
from .module_base import ModuleWindow, make_font


def notes_dir(ctx) -> Optional[Path]:
    d = getattr(ctx, "tracks_dir", None)
    return Path(d) / "notes" if d else None


class TrackNotesModule(ModuleWindow):
    REPAINT_HZ = 15
    ANCHOR_TOPLEFT = True

    def __init__(self, spec, ctx=None):
        super().__init__(spec, ctx)
        d = notes_dir(self.ctx)
        self.store = TN.NotesStore(d) if d else None
        self.tracks = TrackStore(self.ctx.tracks_dir) if getattr(self.ctx, "tracks_dir", None) else None
        self._demo_rec = TrackRecorder(None)  # DEMO: traçado só na memória
        self._key: Optional[str] = None
        self._notes = TN.TrackNotes()
        self._corners: list = []
        self._loaded_at = 0.0

    def reload(self) -> None:
        """Relê as notas e as curvas (depois de salvar na janela de notas ou de gravar a volta no Track Map)."""
        self._loaded_at = 0.0

    def update_snapshot(self, snap) -> None:
        super().update_snapshot(snap)
        if snap is None or not snap.connected:
            return
        if snap.is_demo:
            shape = self._demo_rec.update(snap)
            if shape is not None and not self._corners:
                self._corners = detect_corners(shape.points)
            self._key = "demo"
            self._notes = TN.TrackNotes(tr(TN.DEMO_NOTES.general), {n: tr(t) for n, t in TN.DEMO_NOTES.corners.items()})
            return
        key = track_key(snap)
        now = time.monotonic()
        if key != self._key or now - self._loaded_at > 3.0:  # o Track Map pode ter acabado de gravar a volta
            if key != self._key:
                self._corners = []
            self._key, self._loaded_at = key, now
            self._notes = self.store.load(key) if self.store else TN.TrackNotes()
            if not self._corners and self.tracks is not None and key:
                shape = self.tracks.load(key)
                self._corners = detect_corners(shape.points) if shape is not None else []

    def _opts(self) -> TN.NotesOpts:
        return TN.get_notes_options(self.options)

    def paint_content(self, p: QPainter, w: float, h: float) -> None:
        o = self._opts()
        k = TN.TEXT_SIZES[o.text_size]
        snap = self.snapshot
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED))
        p.drawRect(QRectF(0, 0, w, TN.TOP))
        p.setPen(QColor(theme.WHITE))
        p.setFont(make_font(14 * k, True))
        p.drawText(QRectF(12, TN.TOP, w - 24, TN.HEAD * k), Qt.AlignLeft | Qt.AlignVCenter, tr("NOTAS DE PISTA"))
        if snap is None or not snap.connected:
            self._msg(p, w, TN.TOP + TN.HEAD * k, tr("Aguardando dados"), k)
            return
        name = (snap.session.track_name or "")[:32]
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(12 * k, True))
        p.drawText(QRectF(w / 2, TN.TOP, w / 2 - 12, TN.HEAD * k), Qt.AlignRight | Qt.AlignVCenter, name)
        y = TN.TOP + TN.HEAD * k
        me = snap.player()
        ups = TN.upcoming(me.lap_dist_pct if me else None, self._corners, self._notes, snap.session.track_length_m,
                          o.lookahead_m, o.only_with_notes, 2)
        if not self._corners:
            self._msg(p, w, y, tr("Grave uma volta no Track Map para ver as notas de cada curva."), k)
        elif not self._notes.corners and o.only_with_notes:
            self._msg(p, w, y, tr("Sem notas para esta pista. Escreva em Config → Notas de pista..."), k)
        elif not ups:
            self._msg(p, w, y, "", k)
        else:
            self._main(p, w, y, ups[0], o, k)
        y += TN.MAIN_H * k
        if o.show_next:
            if len(ups) > 1:
                u = ups[1]
                p.setPen(QColor(theme.GRAY))
                p.setFont(make_font(13 * k, True))
                text = tr("Depois: C{} · {}").format(u.number, u.text or "—")
                p.drawText(QRectF(14, y, w - 28, TN.NEXT_H * k), Qt.AlignLeft | Qt.AlignVCenter, self._elide(p, text, w - 28))
            y += TN.NEXT_H * k
        if o.show_general and self._notes.general:
            p.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
            p.drawLine(QPointF(10, y), QPointF(w - 10, y))
            p.setPen(QColor("#a9aab4"))
            p.setFont(make_font(13 * k, False))
            p.drawText(QRectF(14, y + 2, w - 28, TN.GENERAL_H * k - 4), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap,
                       self._notes.general)

    def _main(self, p: QPainter, w: float, y: float, u: TN.Upcoming, o: TN.NotesOpts, k: float) -> None:
        near = u.dist_m is None or u.dist_m <= o.lookahead_m
        badge = QRectF(12, y + 8, 56 * k, 30 * k)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED if near else "#2a2a31"))
        p.drawRoundedRect(badge, 6, 6)
        p.setPen(QColor(theme.WHITE if near else theme.GRAY))
        p.setFont(make_font(18 * k, True))
        p.drawText(badge, Qt.AlignCenter, f"C{u.number}")
        p.setPen(QColor(theme.WHITE if near else theme.GRAY))
        p.setFont(make_font(16 * k, True))
        dist = TN.fmt_dist(u.dist_m)
        p.drawText(QRectF(badge.right() + 10, badge.top(), w - badge.right() - 22, badge.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, (tr("em {}").format(dist) if dist else "") if near
                   else tr("Próxima nota em {}").format(dist))
        if near and u.dist_m is not None:  # barra que enche até a curva
            frac = 1.0 - min(max(u.dist_m / max(o.lookahead_m, 1), 0.0), 1.0)
            bx, bw = w - 12 - 110 * k, 110 * k
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 28))
            p.drawRoundedRect(QRectF(bx, badge.top() + badge.height() / 2 - 3, bw, 6), 3, 3)
            p.setBrush(QColor(theme.RED))
            p.drawRoundedRect(QRectF(bx, badge.top() + badge.height() / 2 - 3, max(bw * frac, 6), 6), 3, 3)
        p.setPen(QColor(theme.WHITE if near else theme.GRAY))
        p.setFont(make_font((19 if near else 15) * k, True))
        p.drawText(QRectF(14, badge.bottom() + 4, w - 28, TN.MAIN_H * k - badge.height() - 14),
                   Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap, u.text or "—")

    @staticmethod
    def _elide(p: QPainter, text: str, width: float) -> str:
        try:
            return p.fontMetrics().elidedText(text, Qt.ElideRight, int(width))
        except (TypeError, AttributeError):
            return text

    @staticmethod
    def _msg(p: QPainter, w: float, y: float, text: str, k: float) -> None:
        if not text:
            return
        p.setPen(QColor(theme.GRAY))
        p.setFont(make_font(14 * k, True))
        p.drawText(QRectF(14, y, w - 28, TN.MAIN_H * k), Qt.AlignCenter | Qt.TextWordWrap, text)


class NotesDialog(QDialog):
    """Escrever as notas do circuito atual: uma geral e uma por curva (as do Track Map)."""

    def __init__(self, manager, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        ctx = manager.ctx
        snap = manager._last_snap
        self.setWindowTitle(tr("Notas de pista"))
        self.resize(520, 620)
        lay = QVBoxLayout(self)
        d = notes_dir(ctx)
        self.store = TN.NotesStore(d) if d else None
        self.key = track_key(snap) if (snap is not None and snap.connected and not snap.is_demo) else None
        if self.key is None or self.store is None:
            msg = (tr("No DEMO as notas são só de exemplo (não dá para editar).") if snap is not None and snap.is_demo
                   else tr("Entre numa pista (iRacing ou LMU) para escrever as notas dela."))
            lay.addWidget(QLabel(msg))
            box = QDialogButtonBox(QDialogButtonBox.Close)
            box.rejected.connect(self.reject)
            lay.addWidget(box)
            self.edits = {}
            return
        notes = self.store.load(self.key)
        corners = []
        if getattr(ctx, "tracks_dir", None):
            shape = TrackStore(ctx.tracks_dir).load(self.key)
            corners = detect_corners(shape.points) if shape is not None else []
        title = QLabel(f"<b>{snap.session.track_name}</b>")
        lay.addWidget(title)
        hint = QLabel(tr("As curvas seguem a numeração do Track Map (pela geometria do traçado: pode não bater com a "
                         "oficial). Sem volta gravada no Track Map, dá para anotar pelo número mesmo assim."))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        lay.addWidget(QLabel(tr("Nota geral do circuito")))
        self.general = QPlainTextEdit(notes.general)
        self.general.setMaximumHeight(80)
        lay.addWidget(self.general)
        inner = QWidget()
        form = QFormLayout(inner)
        n = max(len(corners), max(notes.corners, default=0), 12)
        self.edits = {}
        for num in range(1, n + 1):
            e = QLineEdit(notes.corners.get(num, ""))
            e.setMaxLength(TN.MAX_NOTE)
            e.setPlaceholderText(tr("ex.: frear na placa de 100, 3ª marcha"))
            form.addRow(f"C{num}", e)
            self.edits[num] = e
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.accepted.connect(self._save)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def collect(self) -> TN.TrackNotes:
        return TN.TrackNotes(self.general.toPlainText().strip()[:TN.MAX_GENERAL],
                             {n: e.text().strip() for n, e in self.edits.items() if e.text().strip()})

    def _save(self) -> None:
        if self.key and self.store is not None:
            self.store.save(self.key, self.collect())
            win = self.manager.windows.get("notes")
            if win is not None:
                win.reload()
        self.accept()
