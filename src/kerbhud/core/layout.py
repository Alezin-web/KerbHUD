"""Layouts de módulos: modelo, geometria, presets e persistência (sem Qt).

As posições são salvas como FRAÇÕES da tela (x, y, largura, altura entre 0 e 1)
junto com o nome do monitor. Assim o layout continua coerente se a resolução
mudar ou se o monitor não existir mais (cai no principal).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

#: módulos criados depois de muitos layouts já salvos: nesses layouts começam escondidos (a pessoa liga no menu)
NEW_HIDDEN = ("weather", "forecast", "stint", "slipwheels", "wind", "brakes", "engine", "notes", "laps", "pitlimiter")
SCHEMA_VERSION = 6  # 2/3: Standings/Relative legíveis; 4: escala de texto fixa (Standings/Inputs); 5/6: variação de iRating no Standings (`migrate_layout`)
GRID = 8  # px do snap


@dataclass(frozen=True)
class ModuleSpec:
    id: str
    title: str
    design_w: int  # tamanho de projeto: o conteúdo é desenhado nessa grade e escalado
    design_h: int
    min_w: int = 120
    min_h: int = 40


# Janelas de apoio: não aparecem nas listas (o piloto só vê o módulo principal); ligam/desligam junto com ele.
# "spotter_right" é a cápsula da direita quando o SPOTTER está no modo "separados".
COMPANIONS: dict[str, str] = {"spotter_right": "spotter"}
HIDDEN_MODULES = frozenset(COMPANIONS)

MODULES: dict[str, ModuleSpec] = {m.id: m for m in (
    ModuleSpec("standings", "STANDINGS", 1158, 624, 540, 260),
    ModuleSpec("relative", "RELATIVE", 650, 280, 360, 150),
    ModuleSpec("inputs", "INPUTS", 620, 112, 310, 56),
    ModuleSpec("telemetry", "TELEMETRIA", 640, 200, 280, 100),
    ModuleSpec("trackmap", "TRACK MAP", 360, 300, 160, 140),
    ModuleSpec("fuel", "COMBUSTÍVEL", 580, 330, 300, 190),
    ModuleSpec("damage", "CAR DAMAGE", 220, 290, 130, 100),
    ModuleSpec("tires", "PNEUS", 330, 240, 150, 105),
    ModuleSpec("spotter", "SPOTTER", 300, 190, 50, 60),
    ModuleSpec("spotter_right", "SPOTTER DIREITO", 54, 190, 50, 60),  # janela de apoio do SPOTTER no modo "separados"
    ModuleSpec("radar", "RADAR", 240, 240, 140, 140),
    ModuleSpec("delta", "DELTA", 360, 190, 220, 120),
    ModuleSpec("gforce", "CÍRCULO DE ATRITO", 240, 240, 140, 140),
    ModuleSpec("pace", "RITMO", 360, 150, 240, 100),
    ModuleSpec("pit", "ESTIMATIVA DE PIT", 360, 200, 240, 140),
    ModuleSpec("rivals", "RIVAIS", 520, 230, 340, 120),
    ModuleSpec("saver", "ECONOMIA DE COMBUSTÍVEL", 340, 200, 230, 140),
    ModuleSpec("weather", "CLIMA", 360, 92, 240, 62),
    ModuleSpec("forecast", "PREVISÃO DO TEMPO", 360, 110, 240, 73),
    ModuleSpec("wind", "CLIMA E VENTO", 220, 400, 80, 30),
    ModuleSpec("brakes", "FREIOS", 320, 420, 160, 110),
    ModuleSpec("engine", "MOTOR + HÍBRIDO", 320, 370, 160, 60),
    ModuleSpec("notes", "NOTAS DE PISTA", 420, 200, 200, 60),
    ModuleSpec("laps", "HISTÓRICO DE VOLTAS", 596, 268, 220, 60),
    ModuleSpec("pitlimiter", "LIMITADOR DE PIT", 300, 150, 150, 75),
    ModuleSpec("stint", "STINT", 340, 240, 226, 160),
    ModuleSpec("slipwheels", "SLIP ANGLE", 300, 124, 200, 83),
    ModuleSpec("digflag", "DIGFLAG", 240, 240, 110, 110),
    ModuleSpec("status", "INDICADORES", 240, 108, 160, 72),
)}


def design_size(module_id: str, options: dict) -> tuple[float, float]:
    """Tamanho de projeto do módulo; Standings e Relative variam com as opções (linhas/colunas)."""
    if module_id == "standings":
        from .standings import standings_design_size
        return standings_design_size(options)
    if module_id == "relative":
        from .relative import relative_design_size
        return relative_design_size(options)
    if module_id == "status":
        from .indicators import indicators_design_size
        return indicators_design_size(options)
    if module_id == "stint":
        from .stint import stint_design_size
        return stint_design_size(options)
    if module_id == "laps":
        from .lapbook import lapbook_design_size
        return lapbook_design_size(options)
    if module_id == "notes":
        from .tracknotes import notes_design_size
        return notes_design_size(options)
    if module_id == "engine":
        from .powertrain import powertrain_design_size
        return powertrain_design_size(options)
    if module_id == "brakes":
        from .brakes import brakes_design_size
        return brakes_design_size(options)
    if module_id == "wind":
        from .windmon import windmon_design_size
        return windmon_design_size(options)
    if module_id in ("weather", "forecast"):
        from .weather import FORECAST_DESIGN, WEATHER_DESIGN
        return FORECAST_DESIGN if module_id == "forecast" else WEATHER_DESIGN
    if module_id == "damage":
        from .damage import damage_design_size
        return damage_design_size(options)
    if module_id == "tires":
        from .tireview import tires_design_size
        return tires_design_size(options)
    if module_id == "fuel":
        from .fuel import fuel_design_size
        return fuel_design_size(options)
    if module_id in ("spotter", "spotter_right"):
        from .spotter import spotter_design_size
        return spotter_design_size(options, companion=module_id == "spotter_right")
    spec = MODULES[module_id]
    return float(spec.design_w), float(spec.design_h)


#: módulos cuja janela acompanha a mudança do tamanho de projeto quando uma opção (colunas, visual) é trocada
REFIT_MODULES = ("standings", "damage", "tires", "status", "stint", "relative", "wind", "brakes", "engine", "notes", "laps")
#: escala mínima (pixels por unidade de desenho) ao trocar para um visual que precisa de letras grandes
REFIT_MIN_SCALE = {("damage", "text"): 0.8}


def refit_size(module_id: str, old_options: dict, new_options: dict, w: float, h: float,
               fixed_scale_px: float = 1.0) -> Optional[tuple[float, float]]:
    """Novo tamanho (px) da janela depois de uma opção mudar o tamanho de projeto, mantendo o tamanho do texto:
    a janela EXPANDE (ou encolhe) em vez de cortar colunas. None = nada a fazer.

    * Standings (texto de tamanho fixo): só a largura muda, na escala do texto (a altura é a pessoa quem escolhe).
    * Demais (Car Damage, Pneus): o desenho cabe na janela, então ela segue o formato do novo desenho na mesma escala;
      alguns visuais têm escala mínima (Car Damage em texto) para as letras não ficarem miúdas."""
    if module_id not in REFIT_MODULES:
        return None
    odw, odh = design_size(module_id, old_options)
    ndw, ndh = design_size(module_id, new_options)
    fo, fn = _size_factor(module_id, old_options), _size_factor(module_id, new_options)
    if (odw, odh, fo) == (ndw, ndh, fn):
        return None
    if module_id in FIXED_SCALE_MODULES:
        return (max(w + (ndw - odw) * fixed_scale_px, 1.0), h) if ndw != odw else None
    s = min(w / odw, h / odh) / fo  # escala "de base" (sem o Tamanho %); o novo tamanho aplica o Tamanho % novo
    mode = new_options.get("view") if isinstance(new_options, dict) else None
    s = max(s, REFIT_MIN_SCALE.get((module_id, mode), 0.0))
    spec = MODULES[module_id]
    return max(ndw * s * fn, float(spec.min_w)), max(ndh * s * fn, float(spec.min_h))


def _size_factor(module_id: str, options: dict) -> float:
    """Opção "Tamanho (%)" (Clima e Vento): a janela cresce/encolhe junto, com o mesmo desenho."""
    if module_id == "wind":
        from .windmon import size_factor
        return size_factor(options)
    return 1.0


def refit_offset(module_id: str, old_options: dict, new_options: dict, w: float, h: float) -> tuple[float, float]:
    """Deslocamento (px) da janela para o painel não sair do lugar quando o espaço reservado à esquerda/em cima muda
    (faixas do aviso do Relative: ficam fora do painel, na margem transparente da janela)."""
    if module_id != "relative":
        return 0.0, 0.0
    from .alerts import alert_reserve
    from .relative import get_relative_options
    ol, ot, _r, _b = alert_reserve(get_relative_options(old_options).extra.alert)
    nl, nt, _r2, _b2 = alert_reserve(get_relative_options(new_options).extra.alert)
    if (ol, ot) == (nl, nt):
        return 0.0, 0.0
    odw, odh = design_size(module_id, old_options)
    s = min(w / odw, h / odh)
    return -(nl - ol) * s, -(nt - ot) * s


HUG_MODULES = ("status",)  # a moldura abraça o desenho (janelas salvas com outra proporção são ajustadas ao abrir)


def hug_size(module_id: str, options: dict, w: float, h: float) -> Optional[tuple[float, float]]:
    """Tamanho (px) da janela com a proporção exata do desenho, na mesma escala (a moldura não sobra). None = nada a fazer."""
    if module_id not in HUG_MODULES or w <= 0 or h <= 0:
        return None
    dw, dh = design_size(module_id, options)
    s = min(w / dw, h / dh)
    nw, nh = max(dw * s, 1.0), max(dh * s, 1.0)
    return None if abs(nw - w) < 1.5 and abs(nh - h) < 1.5 else (nw, nh)


#: Módulos com TAMANHO DE TEXTO FIXO: redimensionar a janela muda a área visível (mais/menos linhas e colunas,
#: gráfico mais longo), nunca o tamanho do texto. O tamanho do texto é `options["scale"]`.
FIXED_SCALE_MODULES = ("standings", "inputs")
SCREEN_ASPECT = 16 / 9


def natural_scale(module_id: str, rect: tuple, options: dict) -> float:
    """Escala (fração da LARGURA DA TELA por unidade de desenho) que a janela `rect` tinha no modo antigo,
    em que o conteúdo era ajustado à janela. Usada para que layouts existentes fiquem com o mesmo texto."""
    dw, dh = design_size(module_id, options)
    _fx, _fy, fw, fh = rect
    return min(fw / dw, fh / (dh * SCREEN_ASPECT))


@dataclass(frozen=True)
class ScreenInfo:
    name: str
    x: int
    y: int
    w: int
    h: int


@dataclass
class ModuleState:
    visible: bool = True
    rect: tuple = (0.0, 0.0, 0.2, 0.2)  # fx, fy, fw, fh
    screen: Optional[str] = None
    opacity: float = 1.0
    options: dict = field(default_factory=dict)  # reservado para canais/cores dos módulos


@dataclass
class Layout:
    name: str
    modules: dict[str, ModuleState]
    always_on_top: bool = True
    version: int = SCHEMA_VERSION

    def to_dict(self) -> dict:
        return {
            "version": self.version, "name": self.name, "always_on_top": self.always_on_top,
            "modules": {
                mid: {"visible": s.visible, "rect": [round(v, 5) for v in s.rect], "screen": s.screen,
                      "opacity": round(s.opacity, 3), "options": s.options}
                for mid, s in self.modules.items()
            },
        }

    @staticmethod
    def from_dict(d: dict, fallback: Optional["Layout"] = None) -> "Layout":
        """Valida e normaliza. Módulos ausentes/ inválidos vêm do `fallback`/padrão."""
        if not isinstance(d, dict) or not isinstance(d.get("name"), str) or not d["name"].strip():
            raise ValueError("layout sem nome")
        base = fallback or preset_corrida()
        mods: dict[str, ModuleState] = {}
        raw = d.get("modules") if isinstance(d.get("modules"), dict) else {}
        for mid in MODULES:
            r = raw.get(mid)
            default = base.modules[mid]
            if not isinstance(r, dict):  # módulo novo que o layout salvo não conhece: começa escondido (não cobre o que já está lá)
                mods[mid] = ModuleState(default.visible and mid not in NEW_HIDDEN, default.rect, default.screen, default.opacity, {})
                continue
            rect = r.get("rect")
            try:
                fx, fy, fw, fh = (float(v) for v in rect)
                if not all(map(_finite, (fx, fy, fw, fh))):
                    raise ValueError
            except (TypeError, ValueError):
                fx, fy, fw, fh = default.rect
            fw, fh = min(max(fw, 0.02), 1.0), min(max(fh, 0.02), 1.0)
            fx, fy = min(max(fx, 0.0), 1.0 - fw), min(max(fy, 0.0), 1.0 - fh)
            try:
                op = min(max(float(r.get("opacity", 1.0)), 0.1), 1.0)
            except (TypeError, ValueError):
                op = 1.0
            scr = r.get("screen")
            mods[mid] = ModuleState(
                visible=bool(r.get("visible", True)), rect=(fx, fy, fw, fh),
                screen=scr if isinstance(scr, str) else None, opacity=op,
                options=r.get("options") if isinstance(r.get("options"), dict) else {},
            )
        try:
            version = int(d.get("version", 1))
        except (TypeError, ValueError):
            version = 1
        return Layout(name=d["name"].strip(), modules=mods, always_on_top=bool(d.get("always_on_top", True)),
                      version=version)


def _finite(v: float) -> bool:
    return v == v and abs(v) != float("inf")


# --------------------------------------------------------------------------- #
# Geometria
# --------------------------------------------------------------------------- #
def _pick_screen(name: Optional[str], screens: list[ScreenInfo], primary: Optional[str]) -> ScreenInfo:
    if not screens:
        raise ValueError("nenhuma tela")
    for s in screens:
        if name and s.name == name:
            return s
    for s in screens:
        if s.name == primary:
            return s
    return screens[0]


pick_screen = _pick_screen

MIXED = "__mixed__"  # janelas espalhadas em monitores diferentes


def layout_screen(layout: "Layout") -> Optional[str]:
    """Monitor em que o layout está: None = o principal do Windows; um nome = esse monitor; MIXED = misturado."""
    names = {st.screen for st in layout.modules.values()}
    return next(iter(names)) if len(names) == 1 else MIXED


def set_layout_screen(layout: "Layout", name: Optional[str]) -> None:
    """Leva TODAS as janelas do layout para o monitor `name` (None = o principal do Windows, sempre). As posições são
    frações do monitor, então a disposição relativa se mantém."""
    for st in layout.modules.values():
        st.screen = name


def monitor_choices(screens: list["ScreenInfo"], primary: Optional[str]) -> list[tuple[Optional[str], str]]:
    """(valor, rótulo) das opções do menu "Monitor da overlay": primeiro o principal do Windows, depois cada monitor."""
    out: list[tuple[Optional[str], str]] = [(None, "Principal do Windows (padrão)")]
    for i, s in enumerate(screens, start=1):
        label = f"{i}: {s.name.replace(chr(92), '').lstrip('.')} ({s.w}x{s.h})"
        out.append((s.name, label + (" ★" if s.name == primary else "")))
    return out


def rect_to_pixels(state: ModuleState, spec: ModuleSpec, screens: list[ScreenInfo],
                   primary: Optional[str] = None) -> tuple[int, int, int, int]:
    """Fração -> pixels absolutos, garantindo tamanho mínimo e módulo dentro da tela."""
    s = _pick_screen(state.screen, screens, primary)
    fx, fy, fw, fh = state.rect
    w = int(round(fw * s.w)); h = int(round(fh * s.h))
    w = min(max(w, spec.min_w), s.w); h = min(max(h, spec.min_h), s.h)
    x = int(round(s.x + fx * s.w)); y = int(round(s.y + fy * s.h))
    x = min(max(x, s.x), s.x + s.w - w); y = min(max(y, s.y), s.y + s.h - h)
    return x, y, w, h


def pixels_to_rect(px: tuple[int, int, int, int], screens: list[ScreenInfo]) -> tuple[tuple, str]:
    """Pixels absolutos -> (fração, nome do monitor com maior interseção)."""
    x, y, w, h = px

    def overlap(s: ScreenInfo) -> int:
        ox = max(0, min(x + w, s.x + s.w) - max(x, s.x))
        oy = max(0, min(y + h, s.y + s.h) - max(y, s.y))
        return ox * oy

    s = max(screens, key=lambda sc: (overlap(sc), -abs(sc.x - x)))
    fw, fh = w / s.w, h / s.h
    fx, fy = (x - s.x) / s.w, (y - s.y) / s.h
    fw, fh = min(max(fw, 0.0), 1.0), min(max(fh, 0.0), 1.0)
    fx, fy = min(max(fx, 0.0), 1.0 - fw), min(max(fy, 0.0), 1.0 - fh)
    return (fx, fy, fw, fh), s.name


def snap(v: float, grid: int = GRID) -> int:
    return int(round(v / grid) * grid)


def compute_drag(mode: str, start: tuple[int, int, int, int], dx: int, dy: int,
                 min_size: tuple[int, int], grid: Optional[int] = GRID) -> tuple[int, int, int, int]:
    """Calcula o novo (x, y, w, h) durante arraste/redimensionamento.

    mode: "move" ou combinação de "l", "r", "t", "b" (bordas arrastadas).
    grid: None desliga o snap (ex.: segurando Alt).
    """
    x1, y1 = start[0], start[1]
    x2, y2 = start[0] + start[2], start[1] + start[3]
    mw, mh = min_size
    if mode == "move":
        x1 += dx; x2 += dx; y1 += dy; y2 += dy
        if grid:
            sx = snap(x1, grid) - x1; sy = snap(y1, grid) - y1
            x1 += sx; x2 += sx; y1 += sy; y2 += sy
        return x1, y1, x2 - x1, y2 - y1
    if "l" in mode:
        x1 += dx
    if "r" in mode:
        x2 += dx
    if "t" in mode:
        y1 += dy
    if "b" in mode:
        y2 += dy
    if grid:
        if "l" in mode: x1 = snap(x1, grid)
        if "r" in mode: x2 = snap(x2, grid)
        if "t" in mode: y1 = snap(y1, grid)
        if "b" in mode: y2 = snap(y2, grid)
    if x2 - x1 < mw:
        if "l" in mode: x1 = x2 - mw
        else: x2 = x1 + mw
    if y2 - y1 < mh:
        if "t" in mode: y1 = y2 - mh
        else: y2 = y1 + mh
    return x1, y1, x2 - x1, y2 - y1


def scale_about_topleft(px: tuple[int, int, int, int], factor: float,
                        min_size: tuple[int, int]) -> tuple[int, int, int, int]:
    """Redimensiona mantendo a proporção (roda do mouse no modo de edição)."""
    x, y, w, h = px
    f = max(factor, min_size[0] / w, min_size[1] / h)
    return x, y, int(round(w * f)), int(round(h * f))


def hit_test(px: int, py: int, w: int, h: int, margin: int = 10) -> str:
    """Região do mouse dentro da janela: "move" ou bordas ("l", "tr", ...)."""
    mode = ""
    if py <= margin: mode += "t"
    elif py >= h - margin: mode += "b"
    if px <= margin: mode += "l"
    elif px >= w - margin: mode += "r"
    return mode or "move"


# --------------------------------------------------------------------------- #
# Migração de layouts salvos
# --------------------------------------------------------------------------- #
LEGIBLE_WIDTH = {"standings": 0.53, "relative": 0.32}  # fração da largura da tela (16:9) para texto confortável


def fit_height(module_id: str, fw: float, options: dict, screen_aspect: float = 16 / 9) -> float:
    """Altura (fração da tela) que mantém a proporção do desenho do módulo para a largura `fw`."""
    dw, dh = design_size(module_id, options)
    return fw * screen_aspect / (dw / dh)


def migrate_layout(layout: Layout) -> bool:
    """Leva um layout salvo por uma versão antiga ao formato atual (roda uma vez por layout).

    1. Standings e Relative recebem o tamanho legível (a janela de layouts antigos ficou pequena para o
       desenho atual), mantendo a posição do canto superior esquerdo; tamanhos maiores são mantidos.
    2. Standings e Inputs passam a ter TEXTO DE TAMANHO FIXO: gravamos em `options["scale"]` o tamanho que
       eles têm hoje, então nada muda visualmente; a partir daí redimensionar não mexe no texto.
    """
    if layout.version >= SCHEMA_VERSION:
        return False
    old = layout.version
    for mid, target in LEGIBLE_WIDTH.items():
        st = layout.modules.get(mid)
        if st is None:
            continue
        fx, fy, fw, _fh = st.rect
        nfw = min(max(fw, target), 1.0)
        nfh = min(fit_height(mid, nfw, st.options), 1.0)
        st.rect = (min(max(fx, 0.0), 1.0 - nfw), min(max(fy, 0.0), 1.0 - nfh), nfw, nfh)
    _avoid_overlap(layout)
    for mid in FIXED_SCALE_MODULES:
        st = layout.modules.get(mid)
        if st is not None and not isinstance(st.options.get("scale"), (int, float)):
            st.options["scale"] = round(natural_scale(mid, st.rect, st.options), 9)
    if old < 6:  # variação de iRating no Standings (ligada por padrão): a janela ganha a coluna nova, sem cortar nenhuma
        st = layout.modules.get("standings")
        if st is not None:
            was_on = st.options.pop("show_ir_delta", None) is True  # 5 = só em versões de teste
            k = st.options.get("scale")
            if not was_on and isinstance(k, (int, float)) and k > 0:
                from .standings import IR_DELTA_W, get_standings_options
                fx, fy, fw, fh = st.rect
                if get_standings_options(st.options).show_ir_delta:
                    nfw = min(fw + IR_DELTA_W * get_standings_options(st.options).driver_factor * k, 1.0)
                    st.rect = (min(fx, 1.0 - nfw), fy, nfw, fh)
    layout.version = SCHEMA_VERSION
    return True


def _avoid_overlap(layout: Layout) -> None:
    """Se o Standings ampliado passou a cobrir o Relative, empurra o Relative para baixo dele."""
    a, b = layout.modules.get("standings"), layout.modules.get("relative")
    if a is None or b is None or not (a.visible and b.visible):
        return
    ax, ay, aw, ah = a.rect
    bx, by, bw, bh = b.rect
    horizontal = ax < bx + bw and bx < ax + aw
    vertical = ay < by + bh and by < ay + ah
    if horizontal and vertical:
        b.rect = (bx, min(ay + ah + 0.01, 1.0 - bh), bw, bh)


# --------------------------------------------------------------------------- #
# Presets
# --------------------------------------------------------------------------- #
def _layout(name: str, vis: dict[str, bool], rects: dict[str, tuple],
            options: Optional[dict[str, dict]] = None) -> Layout:
    options = options or {}
    layout = Layout(name, {mid: ModuleState(vis.get(mid, False), rects[mid], options=dict(options.get(mid, {})))
                           for mid in MODULES})
    for mid in FIXED_SCALE_MODULES:
        st = layout.modules[mid]
        st.options.setdefault("scale", round(natural_scale(mid, st.rect, st.options), 9))
    return layout


# Corrida (1º uso): tudo agrupado num canto da tela (esquerda, ~43% da largura), cada módulo no seu tamanho MÍNIMO
# (o menor que ele pode ter; tests/test_layout_presets confere), sem sobreposição.
_R_CORRIDA = {
    "status": (0.3865, 0.4780, 0.0833, 0.0667),
    "standings": (0.0042, 0.0279, 0.3125, 0.3093),
    "fuel": (0.0042, 0.3409, 0.1740, 0.1759),
    "tires": (0.1802, 0.3409, 0.1359, 0.1759),
    "damage": (0.3182, 0.3409, 0.0677, 0.1583),
    "relative": (0.0042, 0.5205, 0.1875, 0.1435),
    "rivals": (0.1938, 0.5205, 0.1771, 0.1389),
    "pit": (0.0042, 0.6677, 0.1313, 0.1296),
    "saver": (0.1375, 0.6677, 0.1240, 0.1296),
    "weather": (0.3865, 0.3409, 0.1250, 0.0574),
    "forecast": (0.3865, 0.4000, 0.1250, 0.0676),
    "wind": (0.6400, 0.1100, 0.1146, 0.3500),
    "brakes": (0.7600, 0.1100, 0.1667, 0.3900),
    "engine": (0.7600, 0.5100, 0.1667, 0.3400),
    "notes": (0.3900, 0.0600, 0.2188, 0.1500),
    "laps": (0.3900, 0.2200, 0.3104, 0.2500),
    "pitlimiter": (0.4300, 0.4800, 0.1563, 0.1389),
    "stint": (0.5200, 0.0279, 0.1177, 0.1481),
    "slipwheels": (0.6500, 0.0279, 0.1042, 0.0768),
    "trackmap": (0.2635, 0.6677, 0.0875, 0.1296),
    "radar": (0.3531, 0.6677, 0.0729, 0.1296),
    "gforce": (0.0042, 0.8011, 0.0729, 0.1296),
    "delta": (0.0792, 0.8011, 0.1182, 0.1111),
    "digflag": (0.1995, 0.8011, 0.0573, 0.1019),
    "pace": (0.2589, 0.8011, 0.1250, 0.0926),
    "spotter": (0.3859, 0.8011, 0.0495, 0.0556),
    "inputs": (0.0042, 0.9344, 0.1615, 0.0519),
    "spotter_right": (0.4354, 0.8011, 0.0281, 0.0556),
    "telemetry": (0.4042, 0.6220, 0.4000, 0.2000),
}

# Treino e Telemetria: espalhados pela tela, sem sobreposição.
_R_AMPLO = {
    "standings": (0.010, 0.07, 0.547, 0.5240), "relative": (0.010, 0.615, 0.320, 0.2451),
    "inputs": (0.360, 0.880, 0.280, 0.090), "telemetry": (0.300, 0.62, 0.40, 0.20),
    "trackmap": (0.800, 0.10, 0.19, 0.30), "status": (0.425, 0.005, 0.120, 0.096),
    "fuel": (0.715, 0.42, 0.275, 0.278), "damage": (0.715, 0.70, 0.12, 0.28),
    "tires": (0.835, 0.70, 0.155, 0.27), "spotter": (0.545, 0.43, 0.152, 0.17),
    "spotter_right": (0.670, 0.43, 0.027, 0.17),
    "radar": (0.67, 0.02, 0.12, 0.213), "digflag": (0.575, 0.03, 0.09, 0.16),
    "delta": (0.34, 0.62, 0.20, 0.18), "gforce": (0.55, 0.62, 0.10, 0.18), "pace": (0.34, 0.83, 0.18, 0.12),
    "rivals": (0.52, 0.80, 0.195, 0.165), "pit": (0.545, 0.24, 0.12, 0.18), "saver": (0.67, 0.24, 0.11, 0.18),
    "weather": (0.36, 0.30, 0.18, 0.07),
    "forecast": (0.36, 0.38, 0.18, 0.08),
    "wind": (0.86, 0.10, 0.1146, 0.35),
    "brakes": (0.70, 0.10, 0.1667, 0.39),
    "engine": (0.70, 0.50, 0.1667, 0.34),
    "notes": (0.39, 0.06, 0.2188, 0.15),
    "laps": (0.39, 0.22, 0.3104, 0.25),
    "pitlimiter": (0.43, 0.48, 0.1563, 0.1389),
    "stint": (0.36, 0.46, 0.12, 0.15),
    "slipwheels": (0.24, 0.46, 0.10, 0.08),
}


def preset_corrida() -> Layout:
    return _layout("Corrida", {"standings": True, "relative": True, "inputs": True,
                               "trackmap": True, "fuel": True, "damage": True, "tires": True, "spotter": True,
                               "radar": True, "digflag": True, "status": True, "delta": True, "gforce": True, "pace": True, "pit": True, "saver": True, "rivals": True, "weather": True, "forecast": True}, _R_CORRIDA)


def preset_treino() -> Layout:
    r = dict(_R_AMPLO)
    r.update({"relative": (0.010, 0.10, 0.320, 0.2451), "telemetry": (0.300, 0.66, 0.40, 0.18),
              "inputs": (0.010, 0.60, 0.280, 0.090),
              "delta": (0.36, 0.10, 0.20, 0.18), "gforce": (0.72, 0.45, 0.10, 0.18),
              "status": (0.72, 0.64, 0.11, 0.088)})
    return _layout("Treino", {"relative": True, "inputs": True, "telemetry": True,
                              "trackmap": True, "tires": True, "digflag": True, "status": True, "delta": True, "gforce": True, "weather": True, "forecast": True}, r)


def preset_telemetria() -> Layout:
    r = dict(_R_AMPLO)
    r.update({"telemetry": (0.250, 0.72, 0.50, 0.26), "inputs": (0.300, 0.56, 0.400, 0.128),
              "trackmap": (0.800, 0.05, 0.19, 0.30), "damage": (0.72, 0.40, 0.12, 0.28),
              "tires": (0.86, 0.42, 0.136, 0.18)})
    return _layout("Telemetria", {"telemetry": True, "inputs": True, "trackmap": True, "damage": True,
                                  "tires": True, "status": True}, r)


def preset_broadcast() -> Layout:
    r = dict(_R_AMPLO)
    r.update({"standings": (0.010, 0.06, 0.547, 0.7256), "trackmap": (0.780, 0.06, 0.21, 0.34),
              "status": (0.68, 0.55, 0.11, 0.088)})
    return _layout("Broadcast", {"standings": True, "trackmap": True, "digflag": True, "status": True}, r,
                   options={"standings": {"top_rows": 5, "around_rows": 9, "other_top": 2, "other_around": 2}})


PRESETS = (preset_corrida, preset_treino, preset_telemetria, preset_broadcast)


# --------------------------------------------------------------------------- #
# Persistência
# --------------------------------------------------------------------------- #
MAX_IMPORT_BYTES = 1_000_000  # um layout tem poucos KB; mais que isso não é um layout
_BAD = re.compile(r"[^\w \-]", re.UNICODE)


def slug(name: str) -> str:
    s = _BAD.sub("", name).strip().replace(" ", "_")[:60]
    if not s or set(s) <= {"."}:
        raise ValueError("nome de layout inválido")
    return s


#: layout que os zips de TESTE trazem (fica ativo na 1ª abertura); não vai nos zips oficiais
TEST_LAYOUT_FILE = Path(__file__).resolve().parents[3] / "config" / "layout-de-teste.json"


class LayoutStore:
    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._state = self.dir.parent / "state.json"

    def _path(self, name: str) -> Path:
        return self.dir / f"{slug(name)}.json"

    def ensure_defaults(self) -> None:
        """Cria os presets que faltam. Nunca sobrescreve arquivos do usuário."""
        for make in PRESETS:
            lay = make()
            if not self._path(lay.name).exists():
                self.save(lay)

    def reset_defaults(self) -> None:
        """Restaura os 4 layouts padrão (sobrescreve só os que têm o nome dos presets)."""
        for make in PRESETS:
            self.save(make())
        if TEST_LAYOUT_FILE.exists():
            self.install_test_layout(TEST_LAYOUT_FILE, force=True)

    def install_test_layout(self, path: Path, force: bool = False) -> Optional[str]:
        """BUILDS DE TESTE: o layout que vem junto (`config/layout-de-teste.json`) vira o ativo. Só instala de novo
        quando o arquivo que veio no zip MUDA (ou com `force`); as mudanças que a pessoa fizer nele ficam. Os zips
        oficiais não trazem esse arquivo. Devolve o nome instalado (ou None)."""
        import hashlib
        p = Path(path)
        try:
            raw = p.read_bytes()
        except OSError:
            return None
        stamp = self.dir / ".layout-de-teste.sha1"
        digest = hashlib.sha1(raw).hexdigest()
        try:
            if not force and stamp.read_text(encoding="utf-8").strip() == digest:
                return None
        except OSError:
            pass
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("modules"), dict):
                return None
            lay = Layout.from_dict(data)
        except (ValueError, TypeError, KeyError, AttributeError):
            return None
        migrate_layout(lay)
        self.save(lay)
        self.set_active(lay.name)
        stamp.write_text(digest, encoding="utf-8")
        return lay.name

    def list_names(self) -> list[str]:
        names = []
        for p in sorted(self.dir.glob("*.json")):
            try:
                names.append(json.loads(p.read_text(encoding="utf-8"))["name"])
            except (OSError, ValueError, KeyError, TypeError):
                continue  # arquivo corrompido não derruba a lista
        order = [make().name for make in PRESETS]
        return sorted(names, key=lambda n: (order.index(n) if n in order else len(order), n.lower()))

    def load(self, name: str) -> Layout:
        data = json.loads(self._path(name).read_text(encoding="utf-8"))
        layout = Layout.from_dict(data)
        if migrate_layout(layout):
            self.save(layout)  # grava já migrado: a migração acontece uma única vez
        return layout

    def save(self, layout: Layout) -> None:
        path = self._path(layout.name)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(layout.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)  # escrita atômica

    def delete(self, name: str) -> None:
        self._path(name).unlink(missing_ok=True)

    def duplicate(self, src: str, new_name: str) -> Layout:
        lay = self.load(src)
        lay.name = new_name.strip()
        self.save(lay)
        return lay

    def unique_name(self, base: str) -> str:
        """`base`, ou `base (2)`, `base (3)`... se já existir um layout com esse nome."""
        base = base.strip() or "Layout"
        taken = {n.lower() for n in self.list_names()}
        name, n = base, 2
        while name.lower() in taken:
            name = f"{base} ({n})"
            n += 1
        slug(name)  # levanta ValueError se o nome não der um arquivo válido
        return name

    def rename(self, old: str, new: str) -> Layout:
        """Renomeia um layout (arquivo e nome interno). Levanta ValueError se o novo nome já existe ou é inválido."""
        new = new.strip()
        slug(new)
        if new.lower() != old.lower() and new.lower() in {n.lower() for n in self.list_names()}:
            raise ValueError(f"já existe um layout chamado '{new}'")
        lay = self.load(old)
        lay.name = new
        self.save(lay)
        if self._path(old) != self._path(new):
            self._path(old).unlink(missing_ok=True)
        if self.get_active() == old:
            self.set_active(new)
        return lay

    def export_layout(self, name: str, path: Path) -> None:
        """Grava uma cópia do layout em `path` (para compartilhar ou guardar)."""
        lay = self.load(name)
        Path(path).write_text(json.dumps(lay.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    def import_layout(self, path: Path) -> Layout:
        """Importa um layout exportado. Valida o arquivo e nunca sobrescreve: nome repetido vira `nome (2)`."""
        p = Path(path)
        if p.stat().st_size > MAX_IMPORT_BYTES:
            raise ValueError("arquivo grande demais para ser um layout")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"arquivo inválido: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("modules"), dict):
            raise ValueError("não parece um layout do KerbHUD")
        lay = Layout.from_dict(data)
        migrate_layout(lay)
        try:
            lay.name = self.unique_name(_BAD.sub("", str(data.get("name") or p.stem)).strip(". "))
        except ValueError:  # nome só com símbolos
            lay.name = self.unique_name("Importado")
        self.save(lay)
        return lay

    def get_active(self) -> Optional[str]:
        try:
            return json.loads(self._state.read_text(encoding="utf-8")).get("active_layout")
        except (OSError, ValueError, AttributeError):
            return None

    def set_active(self, name: str) -> None:
        self._state.write_text(json.dumps({"active_layout": name}, ensure_ascii=False), encoding="utf-8")
