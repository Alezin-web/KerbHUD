"""Fim da corrida: congela a classificação enquanto os pilotos saem (Qt-free, testado sem o jogo).

Problema (iRacing): depois da bandeirada os carros vão para os boxes/garagem e saem do mundo, ou o piloto desconecta.
A ordem "ao vivo" (volta + posição na pista) e a lista de pilotos passavam a ser recalculadas sem eles, então todo mundo
atrás subia de posição e o Standings/Relative "se adaptavam" ao vazio. Aqui:

* a ordem ao vivo desliga quando a sessão acaba (o provider passa a usar a posição OFICIAL do jogo, que o iRacing congela
  na linha de chegada de cada carro);
* quem some da lista ou sai do mundo depois do fim fica com a última foto que tinha na pista (marcado como FINISHED),
  e as posições são renumeradas sem buracos, então o resultado não muda enquanto as pessoas saem.
"""
from __future__ import annotations

from copy import copy
from typing import Optional, Sequence

from .model import CarState, CarStatus


def _on_track(c: CarState) -> bool:
    return c.status not in (CarStatus.OUT, CarStatus.GARAGE, CarStatus.DISQUALIFIED) and c.lap_dist_pct is not None


def _progress(c: CarState) -> float:
    return float(c.laps_completed or 0) + float(c.lap_dist_pct or 0.0)


class RaceEndFreeze:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._seen: dict[int, CarState] = {}

    def apply(self, cars: list[CarState], over: bool) -> list[CarState]:
        """`over`: a sessão de corrida já acabou (bandeirada/arrefecimento). Antes disso só memoriza quem está na pista."""
        present = {c.idx: c for c in cars}
        if not over:
            self._seen = {c.idx: copy(c) for c in cars if _on_track(c)}
            return cars
        for c in cars:  # quem ainda anda (volta de saída) continua atualizando a foto
            if _on_track(c):
                self._seen[c.idx] = copy(c)
        out = list(cars)
        for idx, old in self._seen.items():
            cur = present.get(idx)
            if cur is None or not _on_track(cur):
                frozen = copy(old)
                frozen.status = CarStatus.FINISHED
                frozen.is_player = bool(cur.is_player) if cur is not None else old.is_player
                frozen.in_session = False  # saiu depois do fim: linha apagada (60%) com o status FIN, no mesmo lugar
                out = [c for c in out if c.idx != idx] + [frozen]
        return _renumber(out)


def _renumber(cars: Sequence[CarState]) -> list[CarState]:
    """Posições 1..N sem buracos (e por classe), mantendo a ordem oficial; empate -> quem tem mais progresso."""
    ranked = sorted((c for c in cars if c.position), key=lambda c: (c.position or 0, -_progress(c), c.idx))
    per_class: dict[Optional[str], int] = {}
    for pos, c in enumerate(ranked, start=1):
        per_class[c.class_name] = per_class.get(c.class_name, 0) + 1
        c.position, c.class_position = pos, per_class[c.class_name]
    return list(cars)
