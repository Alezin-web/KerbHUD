"""Delta de volta, setores e melhor teórica (sem Qt, testável).

Tudo é calculado só com o que o jogo informa: tempo da volta atual, posição na volta, número da volta, setor atual (só a
TROCA de setor importa, não o número que o jogo dá a ele) e se o carro está no pit. Nada é inventado: sem dado, o campo
fica vazio.

* Delta: contra a sua melhor volta REGISTRADA pelo KerbHUD nesta sessão (tempo em cada ponto da pista). Se o jogo informa o
  delta dele (iRacing), esse é usado e marcado como "jogo".
* Setores: tempo de cada setor da volta atual, da última e o melhor de cada um; a melhor teórica é a soma dos melhores.
* Só voltas "limpas" entram como referência/melhores: começaram na linha de chegada, sem passar pelo pit e com tempo
  que bate com o que o jogo registrou.
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from typing import Optional

AVG_LAPS = 5  # voltas na média mostrada na tela
MIN_PCT_STEP = 0.004          # amostra a trace a cada 0,4% da volta (~250 pontos por volta)
START_PCT_MAX = 0.08          # volta que começou depois disso (ex.: saída do pit) não vale como referência
END_PCT_MIN = 0.94            # a volta precisa ter sido registrada até perto da linha
TIME_TOLERANCE_S = 1.5        # tolerância entre o tempo medido e o da volta registrada pelo jogo
MAX_SECTORS = 4
MAX_DELTA_S = 99.0


@dataclass
class LapTiming:
    current_s: Optional[float] = None
    last_s: Optional[float] = None
    best_s: Optional[float] = None
    delta_s: Optional[float] = None         # + = mais lento que a referência; - = mais rápido
    delta_source: Optional[str] = None      # "jogo" | "calculado" | None
    sector: Optional[int] = None            # setor em andamento (0 = primeiro)
    sectors: list[Optional[float]] = field(default_factory=list)       # desta volta (os já concluídos)
    last_sectors: list[Optional[float]] = field(default_factory=list)  # da última volta limpa
    best_sectors: list[Optional[float]] = field(default_factory=list)  # melhor de cada setor
    theoretical_s: Optional[float] = None   # soma dos melhores setores
    has_reference: bool = False
    avg_s: Optional[float] = None           # média das últimas voltas limpas (até AVG_LAPS)
    avg_n: int = 0                          # quantas voltas entraram na média


def sector_gaps(last: list, best: list) -> list:
    """Quanto cada setor da última volta ficou atrás do melhor setor (s; 0 = foi o melhor). None = sem dado."""
    out = []
    for i, v in enumerate(last):
        b = best[i] if i < len(best) else None
        out.append(None if v is None or b is None else max(0.0, v - b))
    return out


@dataclass
class LapRaw:
    lap: int                                  # contador de voltas concluídas
    pct: Optional[float]                      # 0..1 na volta
    current_s: Optional[float]                # tempo da volta em andamento
    last_s: Optional[float] = None            # última volta registrada pelo jogo
    best_s: Optional[float] = None
    sector_marker: Optional[int] = None       # qualquer valor que MUDE quando o carro troca de setor
    in_pit: bool = False
    game_delta_s: Optional[float] = None      # delta do próprio jogo (se existir e estiver válido)
    key: str = ""                             # pista + carro: muda -> zera tudo


class LapTimer:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._key: Optional[str] = None
        self._ref: Optional[tuple[list[float], list[float], float]] = None  # (pcts, tempos, tempo total)
        self._best_sectors: list[Optional[float]] = []
        self._last_sectors: list[Optional[float]] = []
        self._last_clean_s: Optional[float] = None
        self._recent: list[float] = []  # tempos das últimas voltas limpas
        self._start_lap()
        self._lap_no: Optional[int] = None

    def _start_lap(self) -> None:
        self._pcts: list[float] = []
        self._times: list[float] = []
        self._cum: list[float] = []          # tempo acumulado ao fim de cada setor concluído
        self._marker: Optional[int] = None
        self._dirty = False                   # volta suja (pit, começou no meio, salto de volta)
        self._started = False

    # ------------------------------------------------------------------ #
    def update(self, raw: LapRaw) -> LapTiming:
        if raw.key != self._key:
            self.reset()
            self._key = raw.key
        if raw.pct is None or raw.current_s is None or raw.current_s < 0:
            return self._view(raw, None)
        if self._lap_no is not None and raw.lap != self._lap_no:
            self._finish_lap(raw)
        self._lap_no = raw.lap
        if not self._started:
            self._started = True
            if raw.pct > START_PCT_MAX:
                self._dirty = True            # começou no meio da volta
        if raw.in_pit:
            self._dirty = True
        if raw.sector_marker is not None:
            if self._marker is not None and raw.sector_marker != self._marker and len(self._cum) < MAX_SECTORS - 1:
                self._cum.append(raw.current_s)
            self._marker = raw.sector_marker
        if not self._pcts or raw.pct - self._pcts[-1] >= MIN_PCT_STEP:
            if raw.pct >= (self._pcts[-1] if self._pcts else 0.0):
                self._pcts.append(raw.pct)
                self._times.append(raw.current_s)
        return self._view(raw, raw)

    def _finish_lap(self, raw: LapRaw) -> None:
        total = raw.last_s
        clean = (not self._dirty and total is not None and total > 0 and self._pcts
                 and self._pcts[-1] >= END_PCT_MIN and 0.0 <= total - self._times[-1] <= TIME_TOLERANCE_S + 3.0
                 and raw.lap == (self._lap_no or 0) + 1)
        if clean:
            sectors = self._sector_times(total)
            self._last_sectors = sectors
            self._last_clean_s = total
            self._recent.append(total)
            del self._recent[:-AVG_LAPS]
            for i, t in enumerate(sectors):
                while len(self._best_sectors) <= i:
                    self._best_sectors.append(None)
                if t is not None and (self._best_sectors[i] is None or t < self._best_sectors[i]):
                    self._best_sectors[i] = t
            if self._ref is None or total < self._ref[2]:
                self._ref = (list(self._pcts), list(self._times), total)
        self._start_lap()

    def _sector_times(self, total: float) -> list[Optional[float]]:
        if not self._cum:
            return []
        edges = [0.0] + self._cum + [total]
        return [round(b - a, 3) if b > a else None for a, b in zip(edges, edges[1:])]

    def _delta(self, raw: LapRaw) -> tuple[Optional[float], Optional[str]]:
        g = raw.game_delta_s
        if g is not None and abs(g) < MAX_DELTA_S:
            return g, "jogo"
        if self._ref is None or self._dirty or raw.pct is None or raw.current_s is None:
            return None, None
        pcts, times, _total = self._ref
        i = bisect.bisect_left(pcts, raw.pct)
        if i <= 0 or i >= len(pcts):
            return None, None
        span = pcts[i] - pcts[i - 1]
        f = 0.0 if span <= 0 else (raw.pct - pcts[i - 1]) / span
        ref_t = times[i - 1] + f * (times[i] - times[i - 1])
        d = raw.current_s - ref_t
        return (d, "calculado") if abs(d) < MAX_DELTA_S else (None, None)

    def _view(self, raw: LapRaw, live: Optional[LapRaw]) -> LapTiming:
        delta, src = self._delta(raw) if live is not None else (None, None)
        theo = None
        if self._best_sectors and all(t is not None for t in self._best_sectors):
            theo = round(sum(self._best_sectors), 3)  # type: ignore[arg-type]
        cur = [round(b - a, 3) for a, b in zip([0.0] + self._cum, self._cum)]
        return LapTiming(
            current_s=raw.current_s, last_s=raw.last_s, best_s=raw.best_s, delta_s=delta, delta_source=src,
            sector=len(self._cum) if live is not None else None, sectors=cur,
            last_sectors=list(self._last_sectors), best_sectors=list(self._best_sectors), theoretical_s=theo,
            has_reference=self._ref is not None,
            avg_s=(sum(self._recent) / len(self._recent)) if len(self._recent) >= 2 else None, avg_n=len(self._recent))


def format_lap(t: Optional[float]) -> str:
    if t is None or t < 0:
        return "-"
    m, s = divmod(t, 60.0)
    return f"{int(m)}:{s:06.3f}" if m >= 1 else f"{s:.3f}"


def format_delta(d: Optional[float], places: int = 3) -> str:
    if d is None:
        return "-"
    return f"{d:+.{places}f}"


def sector_state(i: int, t: Optional[float], best: list[Optional[float]]) -> str:
    """"best" = é o melhor setor seu (ou igual), "slower", "none"."""
    if t is None or i >= len(best) or best[i] is None:
        return "none"
    return "best" if t <= best[i] + 0.0005 else "slower"
