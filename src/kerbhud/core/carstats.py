"""Estatísticas por carro derivadas dos dados publicados: paradas, voltas no stint e mudança recente de posição. Sem Qt.

Nada é inventado: as paradas contam as ENTRADAS nos boxes que o KerbHUD viu (se o jogo informa o número de paradas,
ele é usado no lugar); o stint conta as voltas completadas desde a última saída dos boxes (ou desde que o carro foi visto
pela primeira vez). A memória vale por sessão e zera quando a pista, a sessão ou o simulador mudam.
"""
from __future__ import annotations

from collections import deque
from typing import Optional

from .model import CarState, CarStatus, Snapshot

POS_WINDOW_S = 60.0  # janela da tendência de posição
POS_MIN_AGE_S = 8.0  # idade mínima da amostra de comparação (evita oscilação do instante)


class CarStats:
    def __init__(self) -> None:
        self._sig: Optional[tuple] = None
        self._in_pit: dict[int, bool] = {}
        self._stops: dict[int, int] = {}
        self._stint_start: dict[int, int] = {}
        self._pos: dict[int, deque] = {}
        self._now: dict[int, int] = {}

    def reset(self) -> None:
        self._sig = None
        self._in_pit, self._stops, self._stint_start, self._pos, self._now = {}, {}, {}, {}, {}

    def update(self, snap: Snapshot) -> "CarStats":
        sig = (snap.sim, snap.session.track_name, snap.session.session_type)
        if sig != self._sig:
            self.reset()
            self._sig = sig
        t = snap.timestamp
        for c in snap.cars:
            i = c.idx
            pits = c.status == CarStatus.PITS
            prev = self._in_pit.get(i)
            self._stops.setdefault(i, 0)
            if prev is False and pits:
                self._stops[i] += 1  # entrou nos boxes
            if prev is True and not pits:
                self._stint_start[i] = c.laps_completed or 0  # saiu dos boxes: novo stint
            self._stint_start.setdefault(i, c.laps_completed or 0)
            self._in_pit[i] = pits
            if c.position:
                h = self._pos.setdefault(i, deque())
                h.append((t, c.position))
                while h and t - h[0][0] > POS_WINDOW_S + 5.0:
                    h.popleft()
                self._now[i] = c.position
        return self

    def stops(self, c: CarState) -> Optional[int]:
        if c.pit_stops is not None:  # o jogo informa: vale ele
            return c.pit_stops
        return self._stops.get(c.idx)

    def stint_laps(self, c: CarState) -> Optional[int]:
        if c.laps_completed is None or c.idx not in self._stint_start:
            return None
        return max(0, c.laps_completed - self._stint_start[c.idx])

    def pos_change(self, c: CarState, t: float) -> Optional[int]:
        """Posições ganhas (+) ou perdidas (-) na última janela; None sem amostra com idade suficiente."""
        h = self._pos.get(c.idx)
        if not h or not c.position:
            return None
        old = next((p for ts, p in h if t - ts <= POS_WINDOW_S and t - ts >= POS_MIN_AGE_S), None)
        return None if old is None else old - c.position
