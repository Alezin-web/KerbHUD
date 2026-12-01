"""Clima (sem Qt, testável): converte o que cada simulador publica e monta o que o módulo mostra.

Nada é inventado: o que o simulador não informa fica em branco. A PREVISÃO só aparece quando o simulador a publica
(hoje nenhum dos dois publica na memória compartilhada; o DEMO simula só para mostrar o visual).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .model import Snapshot, WeatherSlot, WeatherState

SKIES = ("clear", "partly", "cloudy", "overcast", "rain")
TEMP_UNITS = ("c", "f")
RAIN_NOW_PCT = 5.0  # a partir daqui o céu é desenhado como chuva


def _clamp_pct(v) -> Optional[float]:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return min(max(v, 0.0), 100.0) if v == v else None


def _temp(v) -> Optional[float]:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v and -60.0 < v < 120.0 else None  # fora disso é leitura inválida


def _sky(cover: Optional[float], rain_pct: Optional[float]) -> Optional[str]:
    if rain_pct is not None and rain_pct >= RAIN_NOW_PCT:
        return "rain"
    if cover is None:
        return None
    return "clear" if cover < 0.15 else ("partly" if cover < 0.45 else ("cloudy" if cover < 0.75 else "overcast"))


def iracing_weather(air, track, precipitation, wetness_enum, skies_enum) -> Optional[WeatherState]:
    """iRacing: AirTemp, TrackTempCrew, Precipitation (0..1), TrackWetness (1 seca ... 7 encharcada), Skies (0 limpo ... 3 encoberto)."""
    rain = _clamp_pct(precipitation * 100.0) if precipitation is not None else None
    wet = None
    if isinstance(wetness_enum, int) and 1 <= wetness_enum <= 7:
        wet = (wetness_enum - 1) / 6.0 * 100.0  # aproximação: o jogo só dá 7 níveis
    cover = {0: 0.0, 1: 0.3, 2: 0.6, 3: 0.9}.get(skies_enum) if isinstance(skies_enum, int) else None
    st = WeatherState(_temp(air), _temp(track), rain, wet, _sky(cover, rain))
    return st if any(v is not None for v in (st.air_c, st.track_c, st.rain_pct, st.wetness_pct)) else None


def lmu_weather(ambient_c, track_c, raining, avg_wetness, dark_cloud) -> Optional[WeatherState]:
    """LMU (rF2): mAmbientTemp/mTrackTemp em °C, mRaining/mAvgPathWetness/mDarkCloud de 0 a 1."""
    f = lambda v: None if v is None else _clamp_pct(float(v) * 100.0)  # noqa: E731
    rain = f(raining)
    cover = None if dark_cloud is None else min(max(float(dark_cloud), 0.0), 1.0)
    st = WeatherState(_temp(ambient_c), _temp(track_c), rain, f(avg_wetness), _sky(cover, rain))
    return st if any(v is not None for v in (st.air_c, st.track_c, st.rain_pct, st.wetness_pct)) else None


def get_temp_unit(options: dict) -> str:
    v = str(options.get("temp_unit", "c")).lower() if isinstance(options, dict) else "c"
    return v if v in TEMP_UNITS else "c"


def format_temp(c: Optional[float], unit: str) -> str:
    if c is None:
        return "-"
    return f"{c * 9.0 / 5.0 + 32.0:.0f}°F" if unit == "f" else f"{c:.0f}°C"


def format_pct(v: Optional[float]) -> str:
    return "-" if v is None else f"{v:.0f}%"


WEATHER_DESIGN = (360.0, 92.0)  # módulo Clima: temperaturas, chuva e pista seca
FORECAST_DESIGN = (360.0, 110.0)  # módulo Previsão: agora + 4 horários


@dataclass
class WeatherView:
    has_data: bool = False
    message: str = ""
    air_c: Optional[float] = None
    track_c: Optional[float] = None
    rain_pct: Optional[float] = None
    dry_pct: Optional[float] = None  # 100 - pista molhada
    sky: Optional[str] = None
    forecast: Optional[list] = None  # None = o simulador não publica previsão


def weather_view(snap: Optional[Snapshot]) -> WeatherView:
    if snap is None or not snap.connected:
        return WeatherView(message="Aguardando dados")
    w = snap.weather
    if w is None:
        return WeatherView(message="Sem dados de clima")
    dry = None if w.wetness_pct is None else min(max(100.0 - w.wetness_pct, 0.0), 100.0)
    fc = None
    if w.forecast:
        fc = sorted((s for s in w.forecast if isinstance(s, WeatherSlot)), key=lambda s: s.minutes)[:4] or None
    return WeatherView(True, "", w.air_c, w.track_c, w.rain_pct, dry, w.sky, fc)
