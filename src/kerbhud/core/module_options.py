"""Opções de cada módulo, descritas como dados (sem Qt): a janela "Config" do módulo é montada a partir daqui.

Cada opção lê o valor atual com os mesmos `get_*` que o módulo usa; assim a janela e o desenho nunca discordam.
`apply`: "option" -> OverlayManager.set_option(mid, key, valor); "column"/"channel" -> um liga/desliga por item.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from .fuel import RESERVE_CHOICES, get_reserve
from .radar import RANGE_CHOICES, get_car_colors, get_range, get_rings
from .relative import (AHEAD_CHOICES, BLOCK_LABELS, CLASS_WARN_CHOICES, FIGHT_CHOICES, PROX_CHOICES, ROW_EXTRA_RANGE,
                       get_rel_extra, get_relative_options)
from .standings import (COLUMN_KEYS, AROUND_ROW_RANGE, COLUMN_LABELS, ORDER as STANDINGS_ORDER, ORDER_LABELS, OTHER_RANGE,
                        SIZE_CHOICES, TOP_ROW_RANGE, get_standings_options)
from .wheels import WHEEL_SIZES, WHEEL_STYLES, get_wheel_image, get_wheel_size, get_wheel_style
from .damage import get_damage_view_mode
from .weather import get_temp_unit
from . import laphistory as LH
from . import standings_struct as SS
from . import baritems as BI
from . import windmon as WM
from . import brakes as BK
from . import powertrain as PT
from . import tracknotes as TNo
from . import lapbook as LBo
from . import pitlimiter as PLo
from . import numfmt as NF
from . import rowstyle as RS
from .alerts import START_CHOICES
from .tags import PIT_CHOICES, TAG_SIZES
from .stint import LAST_CHOICES as STINT_LAST, get_last_laps
from .indicators import KEYS, LABELS, _opt_num, enabled_keys, get_mode, max_rows
from .tireview import PRESSURE_UNITS, get_pressure_unit, get_tire_view_mode
from .viewmodel import (CHANNEL_LABELS, CHANNELS, HISTORY_CHOICES, TRACE_CHOICES, get_channels, get_history_s,
                        get_trace_s)


BAR_CHOICES = tuple((k, BI.LABELS[k]) for k in BI.ITEMS)  # itens do cabeçalho/rodapé (Standings e Relative)


@dataclass(frozen=True)
class Opt:
    key: str
    label: str
    kind: str  # "slots" (itens que a pessoa liga/desliga E reordena; valor = lista dos ligados, na ordem) | "bool" | "choice" | "file" (caminho de arquivo) | "multi" | "order" (lista que a pessoa reordena; choices = ((item, rótulo), ...)) | "int" (número digitado; choices = (mínimo, máximo)) | "font"
    get: Callable[[dict], Any]  # (options do módulo) -> valor atual (bool / valor da escolha / conjunto de itens ligados)
    choices: tuple = ()  # kind="choice": ((valor, rótulo), ...)  |  kind="multi": ((item, rótulo), ...)
    apply: str = "option"  # "option" | "column" | "channel"
    cast: Optional[Callable[[Any], Any]] = None
    group: str = ""  # "cores": vai para a aba "Cores" da janela Config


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
        Opt("times_after_lap_race", "Corrida: esconder as colunas de tempo até alguém completar uma volta", "bool",
            lambda o: get_standings_options(o).times_after_lap_race),
        Opt("compact", "Visual compacto (colunas mais estreitas, o Standings fica menos largo)", "bool",
            lambda o: get_standings_options(o).compact),
        Opt("tag_show", "Etiquetas ao lado das linhas (FIN, bandeira preta, cronômetro, tempo no pit)", "bool",
            lambda o: get_standings_options(o).tags.show),
        Opt("tag_size", "Etiquetas: tamanho", "choice", lambda o: get_standings_options(o).tags.size,
            tuple((s, s) for s in TAG_SIZES)),
        Opt("tag_finish", "Etiquetas: bandeira quadriculada (terminou a corrida)", "bool",
            lambda o: get_standings_options(o).tags.finish),
        Opt("tag_black", "Etiquetas: bandeira preta (desqualificado)", "bool", lambda o: get_standings_options(o).tags.black),
        Opt("tag_purple", "Etiquetas: cronômetro roxo (melhor volta da sessão)", "bool",
            lambda o: get_standings_options(o).tags.purple),
        Opt("tag_green", "Etiquetas: cronômetro verde (bateu a própria melhor volta)", "bool",
            lambda o: get_standings_options(o).tags.green),
        Opt("tag_pit", "Etiquetas: tempo nos boxes", "choice", lambda o: get_standings_options(o).tags.pit, PIT_CHOICES),
        Opt("font", "Fonte", "font", lambda o: get_standings_options(o).font),
        Opt("animations", "Animações de ultrapassagem", "bool", lambda o: get_standings_options(o).animations),
        Opt("hide_until_timed", "Treino/Qualy: esconder até alguém fazer um tempo", "bool",
            lambda o: get_standings_options(o).hide_until_timed),
        Opt("times_after_lap", "Treino/Qualy: esconder as colunas de tempo até alguém fazer um tempo", "bool",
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
        Opt("wheel_size", "Tamanho do volante", "choice", lambda o: get_wheel_size(o),
            tuple((n, f"{n}%" + (" (o número de graus some)" if n > 100 else "")) for n in WHEEL_SIZES), cast=int),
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
    "pitlimiter": (
        Opt("limit_kph", "Limite dos boxes", "choice", lambda o: PLo.get_limiter_options(o).limit_kph,
            ((0, "O que o jogo informar (iRacing)"),) + tuple((n, f"{n} km/h") for n in PLo.LIMIT_CHOICES if n),
            cast=int),
        Opt("only_in_pits", "Aparecer só nos boxes (ou com o limitador ligado)", "bool",
            lambda o: PLo.get_limiter_options(o).only_in_pits),
    ),
    "laps": (
        Opt("rows", "Voltas listadas", "choice", lambda o: LBo.get_book_options(o).rows,
            tuple((n, f"{n}") for n in LBo.ROW_CHOICES), cast=int),
        Opt("show_stats", "Mostrar melhor, média, consistência e teórica", "bool",
            lambda o: LBo.get_book_options(o).show_stats),
        *(Opt(f"c_{c}", LBo.COLUMN_LABELS[c], "bool", lambda o, c=c: c in LBo.get_book_options(o).columns) for c in LBo.COLUMNS),
    ),
    "notes": (
        Opt("lookahead_m", "Mostrar a nota a partir de (metros antes da curva)", "choice",
            lambda o: TNo.get_notes_options(o).lookahead_m, tuple((n, f"{n} m") for n in TNo.LOOKAHEAD_CHOICES), cast=int),
        Opt("text_size", "Tamanho do texto", "choice", lambda o: TNo.get_notes_options(o).text_size,
            (("S", "Pequeno"), ("M", "Médio"), ("L", "Grande"))),
        Opt("only_with_notes", "Pular as curvas sem nota", "bool", lambda o: TNo.get_notes_options(o).only_with_notes),
        Opt("show_next", "Mostrar também a curva seguinte", "bool", lambda o: TNo.get_notes_options(o).show_next),
        Opt("show_general", "Mostrar a nota geral do circuito", "bool", lambda o: TNo.get_notes_options(o).show_general),
    ),
    "engine": (
        Opt("temp_unit", "Temperatura em", "choice", lambda o: PT.get_power_options(o).temp_unit, (("c", "°C"), ("f", "°F"))),
        Opt("graph_s", "Gráfico da bateria: últimos", "choice", lambda o: PT.get_power_options(o).graph_s,
            tuple((n, f"{n} s") for n in PT.GRAPH_CHOICES), cast=int),
        *(Opt(f"p_{k}", PT.ITEM_LABELS[k], "bool", lambda o, k=k: k in PT.get_power_options(o).items) for k in PT.ITEMS),
    ),
    "brakes": (
        Opt("material", "Disco de freio (faixa de temperatura ideal)", "choice", lambda o: BK.get_brake_options(o).material,
            (("auto", "Automático (pela classe do carro)"), ("steel", "Aço (GT): 350–650 °C"),
             ("carbon", "Carbono (protótipo): 450–900 °C"))),
        Opt("temp_unit", "Temperatura em", "choice", lambda o: BK.get_brake_options(o).temp_unit, (("c", "°C"), ("f", "°F"))),
        Opt("history_n", "Freadas anteriores listadas", "choice", lambda o: BK.get_brake_options(o).history_n,
            tuple((n, f"{n}") for n in (2, 3, 4, 6, 8)), cast=int),
        *(Opt(f"b_{k}", BK.ITEM_LABELS[k], "bool", lambda o, k=k: k in BK.get_brake_options(o).items) for k in BK.ITEMS),
    ),
    "wind": (
        Opt("design", "Visual", "choice", lambda o: WM.get_wind_options(o).design,
            (("classic", "Clássico (vertical)"), ("bar", "Barra (horizontal)"))),
        Opt("compass", "Bússola", "choice", lambda o: WM.get_wind_options(o).compass,
            (("arrow", "Só a seta"), ("cardinal", "Com pontos cardeais (só iRacing)"))),
        Opt("size_pct", "Tamanho (%)", "int", lambda o: WM.get_wind_options(o).size_pct, WM.SIZE_RANGE),
        Opt("bg_pct", "Opacidade do fundo (%)", "int", lambda o: WM.get_wind_options(o).bg_pct, WM.BG_RANGE),
        Opt("data_pct", "Opacidade dos dados (%)", "int", lambda o: WM.get_wind_options(o).data_pct, WM.DATA_RANGE),
        Opt("wind_unit", "Vento em", "choice", lambda o: WM.get_wind_options(o).wind_unit,
            (("kmh", "km/h"), ("ms", "m/s"), ("mph", "mph"))),
        Opt("temp_unit", "Temperatura em", "choice", lambda o: get_temp_unit(o), (("c", "°C"), ("f", "°F"))),
        Opt("show_garage", "Mostrar na garagem", "bool", lambda o: WM.get_wind_options(o).show_garage),
        Opt("show_replay", "Mostrar no replay", "bool", lambda o: WM.get_wind_options(o).show_replay),
        *(Opt(f"w_{k}", WM.ITEM_LABELS[k], "bool", lambda o, k=k: k in WM.get_wind_options(o).items) for k in WM.ITEMS),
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
        _bool("show_sectors", "Marcar o início dos setores (S2, S3...)", True),
        _bool("show_corners", "Numerar as curvas (numeração calculada pelo traçado)", True),
        Opt("label", "Texto nos carros", "choice", lambda o: o.get("label", "class_pos"),
            (("class_pos", "Posição na classe"), ("number", "Número do carro"), ("none", "Sem texto"))),
    ),
}


def _pal(auto_label=None):
    base = tuple((k, v[0]) for k, v in RS.PALETTE.items())
    return ((RS.AUTO, auto_label),) + base if auto_label else base


def style_opts(module: str) -> tuple[Opt, ...]:
    """Opções de cor e destaque das linhas (Standings e Relative): aba "Cores"."""
    def st(o):
        return RS.get_row_style(o, module)
    out = [
        Opt("row_theme", "Tema das linhas", "choice", lambda o: st(o).theme,
            tuple((t, RS.THEME_LABELS[t]) for t in RS.THEMES), group="cores"),
        Opt("colorblind", "Modo daltônico (azul/laranja no lugar de verde/vermelho)", "bool",
            lambda o: st(o).colorblind, group="cores"),
        Opt("me_color", "Cor da minha linha", "choice", lambda o: st(o).me_color, _pal(), group="cores"),
        Opt("me_strength", "Intensidade da minha linha (%)", "int", lambda o: st(o).me_strength,
            RS.ME_STRENGTH_RANGE, cast=int, group="cores"),
        Opt("rivals", "Destacar os rivais diretos (carro da frente e de trás)", "bool", lambda o: st(o).rivals, group="cores"),
        Opt("rival_color", "Cor dos rivais diretos", "choice", lambda o: st(o).rival_color, _pal(), group="cores"),
        Opt("zebra", "Linhas listradas (zebra)", "bool", lambda o: st(o).zebra, group="cores"),
        Opt("bg_alpha", "Opacidade do fundo das linhas (%)", "int", lambda o: st(o).bg_alpha, RS.BG_RANGE,
            cast=int, group="cores"),
    ]
    for i in range(RS.CLASS_SLOTS):
        label = ("Cor da classe 1 (a mais rápida)" if i == 0 else f"Cor da classe {i + 1}")
        out.append(Opt(f"class_color_{i + 1}", label, "choice",
                       lambda o, i=i: st(o).class_colors[i], _pal("Automática"), group="cores"))
    for k in RS.COL_KEYS[module]:
        out.append(Opt(f"col_color_{k}", f"Cor do texto: {RS.COL_LABELS[k]}", "choice",
                       lambda o, k=k: dict(st(o).text_colors).get(k, RS.AUTO), _pal("Automática"), group="cores"))
        out.append(Opt(f"col_bg_{k}", f"Fundo da coluna: {RS.COL_LABELS[k]}", "choice",
                       lambda o, k=k: dict(st(o).bg_colors).get(k, RS.AUTO), _pal("Sem fundo"), group="cores"))
    return tuple(out)


def text_opts(module: str) -> tuple[Opt, ...]:
    """Formato dos números e textos (Standings e Relative): aba "Textos"."""
    def tf(o):
        return NF.get_text_format(o)
    gap_dec = (("auto", "Automático"), ("1", "1 casa"), ("2", "2 casas"), ("3", "3 casas"))
    out = [
        Opt("gap_decimals", "Casas decimais da diferença", "choice", lambda o: tf(o).gap_decimals, gap_dec, group="textos"),
        Opt("gap_sign", "Sinal da diferença (+/-)", "choice", lambda o: tf(o).gap_sign,
            (("auto", "Mostrar o sinal"), ("none", "Só o número")), group="textos"),
    ]
    if module == "standings":
        same = (("same", "Igual à diferença"),)
        out += [
            Opt("int_decimals", "Casas decimais do intervalo (Int)", "choice", lambda o: tf(o).int_decimals,
                same + gap_dec, group="textos"),
            Opt("int_sign", "Sinal do intervalo (+/-)", "choice", lambda o: tf(o).int_sign,
                same + (("auto", "Mostrar o sinal"), ("none", "Só o número")), group="textos"),
            Opt("int_leader", "Texto do intervalo na linha do líder", "choice", lambda o: tf(o).int_leader,
                same + NF.LEADER_LABELS, group="textos"),
            Opt("lap_decimals", "Casas decimais do tempo de volta", "choice", lambda o: tf(o).lap_decimals,
                ((3, "3 casas (1:23.456)"), (2, "2 casas (1:23.45)"), (1, "1 casa (1:23.4)")), cast=int, group="textos"),
            Opt("leader_text", "Texto na linha do líder", "choice", lambda o: tf(o).leader_text, NF.LEADER_LABELS, group="textos"),
        ]
    out += [
        Opt("name_case", "Letras do nome do piloto", "choice", lambda o: tf(o).name_case,
            (("normal", "Normal"), ("upper", "MAIÚSCULAS"), ("lower", "minúsculas")), group="textos"),
        Opt("name_align", "Alinhamento do nome", "choice", lambda o: tf(o).name_align,
            (("left", "Esquerda"), ("center", "Centralizado"), ("right", "Direita")), group="textos"),
        Opt("name_extra", "Largura extra da coluna do nome", "int", lambda o: tf(o).name_extra,
            NF.NAME_EXTRA_RANGE, cast=int, group="textos"),
    ]
    return tuple(out)


def relative_opts() -> tuple[Opt, ...]:
    """Opções extras do Relative: proximidade, aproximação, classe mais rápida, garagem, altura e ordem."""
    def ex(o):
        return get_rel_extra(o)
    prox = ((0.0, "Desligado"),) + tuple((v, f"até {v:.1f} s") for v in PROX_CHOICES if v)
    pal = tuple((k, v[0]) for k, v in RS.PALETTE.items())
    pal_auto = ((RS.AUTO, "Padrão"),) + pal
    return (
        Opt("prox_ahead_s", "Destacar o carro da frente quando estiver a menos de", "choice", lambda o: ex(o).prox_ahead_s,
            prox, cast=float),
        Opt("prox_behind_s", "Destacar o carro de trás quando estiver a menos de", "choice", lambda o: ex(o).prox_behind_s,
            prox, cast=float),
        Opt("prox_color", "Cor do destaque de proximidade", "choice", lambda o: ex(o).prox_color, pal, group="cores"),
        Opt("approach", "Tingir a linha de quem se aproxima / se afasta (mais forte quanto mais rápido)", "bool",
            lambda o: ex(o).approach, group="cores"),
        Opt("closing_color", "Cor de quem se aproxima", "choice", lambda o: ex(o).closing_color, pal, group="cores"),
        Opt("receding_color", "Cor de quem se afasta", "choice", lambda o: ex(o).receding_color, pal, group="cores"),
        Opt("class_warning", "Avisar de carro de classe mais rápida chegando por trás (com a distância)", "bool",
            lambda o: ex(o).class_warning),
        Opt("class_warn_s", "Aviso de classe mais rápida a menos de", "choice", lambda o: ex(o).class_warn_s,
            tuple((v, f"{v:.0f} s") for v in CLASS_WARN_CHOICES), cast=float),
        Opt("alert_show", "Aviso na borda: bandeira e carro de classe mais rápida chegando", "bool",
            lambda o: ex(o).alert.show),
        Opt("alert_s", "Aviso de classe mais rápida: avisar a partir de", "choice", lambda o: ex(o).alert.start_s,
            tuple((v, f"{v:.0f} segundos") for v in START_CHOICES), cast=float),
        Opt("alert_side", "Aviso: lado (a bandeira vai para o lado oposto)", "choice", lambda o: ex(o).alert.side,
            (("top", "Em cima"), ("bottom", "Embaixo"), ("left", "A esquerda"), ("right", "A direita"), ("center", "No centro"))),
        Opt("alert_style", "Estilo do aviso de classe mais rápida", "choice", lambda o: ex(o).alert.style,
            (("blink", "Piscando"), ("distance", "Cores por distância, sem piscar"))),
        Opt("alert_size", "Tamanho do aviso", "choice", lambda o: ex(o).alert.size,
            (("normal", "Normal"), ("large", "Grande"))),
        Opt("alert_flags", "Aviso: mostrar também as bandeiras (do lado oposto)", "bool", lambda o: ex(o).alert.flags),
        Opt("lapdiff_plus_color", "Cor do +1L (carro uma volta à frente)", "choice", lambda o: ex(o).lapdiff_plus_color,
            pal_auto, group="cores"),
        Opt("lapdiff_minus_color", "Cor do -1L (carro uma volta atrás)", "choice", lambda o: ex(o).lapdiff_minus_color,
            pal_auto, group="cores"),
        Opt("show_absent", "Mostrar carros na garagem e fora da pista (apagados) quando sobra espaço", "bool",
            lambda o: ex(o).show_absent),
        Opt("row_extra", "Altura extra de cada linha (o texto não muda de tamanho)", "int", lambda o: ex(o).row_extra,
            ROW_EXTRA_RANGE, cast=int),
        Opt("block_order", "Ordem das colunas", "order", lambda o: list(ex(o).block_order), BLOCK_LABELS),
        Opt("header_items", "Cabeçalho (barra de cima)", "slots", lambda o: list(ex(o).header_items), BAR_CHOICES,
            group="barras"),
        Opt("footer_items", "Rodapé", "slots", lambda o: list(ex(o).footer_items), BAR_CHOICES, group="barras"),
    )


def struct_opts() -> tuple[Opt, ...]:
    """Estrutura do Standings: favoritos, espaço entre classes, cabeçalho e colunas por sessão (abas "Estrutura"/"Colunas")."""
    def st(o):
        return get_standings_options(o).struct

    def base_cols(o):
        return set(get_standings_options(o).columns)
    pal = tuple((k, v[0]) for k, v in RS.PALETTE.items())
    out = [
        Opt("favorites", "Favoritos: nomes ou #número do carro, separados por vírgula (ficam sempre visíveis e destacados)",
            "text", lambda o: ", ".join(st(o).favorites), group="estrutura"),
        Opt("fav_color", "Cor dos favoritos", "choice", lambda o: st(o).fav_color, pal, group="estrutura"),
        Opt("group_gap", "Linha em branco entre as classes", "bool", lambda o: st(o).group_gap, group="estrutura"),
        Opt("session_columns", "Usar colunas diferentes no treino, na qualificação e na corrida (conjuntos na aba Colunas)",
            "bool", lambda o: st(o).session_columns, group="estrutura"),
        Opt("header_items", "Cabeçalho (barra de cima)", "slots", lambda o: list(st(o).header_items), BAR_CHOICES,
            group="barras"),
        Opt("footer_items", "Rodapé", "slots", lambda o: list(st(o).footer_items), BAR_CHOICES, group="barras"),
    ]
    for kind in SS.SESSION_KINDS:
        key = f"columns_{kind}"
        out.append(Opt(key, SS.SESSION_LABELS[kind], "multi",
                       lambda o, kind=kind: set(getattr(st(o), f"columns_{kind}") or base_cols(o)),
                       tuple((k, COLUMN_LABELS[k]) for k in COLUMN_KEYS), apply="optdict"))
    return tuple(out)


def level_opts() -> tuple[Opt, ...]:
    return (Opt("level_colors", "Energia (NRG): porcentagem na cor do nível (verde / amarelo / vermelho)", "bool",
                lambda o: o.get("level_colors") is True),)


def lap_opts() -> tuple[Opt, ...]:
    """Destaques e colunas de voltas do Standings (aba "Voltas")."""
    def ls(o):
        return LH.get_lap_style(o)
    return (
        Opt("best_style", "Melhor volta da classe", "choice", lambda o: ls(o).best_style,
            (("pill", "Pílula roxa"), ("text", "Só o texto roxo"), ("off", "Sem destaque")), group="voltas"),
        Opt("last_colors", "Última volta colorida (roxa = melhor da classe, verde = bateu a própria melhor)", "bool",
            lambda o: ls(o).last_colors, group="voltas"),
        Opt("recent_laps", "Voltas das colunas \"Melhor recente\" e \"Variação\"", "choice", lambda o: ls(o).recent_laps,
            tuple((n, f"Últimas {n} voltas") for n in LH.RECENT_CHOICES), cast=int, group="voltas"),
    )


for _m in ("standings", "relative"):
    SPECS[_m] = SPECS[_m] + text_opts(_m) + style_opts(_m)
SPECS["standings"] = SPECS["standings"] + lap_opts() + level_opts() + struct_opts()
SPECS["relative"] = SPECS["relative"] + relative_opts()


def specs_for(mid: str) -> tuple[Opt, ...]:
    return SPECS.get(mid, ())


def has_options(mid: str) -> bool:
    return bool(SPECS.get(mid))
