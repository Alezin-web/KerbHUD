"""Economia de combustível (sem Qt, testável): quanto por volta é preciso gastar para chegar ao fim sem parar.

Só aritmética em cima do que o jogo informa: alvo = nível atual / (voltas até o fim + reserva). Compara com o consumo
MEDIDO (média das últimas voltas) e, durante a volta, com o gasto até agora. Sem as voltas até o fim, não há alvo.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .fuel import Meter

WARN_SAVE_PCT = 10.0  # economizar mais que isso por volta já é muito: vermelho


@dataclass
class SaverView:
    unit: str = "L"
    target: Optional[float] = None  # por volta, para chegar ao fim
    avg: Optional[float] = None  # seu consumo médio medido
    save_pct: Optional[float] = None  # quanto a menos por volta que o seu ritmo (None = não precisa economizar)
    lap_used: Optional[float] = None
    lap_expected: Optional[float] = None  # o que o alvo "permitiria" gastar até este ponto da volta
    lap_margin: Optional[float] = None  # esperado - usado (positivo = dentro do alvo)
    state: str = "nodata"  # ok | warn | danger | nodata
    laps_to_go: Optional[float] = None


def build_saver(m: Optional[Meter], lap_pct: Optional[float]) -> SaverView:
    v = SaverView()
    if m is None or m.level is None:
        return v
    v.unit, v.avg, v.laps_to_go = m.unit, m.per_lap, m.laps_to_go
    if m.laps_to_go is None or m.laps_to_go + m.reserve <= 0:
        return v
    v.target = m.level / (m.laps_to_go + m.reserve)
    if m.per_lap:
        if v.target >= m.per_lap:
            v.state = "ok"
        else:
            v.save_pct = (1.0 - v.target / m.per_lap) * 100.0
            v.state = "danger" if v.save_pct > WARN_SAVE_PCT else "warn"
    if m.lap_used is not None and lap_pct is not None and 0.03 <= lap_pct <= 1.0:
        v.lap_used = m.lap_used
        v.lap_expected = v.target * lap_pct
        v.lap_margin = v.lap_expected - m.lap_used
    return v
