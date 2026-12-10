"""Estilo das linhas (Standings e Relative): cores, destaque da minha linha, fundo, temas. Sem Qt.

As opções são lidas direto do dicionário de opções do módulo (mesmas chaves nos dois módulos), então a
janela "Config" e o desenho nunca discordam. Os valores inválidos viram o padrão.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Optional

# nome -> (rótulo, cor)
PALETTE: dict[str, tuple[str, str]] = {
    "gold": ("Dourado", "#f2b01e"),
    "white": ("Branco", "#f4f4f5"),
    "gray": ("Cinza", "#8b8b95"),
    "red": ("Vermelho", "#e10600"),
    "orange": ("Laranja", "#ff7a1a"),
    "yellow": ("Amarelo", "#f5c400"),
    "green": ("Verde", "#14c05a"),
    "cyan": ("Ciano", "#19c3d6"),
    "blue": ("Azul", "#2f6bff"),
    "purple": ("Roxo", "#b06bff"),
    "pink": ("Rosa", "#ff5fa8"),
}
AUTO = "auto"
THEMES = ("dark", "light", "contrast")
THEME_LABELS = {"dark": "Escuro (padrão)", "light": "Claro", "contrast": "Alto contraste"}
ME_STRENGTH_RANGE = (10, 100)
BG_RANGE = (0, 100)
CLASS_SLOTS = 4
# colunas de texto que aceitam cor/fundo próprios, por módulo
COL_KEYS = {"standings": ("name", "best", "last", "gap", "int", "recent", "model"), "relative": ("name", "gap")}
COL_LABELS = {"name": "nome", "best": "melhor volta", "last": "última volta", "gap": "diferença", "int": "intervalo", "recent": "melhor recente", "model": "modelo"}

# trocas do tema (nomes do ui/theme.py)
_THEME_SWAPS = {
    "dark": {},
    "light": {"WHITE": "#16161a", "GRAY": "#4d4d58", "PANEL_ALT": "#e6e6ee"},
    "contrast": {"PANEL_ALT": "#000000", "GRAY": "#d0d0d8"},
}
_COLORBLIND_SWAPS = {"GREEN": "#2aa0ff", "RED": "#ff8a00"}  # verde/vermelho -> azul/laranja


def _choice(v, valid, default):
    return v if v in valid else default


def _int(v, lo, hi, default):
    try:
        return min(max(int(v), lo), hi)
    except (TypeError, ValueError):
        return default


def _color_name(v, default=AUTO):
    return v if (v == AUTO or v in PALETTE) else default


@dataclass(frozen=True)
class RowStyle:
    theme: str = "dark"
    colorblind: bool = False
    me_color: str = "gold"
    me_strength: int = 62  # % de opacidade da cor da minha linha
    zebra: bool = True
    bg_alpha: int = 100  # % do fundo das linhas (0 = sem fundo)
    rivals: bool = False
    rival_color: str = "cyan"
    class_colors: tuple = (AUTO,) * CLASS_SLOTS
    text_colors: tuple = ()  # ((coluna, nome da cor), ...)
    bg_colors: tuple = ()

    # -- cores ----------------------------------------------------------- #
    def me_hex(self) -> str:
        return PALETTE[self.me_color][1]

    def rival_hex(self) -> str:
        return PALETTE[self.rival_color][1]

    def me_alpha(self) -> float:
        return self.me_strength / 100.0

    def text_color(self, key: str) -> Optional[str]:
        name = dict(self.text_colors).get(key, AUTO)
        return PALETTE[name][1] if name in PALETTE else None

    def bg_color(self, key: str) -> Optional[str]:
        name = dict(self.bg_colors).get(key, AUTO)
        return PALETTE[name][1] if name in PALETTE else None

    def row_alpha(self, k: int) -> float:
        """Opacidade do fundo da linha k (a zebra alterna 0,78 e 0,5; sem zebra todas usam 0,78)."""
        base = 0.78 if (k % 2 == 0 or not self.zebra) else 0.5
        return base * self.bg_alpha / 100.0

    def theme_swaps(self) -> dict:
        d = dict(_THEME_SWAPS.get(self.theme, {}))
        if self.colorblind:
            d.update(_COLORBLIND_SWAPS)
        return d

    @property
    def is_default(self) -> bool:
        plain = RowStyle(theme=self.theme, colorblind=self.colorblind, me_color=self.me_color,
                         me_strength=self.me_strength, zebra=self.zebra, bg_alpha=self.bg_alpha,
                         rivals=self.rivals, rival_color=self.rival_color, class_colors=self.class_colors)
        autos = all(n == AUTO for _k, n in self.text_colors + self.bg_colors)
        return plain == RowStyle() and autos


def get_row_style(options: dict, module: str = "standings") -> RowStyle:
    o = options if isinstance(options, dict) else {}
    cls = tuple(_color_name(o.get(f"class_color_{i + 1}")) for i in range(CLASS_SLOTS))
    keys = COL_KEYS.get(module, ())
    text = tuple((k, _color_name(o.get(f"col_color_{k}"))) for k in keys)
    bgs = tuple((k, _color_name(o.get(f"col_bg_{k}"))) for k in keys)
    return RowStyle(
        theme=_choice(o.get("row_theme"), THEMES, "dark"),
        colorblind=o.get("colorblind") is True,
        me_color=_choice(o.get("me_color"), PALETTE, "gold"),
        me_strength=_int(o.get("me_strength"), *ME_STRENGTH_RANGE, 62),
        zebra=o.get("zebra", True) is not False,
        bg_alpha=_int(o.get("bg_alpha"), *BG_RANGE, 100),
        rivals=o.get("rivals") is True,
        rival_color=_choice(o.get("rival_color"), PALETTE, "cyan"),
        class_colors=cls, text_colors=text, bg_colors=bgs)


@contextmanager
def themed(style: RowStyle, theme_module):
    """Troca temporariamente as cores do tema durante o desenho do módulo (e restaura no fim)."""
    swaps = style.theme_swaps()
    saved = {k: getattr(theme_module, k) for k in swaps if hasattr(theme_module, k)}
    for k, v in swaps.items():
        if k in saved:
            setattr(theme_module, k, v)
    try:
        yield
    finally:
        for k, v in saved.items():
            setattr(theme_module, k, v)


def class_color_map(pairs, style: RowStyle) -> dict:
    """Mapa cor original da classe -> cor escolhida. `pairs` = (cor original, posição) de cada carro.
    As classes são numeradas pela posição do melhor carro de cada uma (a classe 1 é a mais rápida)."""
    if all(c == AUTO for c in style.class_colors):
        return {}
    best: dict[str, int] = {}
    for col, pos in pairs:
        if col is not None:
            pos = pos or 10 ** 6
            best[col] = min(pos, best.get(col, pos))
    out = {}
    for rank, col in enumerate(sorted(best, key=lambda k: (best[k], k))):
        if rank < CLASS_SLOTS and style.class_colors[rank] != AUTO:
            out[col] = PALETTE[style.class_colors[rank]][1]
    return out


def neighbours(index: Optional[int], n: int) -> set:
    """Índices vizinhos (acima e abaixo) de `index` numa lista de n linhas."""
    if index is None:
        return set()
    return {i for i in (index - 1, index + 1) if 0 <= i < n}
