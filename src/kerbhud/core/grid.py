"""Ordem do GRID antes da largada (iRacing; Qt-free, testado sem o jogo).

Depois da classificação, na hora de ir para a corrida, os carros vão entrando na pista aos poucos. A ordem "ao vivo"
(voltas + posição na pista) não faz sentido ali: quem já entrou aparecia à frente de quem ainda estava nos boxes, e a
tabela ia se reorganizando a cada piloto que entrava. Até a largada vale a ordem do grid:

1. o resultado da classificação (`QualifyResultsInfo.Results` do YAML da sessão);
2. senão, a posição oficial que o próprio iRacing já publica para o grid;
3. quem não tem nenhuma das duas vai atrás, na ordem em que o iRacing os lista.

Só a ORDEM do resultado é usada (não os números), porque não dá para ter certeza se o YAML conta de 0 ou de 1 (VERIFICAR).
"""
from __future__ import annotations

from typing import Optional, Sequence

from .model import CarState

PRE_START_STATES = (1, 2, 3)  # SessionState do iRacing: 1 entrando no carro, 2 aquecimento, 3 volta de apresentação


def is_pre_start(session_state: Optional[int]) -> bool:
    return session_state in PRE_START_STATES


def qualify_order(results: Optional[Sequence[dict]]) -> list[int]:
    """CarIdx na ordem do resultado da classificação (do melhor para o pior), ignorando entradas inválidas."""
    rows = []
    for r in results or []:
        try:
            idx, pos = int(r["CarIdx"]), int(r["Position"])
        except (KeyError, TypeError, ValueError):
            continue
        rows.append((pos, idx))
    seen: set[int] = set()
    order = []
    for _pos, idx in sorted(rows):
        if idx not in seen:
            seen.add(idx)
            order.append(idx)
    return order


def apply_grid_order(cars: Sequence[CarState], qualify: Sequence[int]) -> bool:
    """Reescreve `position` e `class_position` pela ordem do grid. False se não havia nenhuma fonte para ordenar."""
    rank = {idx: i for i, idx in enumerate(qualify)}
    have_official = any(c.position for c in cars)
    if not rank and not have_official:
        return False

    def key(c: CarState):
        # 1) classificação; 2) posição oficial; 3) resto no fim, por idx
        if c.idx in rank:
            return (0, rank[c.idx], c.idx)
        if c.position:
            return (1, c.position, c.idx)
        return (2, 0, c.idx)

    per_class: dict[Optional[str], int] = {}
    for pos, c in enumerate(sorted(cars, key=key), start=1):
        per_class[c.class_name] = per_class.get(c.class_name, 0) + 1
        c.position, c.class_position = pos, per_class[c.class_name]
    return True
