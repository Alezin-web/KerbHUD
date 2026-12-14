"""Módulo NOTAS DE PISTA (sem Qt, testável): anotações por curva, salvas por circuito, que aparecem quando o carro
se aproxima da curva (ex.: "C5 · frear na placa de 100, 3ª marcha, cuidado com a zebra").

As curvas são as do Track Map (numeradas pela geometria do traçado gravado; ver `core/corners.py`): sem uma volta
gravada no Track Map, só a nota geral do circuito aparece. As notas ficam em `notes/<pista>.json` (uma por circuito e
simulador), na pasta dos traçados.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

MAX_NOTE = 160  # caracteres por curva
MAX_GENERAL = 600


@dataclass
class TrackNotes:
    general: str = ""
    corners: dict = field(default_factory=dict)  # número da curva (int) -> texto

    def to_dict(self) -> dict:
        return {"version": 1, "general": self.general[:MAX_GENERAL],
                "corners": {str(k): v[:MAX_NOTE] for k, v in sorted(self.corners.items()) if v.strip()}}

    @staticmethod
    def from_dict(d: dict) -> "TrackNotes":
        corners = {}
        for k, v in (d.get("corners") or {}).items():
            try:
                n = int(k)
            except (TypeError, ValueError):
                continue
            if isinstance(v, str) and v.strip() and 0 < n < 100:
                corners[n] = v.strip()[:MAX_NOTE]
        g = d.get("general")
        return TrackNotes(g.strip()[:MAX_GENERAL] if isinstance(g, str) else "", corners)

    @property
    def empty(self) -> bool:
        return not self.general and not self.corners


class NotesStore:
    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory)

    def _path(self, key: str) -> Path:
        return self.dir / f"{key}.json"

    def load(self, key: Optional[str]) -> TrackNotes:
        if not key:
            return TrackNotes()
        try:
            return TrackNotes.from_dict(json.loads(self._path(key).read_text(encoding="utf-8")))
        except (OSError, ValueError, AttributeError, TypeError):
            return TrackNotes()

    def save(self, key: str, notes: TrackNotes) -> bool:
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self._path(key).with_suffix(".tmp")
            tmp.write_text(json.dumps(notes.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self._path(key))
            return True
        except OSError:
            return False


#: notas de exemplo do DEMO (só aparecem no DEMO; nunca são gravadas)
DEMO_NOTES = TrackNotes(
    general="Pista do DEMO: as notas aparecem quando você chega perto de cada curva.",
    corners={1: "Frear na placa de 150 · 3ª marcha · tangência tardia", 2: "Sem frear: só aliviar e manter a zebra",
             3: "Freada forte! Cuidado com a ondulação na entrada", 4: "Acelerar cedo, a saída abre bastante"})


@dataclass(frozen=True)
class Upcoming:
    number: int
    text: str
    dist_m: Optional[float]  # metros até o ápice (None = sem o comprimento da pista)
    frac: float  # fração da volta até o ápice


def upcoming(my_pct: Optional[float], corners: list, notes: TrackNotes, track_m: Optional[float],
             lookahead_m: float, only_with_notes: bool = True, count: int = 2) -> list[Upcoming]:
    """As próximas curvas à frente (com nota, se `only_with_notes`) dentro da distância de antecedência. A curva some
    pouco depois do ápice (o piloto já passou)."""
    if my_pct is None or not corners:
        return []
    look = lookahead_m / track_m if track_m and track_m > 100 else 0.15
    out = []
    for c in sorted(corners, key=lambda c: (c.pct - my_pct + 0.01) % 1.0):
        frac = (c.pct - my_pct) % 1.0
        if frac > 0.99:  # acabou de passar do ápice
            continue
        text = notes.corners.get(c.number, "")
        if only_with_notes and not text:
            continue
        if frac > look and out:
            break
        out.append(Upcoming(c.number, text, frac * track_m if track_m else None, frac))
        if len(out) >= count:
            break
    return out


# ---- opções e tamanho --------------------------------------------------- #
LOOKAHEAD_CHOICES = (150, 250, 400, 600, 900)


@dataclass(frozen=True)
class NotesOpts:
    lookahead_m: int = 400
    show_next: bool = True  # mostrar também a curva seguinte (menor)
    show_general: bool = True
    only_with_notes: bool = True
    text_size: str = "M"


TEXT_SIZES = {"S": 0.85, "M": 1.0, "L": 1.25}


def get_notes_options(o: dict) -> NotesOpts:
    o = o if isinstance(o, dict) else {}
    try:
        look = int(o.get("lookahead_m", 400))
    except (TypeError, ValueError):
        look = 400
    return NotesOpts(look if look in LOOKAHEAD_CHOICES else 400, o.get("show_next", True) is not False,
                     o.get("show_general", True) is not False, o.get("only_with_notes", True) is not False,
                     o.get("text_size") if o.get("text_size") in TEXT_SIZES else "M")


W = 420.0
TOP, HEAD = 3.0, 28.0
GENERAL_H = 40.0
MAIN_H = 104.0  # selo + distância + até 2 linhas de nota
NEXT_H = 34.0


def notes_design_size(options: dict) -> tuple[float, float]:
    o = get_notes_options(options)
    k = TEXT_SIZES[o.text_size]
    h = TOP + HEAD + MAIN_H * k + (NEXT_H * k if o.show_next else 0.0) + (GENERAL_H * k if o.show_general else 0.0)
    return W * k, h + 6.0


def fmt_dist(m: Optional[float]) -> str:
    if m is None:
        return ""
    return f"{m / 1000:.1f} km" if m >= 1000 else f"{max(0, int(round(m / 10.0) * 10))} m"
