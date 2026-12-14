"""Ajustes do carro (óleo, TC, ABS, balanço de freio), umidade, hora na pista e borracha: conversão do que cada
simulador informa para o modelo. Sem Qt. Nada é inventado: o que o jogo não informa fica None."""
from __future__ import annotations

import math
from typing import Optional

from .model import CarAids


def _num(v) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _temp(v) -> Optional[float]:
    f = _num(v)
    return f if f is not None and -40.0 < f < 300.0 else None


def _aids(oil, tc, abs_, bias) -> Optional[CarAids]:
    a = CarAids(oil_c=_temp(oil), tc=tc, abs=abs_, bias_front_pct=bias)
    return a if any(v is not None for v in (a.oil_c, a.tc, a.abs, a.bias_front_pct)) else None


def iracing_aids(oil, tc, abs_, bias) -> Optional[CarAids]:
    """iRacing: OilTemp (°C), dcTractionControl, dcABS, dcBrakeBias (% na dianteira). Cada carro publica só os
    ajustes que tem (sem a variável = o carro não tem aquele ajuste)."""
    tc_v, abs_v, bias_v = _num(tc), _num(abs_), _num(bias)
    if bias_v is not None and not (20.0 <= bias_v <= 80.0):
        bias_v = None  # fora da faixa possível: leitura estranha
    return _aids(oil, tc_v if tc_v is not None and tc_v >= 0 else None,
                 abs_v if abs_v is not None and abs_v >= 0 else None, bias_v)


def lmu_aids(oil, tc, tc_max, abs_, abs_max, rear_bias) -> Optional[CarAids]:
    """LMU (rF2): mEngineOilTemp (°C), mTC/mTCMax, mABS/mABSMax (máximo 0 = o carro não tem), mRearBrakeBias (fração na
    TRASEIRA, 0..1; a dianteira é o resto). VERIFICAR no jogo."""
    tcm, absm = _num(tc_max), _num(abs_max)
    rb = _num(rear_bias)
    bias = (1.0 - rb) * 100.0 if rb is not None and 0.2 <= rb <= 0.8 else None
    return _aids(oil, _num(tc) if tcm else None, _num(abs_) if absm else None, bias)


def clean_time_of_day(seconds) -> Optional[float]:
    """Hora do dia em segundos desde a meia-noite (0..86400); fora disso = leitura estranha."""
    s = _num(seconds)
    return s if s is not None and 0.0 <= s <= 86400.0 * 2 else None


def format_time_of_day(seconds: Optional[float]) -> str:
    if seconds is None:
        return ""
    s = int(seconds) % 86400
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}"


#: iRacing (SessionTrackRubberState) -> texto curto
RUBBER = {"clean": "Limpa", "carry over": "Herdada", "low usage": "Pouca borracha",
          "moderately low usage": "Pouca a moderada", "moderate usage": "Moderada",
          "moderately high usage": "Moderada a alta", "high usage": "Muita borracha", "set by user": "Definida"}


def iracing_grip(rubber) -> Optional[str]:
    """Estado da borracha da sessão no iRacing (texto do jogo, ex.: "moderate usage")."""
    if not isinstance(rubber, str) or not rubber.strip():
        return None
    key = rubber.strip().lower()
    return RUBBER.get(key, rubber.strip())


def lmu_grip(level) -> Optional[str]:
    """LMU: mTrackGripLevel (número). O significado de cada nível ainda não foi conferido no jogo: mostra o número
    (VERIFICAR e trocar por nomes quando soubermos)."""
    n = _num(level)
    return None if n is None else f"{int(n)}"


def humidity_pct(raw) -> Optional[float]:
    """iRacing: RelativeHumidity de 0 a 1."""
    f = _num(raw)
    if f is None:
        return None
    return max(0.0, min(100.0, f * 100.0 if f <= 1.0 else f))
