"""Perfis automáticos: troca o layout sozinho conforme o jogo, a pista e o carro. Sem Qt.

Regras, uma por linha, no formato `jogo | pista | carro => layout`. Campo vazio ou `*` vale para qualquer valor; pista e carro
casam por pedaço do nome (sem diferenciar maiúsculas). Vence a regra mais específica (mais campos preenchidos); empate: a
primeira da lista. A troca acontece uma vez quando o contexto (jogo + pista + carro) muda e fica estável por alguns
segundos; depois disso, trocar o layout na mão vale até o contexto mudar de novo. Linhas começadas por `#` são comentários.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .model import Snapshot

SETTLE_S = 4.0  # o contexto precisa ficar igual por este tempo antes de trocar (evita piscar entre sessões)
SIMS = ("iracing", "lmu")
SIM_ALIASES = {"iracing": "iracing", "ir": "iracing", "lmu": "lmu", "le mans ultimate": "lmu", "lemans": "lmu"}
MAX_RULES = 40


@dataclass(frozen=True)
class ProfileRule:
    sim: str  # "" = qualquer
    track: str
    car: str
    layout: str

    @property
    def specificity(self) -> int:
        return sum(1 for v in (self.sim, self.track, self.car) if v)


def parse_rules(text) -> list[ProfileRule]:
    """Lê as regras do texto; linhas inválidas (sem `=>`, sem layout ou com jogo desconhecido) são ignoradas."""
    out: list[ProfileRule] = []
    for raw in (text if isinstance(text, str) else "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        left, _sep, layout = line.partition("=>")
        layout = layout.strip()
        parts = [p.strip() for p in left.split("|")]
        parts = (parts + ["", "", ""])[:3]
        parts = ["" if p == "*" else p.lower() for p in parts]
        sim = parts[0]
        if sim:
            sim = SIM_ALIASES.get(sim, "?")
        if not layout or sim == "?":
            continue
        out.append(ProfileRule(sim, parts[1], parts[2], layout))
        if len(out) >= MAX_RULES:
            break
    return out


def context_of(snap: Optional[Snapshot]) -> Optional[tuple]:
    """(jogo, pista, carro) em minúsculas; None sem conexão, sem piloto local ou no DEMO."""
    if snap is None or not snap.connected or snap.is_demo:
        return None
    me = snap.player()
    if me is None:
        return None
    sim = getattr(snap.sim, "value", str(snap.sim)).lower()
    track = (snap.session.track_name or "").lower()
    car = " ".join(x for x in (me.car_model, me.vehicle_raw, me.class_name) if x).lower()
    return sim, track, car


def best_rule(rules: list[ProfileRule], ctx: tuple, layouts) -> Optional[ProfileRule]:
    sim, track, car = ctx
    best: Optional[ProfileRule] = None
    for r in rules:
        if r.layout not in layouts:
            continue
        if r.sim and r.sim not in sim:
            continue
        if r.track and r.track not in track:
            continue
        if r.car and r.car not in car:
            continue
        if best is None or r.specificity > best.specificity:
            best = r
    return best


class AutoProfileSwitcher:
    def __init__(self) -> None:
        self._ctx: Optional[tuple] = None
        self._since = 0.0
        self._done = False

    def reset(self) -> None:
        self._ctx, self._done = None, False

    def update(self, snap: Optional[Snapshot], rules: list[ProfileRule], enabled: bool, current: str, layouts,
               now: float) -> Optional[str]:
        """Nome do layout para onde trocar agora, ou None."""
        ctx = context_of(snap) if enabled else None
        if ctx is None:
            self.reset()
            return None
        if ctx != self._ctx:
            self._ctx, self._since, self._done = ctx, now, False
            return None
        if self._done or now - self._since < SETTLE_S:
            return None
        self._done = True
        rule = best_rule(rules, ctx, layouts)
        return rule.layout if rule is not None and rule.layout != current else None
