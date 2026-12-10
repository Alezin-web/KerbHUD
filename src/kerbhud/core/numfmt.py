"""Formato dos números e textos (Standings e Relative): casas decimais, sinal, texto do líder, nome. Sem Qt."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

DECIMALS = ("auto", "1", "2", "3")
SIGNS = ("auto", "none")
LEADER_TEXTS = {"dash": "—", "lead": "LEAD", "zero": "0", "blank": ""}
LEADER_LABELS = (("dash", "Traço (—)"), ("lead", "LEAD"), ("zero", "Zero (0.000)"), ("blank", "Em branco"))
NAME_CASES = ("normal", "upper", "lower")
NAME_ALIGNS = ("left", "center", "right")
LAP_DECIMALS = (1, 2, 3)
NAME_EXTRA_RANGE = (0, 150)  # unidades a mais na coluna do nome


@dataclass(frozen=True)
class TextFormat:
    gap_decimals: str = "auto"  # auto = 3 casas abaixo de 10 s, 1 acima (Relative: 2 / 1)
    gap_sign: str = "auto"  # auto = com +/- ; none = só o número
    lap_decimals: int = 3  # casas do tempo de volta (melhor / última)
    leader_text: str = "dash"  # o que aparece na linha do líder no lugar do tempo
    name_case: str = "normal"
    name_align: str = "left"
    name_extra: int = 0  # largura extra da coluna do nome
    int_decimals: str = "same"  # intervalo (para o da frente): "same" = igual à diferença, ou auto/1/2/3
    int_sign: str = "same"
    int_leader: str = "same"

    @property
    def is_default(self) -> bool:
        return self == TextFormat()


def get_text_format(options: dict) -> TextFormat:
    o = options if isinstance(options, dict) else {}

    def pick(key, valid, default):
        v = o.get(key, default)
        v = str(v) if isinstance(v, int) and not isinstance(v, bool) and "1" in valid else v
        return v if v in valid else default

    try:
        lap = int(o.get("lap_decimals", 3))
    except (TypeError, ValueError):
        lap = 3
    try:
        extra = min(max(int(o.get("name_extra", 0)), NAME_EXTRA_RANGE[0]), NAME_EXTRA_RANGE[1])
    except (TypeError, ValueError):
        extra = 0
    return TextFormat(pick("gap_decimals", DECIMALS, "auto"), pick("gap_sign", SIGNS, "auto"),
                      lap if lap in LAP_DECIMALS else 3, pick("leader_text", tuple(LEADER_TEXTS), "dash"),
                      pick("name_case", NAME_CASES, "normal"), pick("name_align", NAME_ALIGNS, "left"), extra,
                      pick("int_decimals", ("same",) + DECIMALS, "same"), pick("int_sign", ("same",) + SIGNS, "same"),
                      pick("int_leader", ("same",) + tuple(LEADER_TEXTS), "same"))


def for_interval(tf: TextFormat) -> TextFormat:
    """Formato do intervalo (coluna Int): mesmas regras da diferença, a não ser onde a pessoa escolheu outro."""
    return replace(tf, gap_decimals=tf.gap_decimals if tf.int_decimals == "same" else tf.int_decimals,
                   gap_sign=tf.gap_sign if tf.int_sign == "same" else tf.int_sign,
                   leader_text=tf.leader_text if tf.int_leader == "same" else tf.int_leader)


def _strip(text: str, tf: TextFormat) -> str:
    return text.lstrip("+-") if tf.gap_sign == "none" else text


def gap(seconds: Optional[float], laps: int, tf: TextFormat) -> str:
    """Diferença no Standings: "+0.123", "+12.3", "+1:05.2" ou "+2L"."""
    if laps > 0:
        return _strip(f"+{laps}L", tf)
    if seconds is None:
        return "—"
    s = max(0.0, seconds)
    if tf.gap_decimals == "auto":
        if s < 10:
            text = f"+{s:.3f}"
        elif s < 100:
            text = f"+{s:.1f}"
        else:
            m, sec = divmod(s, 60)
            text = f"+{int(m)}:{sec:04.1f}"
    else:
        d = int(tf.gap_decimals)
        if s < 100:
            text = f"+{s:.{d}f}"
        else:
            m, sec = divmod(s, 60)
            text = f"+{int(m)}:{sec:0{3 + d}.{d}f}"
    return _strip(text, tf)


def relative_gap(seconds: float, side: str, tf: TextFormat) -> str:
    """Diferença no Relative: "-1.23" (à frente) / "+0.87" (atrás)."""
    sign = "-" if side == "ahead" else "+"
    d = int(tf.gap_decimals) if tf.gap_decimals != "auto" else (1 if seconds >= 10 else 2)
    return ("" if tf.gap_sign == "none" else sign) + f"{seconds:.{d}f}"


def laptime(seconds: Optional[float], decimals: int = 3) -> str:
    if seconds is None or seconds <= 0:
        return "—"
    m = int(seconds // 60)
    return f"{m}:{seconds - 60 * m:0{3 + decimals}.{decimals}f}"


def leader(tf: TextFormat) -> str:
    if tf.leader_text == "zero":
        d = 3 if tf.gap_decimals == "auto" else int(tf.gap_decimals)
        return _strip(f"+{0:.{d}f}", tf)
    return LEADER_TEXTS[tf.leader_text]


def name_case(name: str, case: str) -> str:
    return name.upper() if case == "upper" else name.lower() if case == "lower" else name
