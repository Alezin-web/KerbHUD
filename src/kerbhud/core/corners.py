"""Curvas do traçado (sem Qt, testável): acha as curvas pela geometria do mapa e as numera na ordem da volta.

Nenhum dos dois simuladores publica o número das curvas pelo shared memory; por isso a numeração é calculada a partir do
traçado gravado: cada trecho em que a pista vira o bastante vira uma curva, contada a partir da linha de largada. A
contagem pode não bater com a numeração oficial do circuito (chicanes e curvas em sequência são agrupadas por geometria).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Corner:
    number: int
    pct: float  # posição do ápice na volta (0..1)
    idx: int  # índice do ápice no traçado
    a: int  # índice do início do trecho medido
    b: int  # índice do fim do trecho medido
    sign: int  # +1 / -1: lado para onde a curva vira


def _wrap(a: float) -> float:
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


def detect_corners(points: list, min_turn_deg: float = 32.0, max_corners: int = 28) -> list[Corner]:
    """Curvas do circuito fechado `points` (x, y), numeradas a partir do ponto 0 (linha de largada)."""
    n = len(points)
    if n < 60:
        return []
    k = max(2, n // 100)  # janela do rumo (suaviza o ruído do traçado gravado)
    head = []
    for i in range(n):
        (x0, y0), (x1, y1) = points[(i - k) % n], points[(i + k) % n]
        head.append(math.atan2(y1 - y0, x1 - x0))
    w = max(3, n // 40)  # trecho em que a viragem é medida (~2,5% da volta)
    turn = [_wrap(head[(i + w) % n] - head[(i - w) % n]) for i in range(n)]  # viragem acumulada em torno de i
    thr_deg = min_turn_deg
    while True:
        thr = math.radians(thr_deg)
        runs = _runs(turn, thr, n)
        runs = _merge(runs, turn, n, gap=max(2, n // 80))
        if len(runs) <= max_corners or thr_deg > 80:
            break
        thr_deg += 6.0
    corners = []
    for sign, run in runs:
        apex = max(run, key=lambda i: abs(turn[i]))
        corners.append((apex, sign))
    corners.sort(key=lambda c: c[0])
    return [Corner(num + 1, apex / n, apex, (apex - w) % n, (apex + w) % n, sign)
            for num, (apex, sign) in enumerate(corners)]


def _runs(turn: list, thr: float, n: int) -> list:
    """Trechos contínuos (circulares) em que |viragem| passa do limite, com o mesmo sinal."""
    on = [abs(t) >= thr for t in turn]
    if all(on) or not any(on):
        return []
    start = next(i for i in range(n) if not on[i])  # começa fora de uma curva, para não cortar um trecho ao meio
    out, cur, sgn = [], [], 0
    for step in range(1, n + 1):
        i = (start + step) % n
        s = 1 if turn[i] > 0 else -1
        if on[i] and (not cur or s == sgn):
            cur.append(i)
            sgn = s
        else:
            if cur:
                out.append((sgn, cur))
            cur, sgn = ([i], s) if on[i] else ([], 0)
    if cur:
        out.append((sgn, cur))
    return out


def _merge(runs: list, turn: list, n: int, gap: int) -> list:
    """Junta trechos do mesmo lado muito próximos (uma curva só, com ruído no meio)."""
    if len(runs) < 2:
        return runs
    out = [runs[0]]
    for sign, run in runs[1:]:
        psign, prun = out[-1]
        if sign == psign and (run[0] - prun[-1]) % n <= gap:
            out[-1] = (psign, prun + run)
        else:
            out.append((sign, run))
    if len(out) > 1 and out[0][0] == out[-1][0] and (out[0][1][0] - out[-1][1][-1]) % n <= gap:
        s, last = out.pop()
        out[0] = (s, last + out[0][1])
    return out
