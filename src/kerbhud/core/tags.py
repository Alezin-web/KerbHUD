"""Etiquetas por piloto no Standings (coluna "Etiquetas"). Sem Qt.

As etiquetas ficam FORA do painel, ao lado de cada linha (sem coluna): a janela ganha uma faixa à direita (`TAG_GUTTER`).
Cada etiqueta é opcional (opções do módulo) e só aparece quando o dado existe:
  * FIN        — bandeira quadriculada: o piloto terminou a corrida;
  * preta      — quadrado preto: piloto desqualificado (o que o jogo informa como DSQ);
  * cronômetro — roxo = tem a melhor volta da sessão; verde = a última volta foi a melhor dele (recorde pessoal);
  * pit        — tempo parado nos boxes (contando) e, depois, "L6 32s" (volta e duração da última parada).
Nada é inventado: o tempo de pit é medido pelo KerbHUD a partir de quando o carro foi visto nos boxes.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .model import CarStatus, Snapshot

PIT_CHOICES = (("both", "Tempo parado e última parada"), ("live", "Só o tempo parado (contando)"),
               ("last", "Só a última parada"), ("off", "Desligado"))
_PIT_KEYS = tuple(k for k, _ in PIT_CHOICES)
MAX_PIT_S = 3599  # acima disso (1 h) o contador deixa de fazer sentido
TAG_SIZES = {"XS": 0.8, "S": 1.0, "M": 1.2, "L": 1.45}  # tamanho das etiquetas (S = o tamanho de sempre)
TAG_GUTTER = 150.0  # largura (unidades de projeto) da faixa à direita do painel onde as etiquetas aparecem


@dataclass(frozen=True)
class TagOpts:
    show: bool = False  # etiquetas ao lado das linhas (a janela ganha uma faixa à direita)
    finish: bool = True  # bandeira quadriculada (terminou)
    black: bool = True  # quadrado preto (desqualificado)
    purple: bool = True  # cronômetro roxo: melhor volta da sessão
    green: bool = True  # cronômetro verde: bateu a própria melhor volta
    pit: str = "both"  # PIT_CHOICES
    size: str = "S"  # tamanho das etiquetas: XS, S, M, L


@dataclass(frozen=True)
class Tag:
    kind: str  # "finish" | "black" | "purple" | "green" | "pit_live" | "pit_last"
    text: str = ""


def gutter_units(opts: "TagOpts") -> float:
    """Largura extra (unidades de projeto) que a janela do Standings reserva para as etiquetas."""
    return TAG_GUTTER * TAG_SIZES.get(opts.size, 1.0) if opts.show else 0.0


def get_tag_options(o: dict) -> TagOpts:
    pit = o.get("tag_pit")
    return TagOpts(o.get("tag_show", False) is True, o.get("tag_finish", True) is not False, o.get("tag_black", True) is not False,
                   o.get("tag_purple", True) is not False, o.get("tag_green", True) is not False,
                   pit if pit in _PIT_KEYS else "both", o.get("tag_size") if o.get("tag_size") in TAG_SIZES else "S")


class PitTimer:
    """Mede quanto tempo cada carro fica nos boxes e guarda a última parada (volta, duração). Zera por sessão."""

    def __init__(self) -> None:
        self._sig: Optional[tuple] = None
        self._start: dict[int, tuple[float, int]] = {}  # idx -> (instante da entrada, volta da parada)
        self._last: dict[int, tuple[int, float]] = {}  # idx -> (volta, duração em s)

    def reset(self) -> None:
        self._sig, self._start, self._last = None, {}, {}

    def update(self, snap: Snapshot) -> "PitTimer":
        sig = (snap.sim, snap.session.track_name, snap.session.session_type)
        if sig != self._sig:
            self.reset()
            self._sig = sig
        t = snap.timestamp
        for c in snap.cars:
            pits = c.status == CarStatus.PITS
            if pits and c.idx not in self._start:
                self._start[c.idx] = (t, (c.laps_completed or 0) + 1)
            elif not pits and c.idx in self._start:
                t0, lap = self._start.pop(c.idx)
                if 0 < t - t0 <= MAX_PIT_S:
                    self._last[c.idx] = (lap, t - t0)
        return self

    def live(self, idx: int, t: float) -> Optional[float]:
        s = self._start.get(idx)
        if s is None:
            return None
        return max(0.0, min(float(MAX_PIT_S), t - s[0]))

    def last(self, idx: int) -> Optional[tuple[int, float]]:
        return self._last.get(idx)


def session_best(snap: Snapshot) -> Optional[float]:
    """Melhor volta de toda a sessão (todas as classes); None se ninguém tem tempo."""
    return min((c.best_lap for c in snap.cars if c.best_lap), default=None)


def tags_for(car, status_tag: str, last_flag: str, overall_best: Optional[float], timer: Optional[PitTimer],
             opts: TagOpts, t: float) -> tuple:
    """Etiquetas do piloto, na ordem em que são desenhadas (da esquerda para a direita)."""
    out: list[Tag] = []
    if opts.finish and status_tag == "FIN":
        out.append(Tag("finish"))
    if opts.black and status_tag == "DSQ":
        out.append(Tag("black"))
    is_best = bool(car.best_lap and overall_best is not None and abs(car.best_lap - overall_best) < 1e-9)
    if opts.purple and is_best:
        out.append(Tag("purple"))
    elif opts.green and last_flag == "pb":
        out.append(Tag("green"))
    if timer is not None and opts.pit != "off":
        live = timer.live(car.idx, t) if opts.pit in ("both", "live") else None
        if live is not None:
            out.append(Tag("pit_live", f"{live:.0f}s"))
        elif opts.pit in ("both", "last"):
            last = timer.last(car.idx)
            if last is not None:
                out.append(Tag("pit_last", f"L{last[0]} {last[1]:.0f}s"))
    return tuple(out)


# ---- movimento das etiquetas (só aritmética; o desenho fica na UI) ------------------------------------------- #
TAG_IN_S = 0.45  # duração da entrada (desliza da direita e ganha opacidade)
TAG_SLIDE = 36.0  # quanto (unidades) ela desliza


def enter_motion(age: float) -> tuple[float, float]:
    """(deslocamento horizontal, negativo = ainda perto da linha; opacidade 0..1) de uma etiqueta que apareceu há `age` segundos."""
    from .animation import ease_out_cubic
    e = ease_out_cubic(max(0.0, min(age / TAG_IN_S, 1.0)))
    return -(1.0 - e) * TAG_SLIDE, e  # nasce na ponta da linha do piloto e desliza para a direita


def pop_scale(age: float) -> float:
    """Escala do cronômetro: salta ao aparecer (passa de 1 e volta), depois fica em 1."""
    import math
    if age <= 0.0 or age >= 0.5:
        return 1.0
    return 1.0 + 0.35 * math.sin(math.pi * age / 0.5)
