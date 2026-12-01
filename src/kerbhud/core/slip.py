"""Slip angle (sem Qt, testável).

É o ângulo do CORPO do carro (sideslip): a diferença entre para onde o nariz aponta e para onde o carro realmente
anda, calculado só com a velocidade do carro nos eixos dele (frente e lado). Não é o slip de cada pneu (nenhum dos dois
simuladores informa isso). Positivo = o carro anda para a DIREITA do nariz; negativo = para a esquerda.
Abaixo de `MIN_SPEED_MS` (ou de ré) não dá para saber o ângulo: sem valor, nunca zero inventado.
"""
from __future__ import annotations

import math
from typing import Optional

MIN_SPEED_MS = 5.0  # abaixo disso o ângulo oscila demais (e parado não existe)
RANGE_DEG = 20.0  # o gráfico vai de -20° a +20°
SLIP_COLOR = "#ff8a1f"


def body_slip_deg(forward_ms: Optional[float], right_ms: Optional[float]) -> Optional[float]:
    """Slip angle do corpo em graus a partir da velocidade na frente e para a direita do carro (m/s)."""
    if forward_ms is None or right_ms is None:
        return None
    if not (math.isfinite(forward_ms) and math.isfinite(right_ms)):
        return None
    if forward_ms < MIN_SPEED_MS:  # parado, devagar ou de ré
        return None
    return math.degrees(math.atan2(right_ms, forward_ms))


def slip_unit(deg: Optional[float]) -> float:
    """Posição 0..1 no gráfico (0,5 = reto)."""
    if deg is None:
        return 0.5
    return min(max(0.5 + deg / (2.0 * RANGE_DEG), 0.0), 1.0)


def format_slip(deg: Optional[float]) -> str:
    return "-" if deg is None else f"{deg:+.1f}°"
