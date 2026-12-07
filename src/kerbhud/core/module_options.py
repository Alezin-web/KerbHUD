"""Opções de cada módulo, descritas como dados (sem Qt): a janela "Config" do módulo é montada a partir daqui.

Cada opção lê o valor atual com os mesmos `get_*` que o módulo usa; assim a janela e o desenho nunca discordam.
`apply`: "option" -> OverlayManager.set_option(mid, key, valor); "column"/"channel" -> um liga/desliga por item.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from .fuel import RESERVE_CHOICES, get_reserve
from .radar import RANGE_CHOICES, get_car_colors, get_range, get_rings
from .relative import AHEAD_CHOICES, FIGHT_CHOICES, get_relative_options
from .standings import (COLUMN_KEYS, AROUND_ROW_RANGE, COLUMN_LABELS, ORDER as STANDINGS_ORDER, ORDER_LABELS, OTHER_RANGE,
                        SIZE_CHOICES, TOP_ROW_RANGE, get_standings_options)
from .wheels import WHEEL_STYLES, get_wheel_image, get_wheel_style
from .damage import get_damage_view_mode
from .weather import get_temp_unit
from .stint import LAST_CHOICES as STINT_LAST, get_last_laps
from .indicators import KEYS, LABELS, _opt_num, enabled_keys, get_mode, max_rows
from .tireview import PRESSURE_UNITS, get_pressure_unit, get_tire_view_mode
from .viewmodel import (CHANNEL_LABELS, CHANNELS, HISTORY_CHOICES, TRACE_CHOICES, get_channels, get_history_s,
                        get_trace_s)


@dataclass(frozen=True)
class Opt:
    key: str
    label: str
    kind: str  # "bool" | "choice" | "file" (caminho de arquivo) | "multi" | "order" (lista que a pessoa reordena; choices = ((item, rótulo), ...)) | "int" (número digitado; choices = (mínimo, máximo)) | "font"
    get: Callable[[dict], Any]  # (options do módulo) -> valor atual (bool / valor da escolha / conjunto de itens ligados)
    choices: tuple = ()  # kind="choice": ((valor, rótulo), ...)  |  kind="multi": ((item, rótulo), ...)
    apply: str = "option"  # "option" | "column" | "channel"
    cast: Optional[Callable[[Any], Any]] = None


def _near(value, choices):
    """Valor da lista de escolhas mais próximo de `value` (os get_* podem devolver 29.99 em vez de 30)."""
    try:
        return min((c for c, _l in choices), key=lambda c: abs(float(c) - float(value)))
    except (TypeError, ValueError):
        return choices[0][0]


def ROW_ON(o, key):
    return key in get_fuel_layout(o).rows


def COL_ON(o, key):
    return key in get_fuel_layout(o).cols


def _bool(key, label, default):
    return Opt(key, label, "bool", lambda o, k=key, d=default: (o.get(k, d) is not False) if d else (o.get(k) is True))

from .gforce import RANGE_CHOICES as GF_RANGES, get_range as get_g_range, get_trail
from .history import get_throttle_source, get_throttle_width
from .fuel import get_fuel_layout
from .pace import get_avg_laps
from .spotter import (BAR_W_RANGE, GAP_RANGE, get_bar_w, get_gap, get_mode as get_spotter_mode,
                      get_style as get_spotter_style)
from .rivals import COUNT_RANGE as RIVAL_COUNT, get_count, get_scope
from .pitstop import MANUAL_RANGE as MANUAL_LOSS_RANGE, get_manual_loss


def _delta_range(o):
    try:
        v = float(o.get("delta_range", 2.0))
    except (TypeError, ValueError):
        return 2.0
    return v if v in (1.0, 2.0, 5.0) else 2.0


_COUNT = tuple((n, str(n)) for n in AHEAD_CHOICES)

SPECS: dict[str, tuple[Opt, ...]] = {
    "standings": (
        Opt("scope", "Mostrar", "choice", lambda o: get_standings_options(o).scope,
            (("all", "Todas as classes"), ("class", "Só a minha classe"))),
        Opt("top_rows", "Linhas do topo (minha classe)", "int", lambda o: get_standings_options(o).top_rows,
            TOP_ROW_RANGE, cast=int),
        Opt("around_rows", "Linhas em volta de mim", "int", lambda o: get_standings_options(o).around_rows,
            AROUND_ROW_RANGE, cast=int),
        Opt("other_top", "Outras classes: carros do topo (0 e 0 = não mostrar)", "int",
            lambda o: get_standings_options(o).other_top, OTHER_RANGE, cast=int),
        Opt("other_around", "Outras classes: carros perto de mim", "int", lambda o: get_standings_options(o).other_around,
            OTHER_RANGE, cast=int),
        Opt("header_size", "Tamanho do cabeçalho (barra do topo)", "choice", lambda o: get_standings_options(o).header_size,
            tuple((s, s) for s in SIZE_CHOICES)),
        Opt("driver_size", "Tamanho dos pilotos (linhas)", "choice", lambda o: get_standings_options(o).driver_size,
            tuple((s, s) for s in SIZE_CHOICES)),
        Opt("font", "Fonte", "font", lambda o: get_standings_options(o).font),
        Opt("animations", "Animações de ultrapassagem", "bool", lambda o: get_standings_options(o).animations),
        Opt("hide_until_timed", "Treino/Qualy: esconder até alguém fazer um tempo", "bool",
            lambda o: get_standings_options(o).hide_until_timed),
        Opt("times_after_lap", "Treino/Qualy: tempos (melhor, última, int, gap) só depois da minha 1ª volta", "bool",
            lambda o: get_standings_options(o).times_after_lap),
        Opt("show_profile", "Meu perfil no rodapé", "bool", lambda o: get_standings_options(o).show_profile),
        Opt("show_sof", "SOF (força do grid) no rodapé", "bool", lambda o: get_standings_options(o).show_sof),
        Opt("show_ir_delta", "iRating: mostrar quanto está ganhando/perdendo (corrida)", "bool",
            lambda o: get_standings_options(o).show_ir_delta),
        Opt("ir_style", "iRating: visual do ganho/perda", "choice", lambda o: get_standings_options(o).ir_style,
            (("arrows", "Setas (▲/▼ e o valor)"), ("tinted", "Pílula colorida (+36 / -50, verde ou vermelha)"))),
        Opt("ir_anim", "Animar o ganho/perda de iRating (número e pulso)", "bool", lambda o: get_standings_options(o).ir_anim),
        Opt("show_sr", "Mostrar o SR (pontos da licença, ex.: A 2.2)", "bool", lambda o: get_standings_options(o).show_sr),
        Opt("class_sof", "SOF de cada classe (no cabeçalho da classe)", "bool", lambda o: get_standings_options(o).class_sof),
        Opt("show_left", "Mostrar quem saiu da sessão (apagado, com a última volta)", "bool",
            lambda o: get_standings_options(o).show_left),
        Opt("tire_style", "Estilo do pneu", "choice", lambda o: get_standings_options(o).tire_style,
            (("ring", "Anel fino (centro preto, sem letra)"), ("classic", "Clássico (anel com letra)"),
             ("letters", "Letras (ex.: MMMM, frente e trás)"))),
        Opt("session_style", "Status da sessão (treino, classificação, corrida)", "choice",
            lambda o: get_standings_options(o).session_style,
            (("icon", "Só o ícone (R, Q, P)"), ("name", "Só o nome (RACE, QUALIFY, PRACTICE)"), ("both", "Ícone e nome"))),
        Opt("tire_axles", "LMU: mostrar o pneu da frente e o de trás quando forem diferentes", "bool",
            lambda o: get_standings_options(o).tire_axles),
        Opt("columns", "Colunas", "multi", lambda o: set(get_standings_options(o).columns),
            tuple((k, COLUMN_LABELS[k]) for k in COLUMN_KEYS), apply="column"),
        Opt("column_order", "Ordem das colunas", "order", lambda o: list(get_standings_options(o).order),
            tuple((k, ORDER_LABELS[k]) for k in STANDINGS_ORDER)),
    ),
    "relative": (
        Opt("ahead", "Carros à frente", "choice", lambda o: get_relative_options(o).ahead, _COUNT, cast=int),
        Opt("behind", "Carros atrás", "choice", lambda o: get_relative_options(o).behind, _COUNT, cast=int),
        Opt("fight_s", "Disputa direta até", "choice", lambda o: _near(get_relative_options(o).fight_s, [(f, "") for f in FIGHT_CHOICES]),
            tuple((f, f"{f:.1f} s") for f in FIGHT_CHOICES), cast=float),
        Opt("animations", "Animações de ultrapassagem", "bool", lambda o: get_relative_options(o).animations),
        Opt("compact", "Visual compacto (mais estreito, nomes cortados)", "bool", lambda o: get_relative_options(o).compact),
        Opt("name_format", "Nome do piloto", "choice", lambda o: get_relative_options(o).name_format,
            (("full", "Inteiro (Alex Emanuel)"), ("initial_first", "Inicial no nome (A. Emanuel)"),
             ("initial_last", "Inicial no sobrenome (Alex E.)"))),
        Opt("adapt", "Ajustar o painel à quantidade de pilotos (desligado: tamanho fixo)", "bool",
            lambda o: get_relative_options(o).adapt),
        Opt("show_irating", "Mostrar iRating", "bool", lambda o: get_relative_options(o).show_irating),
        Opt("ir_anim", "Animar o ganho/perda de iRating (número e pulso)", "bool", lambda o: get_relative_options(o).ir_anim),
        Opt("ir_style", "iRating: visual do ganho/perda", "choice", lambda o: get_relative_options(o).ir_style,
            (("arrows", "Setas (▲/▼ e o valor)"), ("tinted", "Pílula colorida (+36 / -50, verde ou vermelha)"))),
        Opt("show_race_time", "Mostrar o tempo de corrida", "bool", lambda o: get_relative_options(o).show_race_time),
        Opt("show_lap", "Mostrar a volta (Lap)", "bool", lambda o: get_relative_options(o).show_lap),
        Opt("show_sr", "Mostrar o SR (iRacing: licença; LMU: Safety Rank)", "bool", lambda o: get_relative_options(o).show_sr),
        Opt("show_dr", "Mostrar o DR (Driver Rank, LMU)", "bool", lambda o: get_relative_options(o).show_dr),
    ),
    "telemetry": (
        _bool("abs_tc_alert", "Mostrar ABS/TC atuando (dourado)", True),
        Opt("throttle_source", "Linha do acelerador mostra", "choice", lambda o: get_throttle_source(o),
            (("applied", "O que o carro recebeu (mostra o auto-blip nas reduções)"), ("pedal", "Só o pedal (como você pisa)"))),
        Opt("throttle_width", "Espessura da linha do acelerador", "choice", lambda o: get_throttle_width(o),
            ((2.2, "Fina"), (3.0, "Normal"), (4.0, "Grossa")), cast=float),
        Opt("channels", "Canais", "multi", lambda o: {c for c, on in get_channels(o).items() if on},
            tuple((c, CHANNEL_LABELS[c]) for c in CHANNELS), apply="channel"),
        Opt("history_s", "Histórico", "choice", lambda o: _near(get_history_s(o), [(h, "") for h in HISTORY_CHOICES]),
            tuple((h, f"{h} s") for h in HISTORY_CHOICES), cast=float),
    ),
    "inputs": (
        _bool("show_clutch", "Mostrar embreagem", True),
        _bool("trace_steering", "Mostrar direção no gráfico", False),
        _bool("trace_slip", "Mostrar o slip angle no gráfico", False),
        _bool("show_slip", "Mostrar o número do slip angle", False),
        _bool("saving_lights", "Luzes de economia de combustível (estimativa: onde levantar o pé)", False),
        _bool("abs_tc_alert", "Avisar quando o ABS/TC atuar (dourado)", True),
        _bool("lock_alert", "Marcar roda travando no gráfico (pontos azuis)", True),
        Opt("throttle_source", "Linha do acelerador mostra", "choice", lambda o: get_throttle_source(o),
            (("applied", "O que o carro recebeu (mostra o auto-blip nas reduções)"), ("pedal", "Só o pedal (como você pisa)"))),
        Opt("throttle_width", "Espessura da linha do acelerador", "choice", lambda o: get_throttle_width(o),
            ((2.2, "Fina"), (3.0, "Normal"), (4.0, "Grossa")), cast=float),
        Opt("wheel_style", "Volante", "choice", lambda o: get_wheel_style(o), WHEEL_STYLES),
        Opt("wheel_image", "Imagem do volante (arquivo PNG/JPG)", "file", lambda o: get_wheel_image(o)),
        Opt("trace_s", "Gráfico", "choice", lambda o: _near(get_trace_s(o), [(t, "") for t in TRACE_CHOICES]),
            tuple((t, f"{t} s") for t in TRACE_CHOICES), cast=float),
    ),
    "fuel": (
        Opt("reserve_laps", "Reserva", "choice", lambda o: _near(get_reserve(o), [(r, "") for r in RESERVE_CHOICES]),
            tuple((r, f"{r:g} volta(s)") for r in RESERVE_CHOICES), cast=float),
        Opt("row_avg", "Linha MÉD (consumo médio por volta)", "bool", lambda o: ROW_ON(o, "avg")),
        Opt("row_last", "Linha ÚLT (consumo da última volta)", "bool", lambda o: ROW_ON(o, "last")),
        Opt("row_need", "Linha ALVO (o que precisa gastar por volta para chegar ao fim)", "bool", lambda o: ROW_ON(o, "need")),
        Opt("row_max", "Linha MÁX (maior consumo)", "bool", lambda o: ROW_ON(o, "max")),
        Opt("row_min", "Linha MÍN (menor consumo)", "bool", lambda o: ROW_ON(o, "min")),
        Opt("col_use", "Coluna USO (por volta)", "bool", lambda o: COL_ON(o, "use")),
        Opt("col_laps", "Coluna VOLTAS (quantas rende)", "bool", lambda o: COL_ON(o, "laps")),
        Opt("col_add", "Coluna ABAST. (quanto abastecer)", "bool", lambda o: COL_ON(o, "add")),
        Opt("col_finish", "Coluna FIM (o que sobra no fim)", "bool", lambda o: COL_ON(o, "finish")),
        _bool("show_history", "Mostrar as últimas voltas", True),
    ),
    "radar": (
        Opt("range_m", "Alcance", "choice", lambda o: _near(get_range(o), [(r, "") for r in RANGE_CHOICES]),
            tuple((r, f"{r:g} m") for r in RANGE_CHOICES), cast=float),
        _bool("auto_hide", "Só aparecer quando há carro perto", True),
        Opt("car_colors", "Cor dos carros", "choice", lambda o: get_car_colors(o),
            (("class", "Pela classe (alerta amarelo/vermelho)"), ("lap", "Pela situação (líder, voltas à frente/atrás, pit)"))),
        Opt("rings", "Anéis de distância", "choice", lambda o: get_rings(o),
            (("1", "1 anel"), ("3", "3 anéis"), ("0", "Nenhum"))),
        _bool("ring_labels", "Mostrar a distância nos anéis", False),
        _bool("cross", "Mostrar a cruz central", True),
        _bool("angle_marks", "Mostrar marcas de 45°", False),
        _bool("show_background", "Mostrar o fundo do radar", True),
        _bool("edge_fade", "Carros somem aos poucos na borda", True),
        _bool("car_heading", "Girar os carros como na pista (LMU)", True),
    ),
    "delta": (
        _bool("show_bar", "Mostrar a barra do delta", True),
        Opt("delta_range", "Escala da barra", "choice", lambda o: _delta_range(o),
            tuple((r, f"±{r:g} s") for r in (1.0, 2.0, 5.0)), cast=float),
        Opt("decimals", "Casas decimais do delta", "choice", lambda o: 2 if o.get("decimals") in (2, "2") else 3,
            ((2, "2"), (3, "3")), cast=int),
        _bool("show_sectors", "Mostrar os setores", True),
        _bool("show_theoretical", "Mostrar a melhor volta teórica", True),
        _bool("show_avg", "Mostrar a média das últimas 5 voltas", True),
        _bool("show_sector_gap", "Setores: mostrar quanto a última volta ficou atrás do melhor setor", False),
    ),
    "gforce": (
        Opt("g_range", "Alcance do círculo", "choice", lambda o: get_g_range(o),
            tuple((r, f"{r:g} G") for r in GF_RANGES), cast=float),
        Opt("trail_s", "Rastro", "choice", lambda o: get_trail(o),
            ((0.0, "Sem rastro"), (1.0, "1 s"), (2.0, "2 s"), (4.0, "4 s")), cast=float),
        _bool("show_peak", "Marcar o pico de G", True),
        _bool("show_numbers", "Mostrar os números", True),
    ),
    "pace": (
        Opt("avg_laps", "Voltas na média", "choice", lambda o: get_avg_laps(o), ((3, "3 voltas"), (5, "5 voltas")), cast=int),
    ),
    "spotter": (
        Opt("style", "Estilo", "choice", lambda o: get_spotter_style(o),
            (("capsule", "Cápsula com pílula que sobe e desce"), ("classic", "Barra clássica"))),
        Opt("mode", "Janelas", "choice", lambda o: get_spotter_mode(o),
            (("together", "Juntas (uma janela com os dois lados)"), ("separate", "Separadas (cada lado na sua janela)"))),
        Opt("bar_w", "Largura da cápsula", "int", lambda o: get_bar_w(o), BAR_W_RANGE, cast=int),
        Opt("gap", "Distância entre as cápsulas", "int", lambda o: get_gap(o), GAP_RANGE, cast=int),
    ),
    "rivals": (
        Opt("scope", "Mostrar", "choice", lambda o: get_scope(o),
            (("class", "Só a minha classe"), ("all", "Todas as classes"))),
        Opt("rows_ahead", "Carros à frente", "int", lambda o: get_count(o, "rows_ahead"), RIVAL_COUNT, cast=int),
        Opt("rows_behind", "Carros atrás", "int", lambda o: get_count(o, "rows_behind"), RIVAL_COUNT, cast=int),
        _bool("show_last", "Mostrar a última volta", True),
        _bool("show_best", "Mostrar a melhor volta", True),
        _bool("show_pits", "Mostrar as paradas nos boxes", True),
        _bool("show_tire", "Mostrar o pneu", True),
    ),
    "pit": (
        Opt("manual_loss_s", "Perda de um pit até medir (s, 0 = só medido)", "int", lambda o: get_manual_loss(o),
            MANUAL_LOSS_RANGE, cast=int),
        Opt("reserve_laps", "Reserva", "choice", lambda o: _near(get_reserve(o), [(r, "") for r in RESERVE_CHOICES]),
            tuple((r, f"{r:g} volta(s)") for r in RESERVE_CHOICES), cast=float),
    ),
    "saver": (
        Opt("reserve_laps", "Reserva", "choice", lambda o: _near(get_reserve(o), [(r, "") for r in RESERVE_CHOICES]),
            tuple((r, f"{r:g} volta(s)") for r in RESERVE_CHOICES), cast=float),
    ),
    "status": (
        Opt("mode", "Mostrar", "choice", lambda o: get_mode(o),
            (("lit", "Só os indicadores acesos"), ("all", "Todos sempre visíveis (apagados quando inativos)"))),
        Opt("max_rows", "Máximo de indicadores acesos ao mesmo tempo", "int", lambda o: max_rows(o), (1, 12)),
        Opt("low_fuel_laps", "LOW FUEL: avisar com até (voltas)", "int", lambda o: int(_opt_num(o, "low_fuel_laps", 3, 1, 10)), (1, 10)),
        Opt("yellow_ahead_m", "YELLOW: distância à frente (m)", "int", lambda o: int(_opt_num(o, "yellow_ahead_m", 500, 50, 3000)), (50, 3000)),
        Opt("yellow_behind_m", "YELLOW: distância atrás (m, 0 = não mostrar)", "int", lambda o: int(_opt_num(o, "yellow_behind_m", 50, 0, 500)), (0, 500)),
        Opt("pit_limit_kph", "SPEEDING: limite dos boxes (km/h, 0 = só se o jogo informar)", "int", lambda o: int(_opt_num(o, "pit_limit_kph", 0, 0, 200)), (0, 200)),
        *(Opt(f"ind_{k}", f"Indicador {LABELS[k]}", "bool", lambda o, k=k: k in enabled_keys(o)) for k in KEYS),
    ),
    "weather": (
        Opt("temp_unit", "Temperatura em", "choice", lambda o: get_temp_unit(o), (("c", "°C"), ("f", "°F"))),
    ),
    "stint": (
        Opt("last_laps", "Últimas voltas listadas", "choice", lambda o: get_last_laps(o),
            ((0, "Nenhuma"),) + tuple((n, f"{n} voltas") for n in STINT_LAST), cast=int),
    ),
    "forecast": (
        Opt("temp_unit", "Temperatura em", "choice", lambda o: get_temp_unit(o), (("c", "°C"), ("f", "°F"))),
    ),
    "damage": (
        Opt("view", "Visual", "choice", lambda o: get_damage_view_mode(o),
            (("figure", "Figura (carro visto de cima)"), ("text", "Texto (Aero / Body / Susp / Tyre)"))),
    ),
    "tires": (
        Opt("view", "Visual", "choice", lambda o: get_tire_view_mode(o),
            (("full", "Completo (carro e desgaste)"), ("compact", "Compacto (só temperaturas, camada interna)"))),
        Opt("pressure_unit", "Pressão em", "choice", lambda o: get_pressure_unit(o),
            tuple((u, "PSI" if u == "psi" else "kPa") for u in PRESSURE_UNITS)),
    ),
    "trackmap": (
        _bool("mirror", "Espelhar o traçado", False),
        _bool("show_sector_yellow", "Linha amarela nos setores sob bandeira amarela (LMU)", True),
        Opt("label", "Texto nos carros", "choice", lambda o: o.get("label", "class_pos"),
            (("class_pos", "Posição na classe"), ("number", "Número do carro"), ("none", "Sem texto"))),
    ),
}


def specs_for(mid: str) -> tuple[Opt, ...]:
    return SPECS.get(mid, ())


def has_options(mid: str) -> bool:
    return bool(SPECS.get(mid))
