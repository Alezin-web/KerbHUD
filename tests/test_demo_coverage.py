"""O DEMO precisa mostrar TODAS as novidades (regra do projeto). Cada item de DEMO_FEATURES é conferido aqui."""
import math
import time
import unittest

from kerbhud.core.classes import class_style
from kerbhud.core.digflag import FLAG_CODE, DigFlagTracker, led_pattern
from kerbhud.core.model import CarStatus
from kerbhud.core.module_options import specs_for
from kerbhud.core.radar import radar_view
from kerbhud.core.spotter import side_traffic
from kerbhud.core.tireview import tire_view
from kerbhud.core.standings import NrgTracker, StandingsOptions, build_standings, get_standings_options
from kerbhud.providers.demo import DEMO_FEATURES, STAGES, TOUR, DemoProvider


def at(stage, t):
    d = DemoProvider(stage)
    d._t0 = time.monotonic() - t
    return d.poll()


CHECKS = {
    "standings_pneus_em_letras": lambda: _tire_letters_in_demo(),
    "standings_variacao_de_irating": lambda: _ir_delta_in_demo(),
    "standings_irating_colorido_sr_e_sof_por_classe": lambda: _ir_style_sr_sof_in_demo(),
    "slip_angle_na_telemetria_e_nos_inputs": lambda: _slip_in_demo(),
    "slip_angle_por_roda_so_lmu": lambda: _slip_wheels_in_demo(),
    "trackmap_amarela_por_setor_so_lmu": lambda: _sector_yellow_in_demo(),
    "stint_voltas_tempo_combustivel_pneus_e_ultimas_voltas": lambda: _stint_in_demo(),
    "luzes_de_economia_estimativa_de_onde_levantar": lambda: _lift_lights_in_demo(),
    "indicadores_largada_amarela_distancia_box_reparo_combustivel_transito": lambda: _indicators_in_demo(),
    "clima_e_previsao_em_modulos_separados": lambda: _weather_in_demo(),
    "standings_sof_no_rodape": lambda: _sof_in_demo(),
    "pneus_compactos_camada_interna": lambda: _compact_tires_in_demo(),
    "car_damage_em_texto_e_figura_com_suspensao": lambda: _damage_views_in_demo(),
    "delta_setores_quanto_ficou_atras_do_melhor": lambda: _sector_gaps_in_demo(),
    "standings_ordem_das_colunas_a_escolha": lambda: _column_order_in_demo(),
    "standings_status_da_sessao_icone_ou_nome": lambda: _session_style_in_demo(),
    "standings_ganho_perda_da_ultima_volta": lambda: _last_gain_in_demo(),
    "pneu_da_frente_e_de_tras_diferentes_lmu": lambda: _rear_tires_in_demo(),
    "relative_sem_tempo_de_corrida_volta_sr_dr": lambda: _relative_options_in_demo(),
    "combustivel_com_linhas_e_colunas_a_escolha": lambda: _fuel_rows_in_demo(),
    "standings_visivel_em_treino_se_a_opcao_for_desligada": lambda: not build_standings(
        at("treino", 5), get_standings_options({"hide_until_timed": False})).hidden
    and len(build_standings(at("treino", 5), get_standings_options({"hide_until_timed": False})).rows) > 1,
    "standings_escondido_ate_1o_tempo": lambda: build_standings(at("treino", 5), StandingsOptions()).hidden
    and not build_standings(at("treino", 12), StandingsOptions()).hidden,
    "pilotos_saem_ficam_apagados": lambda: any(not c.in_session for c in _race_end()),
    "fim_de_corrida_todos_saem": lambda: all(not c.in_session for c in _race_end()),
    "varias_classes_e_cabecalhos": lambda: len({c.class_name for c in at("corrida", 5).cars}) >= 3,
    "uma_classe_so": lambda: len({c.class_name for c in at("monoclasse", 5).cars}) == 1,
    "poucos_pilotos": lambda: len(at("poucos", 5).cars) <= 4,
    "nrg_so_nas_categorias_que_tem": lambda: NrgTracker().visible(at("sem_nrg", 5))
    and at("sem_nrg", 5).player().energy_pct is None
    and any(c.energy_pct is not None for c in at("sem_nrg", 5).cars),
    "estilo_lmu_sem_ir_licenca_incidentes": lambda: all(c.irating is None for c in at("lmu", 5).cars)
    and at("lmu", 5).session.incidents is None,
    "etiquetas_curtas_de_categoria": lambda: {class_style(c.class_name).label for c in at("formulas", 5).cars}
    == {"F1600", "FVee", "MX-5"},
    "marcas_pequenas_adess_duqueine_ligier": lambda: {"adess", "duqueine"} <= {
        __import__("kerbhud.core.brands", fromlist=["x"]).brand_for(c.vehicle_raw).key
        for c in at("lmu", 5).cars if c.class_name == "LMP3"},
    "icones_de_rank_lmu": lambda: len({at("lmu", t).profile.contact_badge for t in range(0, 35, 5)}) >= 5
    and at("lmu", 5).profile.safety_rank == "S3"
    and len({at("lmu", t).profile.driver_rank for t in range(0, 35, 7)}) >= 4,
    "atalho_pula_para_a_proxima_etapa": lambda: _skip_changes_stage(),
    "piloto_dirigindo_ou_fora_do_carro": lambda: at("treino", 1).driving is False and at("corrida", 5).driving is True,
    "motor_e_configuracao_resilientes": lambda: _resilient_engine_and_settings(),
    "fabricante_pela_equipe_no_lmu": lambda: _lmu_team_brands(),
    "tempo_da_sessao_com_segundos": lambda: _session_time_has_seconds(),
    "sugestao_de_melhoria_e_aviso_de_atualizacao": lambda: _suggestion_and_update_notice(),
    "digflag_uma_bandeira_por_vez": lambda: "others" not in _read_src("ui/digflag_module.py").split("def paint_content")[1],
    "abs_tc_dourado_e_travamento_no_inputs": lambda: _assists_in_demo(),
    "delta_de_volta_e_setores": lambda: _timing_in_demo("delta_s"),
    "historico_de_voltas_e_stints_em_csv": lambda: _session_log_in_demo()[0],
    "media_das_ultimas_5_voltas": lambda: _session_log_in_demo()[1],
    "melhor_volta_teorica": lambda: _timing_in_demo("theoretical_s"),
    "circulo_de_atrito": lambda: _gforce_in_demo(),
    "ritmo_de_quem_esta_na_frente_e_atras": lambda: _pace_in_demo(),
    "spotter_janelas_separadas_distancia_e_largura": lambda: "spotter_right" in __import__("kerbhud.core.layout", fromlist=["MODULES"]).MODULES and _spotter_pill_moves_in_demo(),
    "spotter_capsula_com_pilula": lambda: _spotter_pill_moves_in_demo(),
    "pneus_em_anel_no_standings": lambda: len({c.tire for c in at("corrida", 20).cars if c.tire}) >= 4
    and "tire_ring" in _read_src("ui/standings_module.py"),
    "rivais_a_frente_e_atras": lambda: _rivals_in_demo(),
    "estimativa_de_pit": lambda: _pit_in_demo(),
    "combustivel_economizando": lambda: _saver_in_demo(),
    "picos_do_acelerador_ao_reduzir_a_marcha": lambda: _downshift_blips_in_demo(),
    "led_de_rpm_igual_ao_do_jogo_iracing": lambda: "DriverCarSLLastRPM" in _read_src("providers/iracing.py") and "shift_blink" in _read_src("core/model.py"),
    "led_de_rpm_aprende_a_troca_no_lmu": lambda: "ShiftLearner" in _read_src("providers/lmu.py"),
    "digflag_lmu_amarela_nao_fica_presa": lambda: "WINDOW_S" in _read_src("core/sectorflags.py"),
    "digflag_lmu_bandeira_de_chegada": lambda: "FinishWatch" in _read_src("providers/lmu.py"),
    "overlays_mais_fluidas": lambda: "REPAINT_HZ" in _read_src("ui/module_base.py") and "PreciseTimer" in _read_src("ui/overlay_manager.py"),
    "radar_cor_pela_situacao_do_carro": lambda: _radar_lap_kinds_in_demo() >= 1,
    "radar_aneis_de_distancia_e_marcas": lambda: all(k in OPTION_KEYS_RADAR for k in ("rings", "ring_labels", "angle_marks", "cross", "show_background")),
    "radar_carros_somem_na_borda": lambda: "edge_fade" in OPTION_KEYS_RADAR,
    "radar_carros_girados_como_na_pista": lambda: _radar_angles_in_demo(),
    "int_e_gap_ao_vivo_no_iracing": lambda: "live_gaps" in _read_src("providers/iracing.py") and "CarIdxEstTime" in _read_src("core/livegap.py") + _read_src("providers/iracing.py"),
    "volante_do_inputs_escolhivel": lambda: "formula" in _read_src("core/wheels.py") and "wheel_style" in _read_src("core/module_options.py"),
    "fade_ao_aparecer_e_sumir": lambda: "fade_hide" in _read_src("ui/overlay_manager.py") and "begin_fade_in" in _read_src("ui/overlay_manager.py"),
    "pneus_ultima_leitura_do_pit": lambda: tire_view(at("corrida", 15)).stale and not tire_view(at("corrida", 5)).stale,
    "digflag_azul_antes_da_amarela": lambda: __import__("kerbhud.core.model", fromlist=["x"]).FLAG_PRIORITY.index("blue")
        < __import__("kerbhud.core.model", fromlist=["x"]).FLAG_PRIORITY.index("yellow"),
    "pneus_com_temperatura_em_destaque": lambda: all(c.temp_c is not None and all(t is not None for t in c.temps)
                                                       for c in tire_view(at("corrida", 12)).cells.values()),
    "escala_pelo_quadrado_vermelho": lambda: _corner_drag_scales_and_wheel_does_not(),
    "standings_linhas_topo_e_em_volta": lambda: _standings_top_and_around(),
    "standings_multiclasse_e_fonte": lambda: _standings_multiclass_and_font(),
    "standings_tamanho_do_cabecalho_e_dos_pilotos": lambda: _standings_sizes(),
    "posicao_ao_vivo_na_corrida": lambda: _live_order_matches_positions(),
    "mapa_por_posicao_estimada_iracing": lambda: _estimated_map_ok(),
    "mapa_grava_mesmo_com_box_na_reta": lambda: _map_with_pit_on_the_straight(),
    "piloto_na_garagem": lambda: at("treino", 1).in_garage is True and at("treino", 20).in_garage is False,
    "disputas_e_voltas_a_frente_atras": lambda: max(c.laps_behind_leader for c in at("corrida", 25).cars) > 0,
    "pits_e_abandono": lambda: {CarStatus.PITS, CarStatus.OUT} <= {c.status for c in at("corrida", 25).cars},
    "piloto_ieieu": lambda: all(at(k, 5).player() is not None and at(k, 5).player().driver_name == "ieieu"
                                for k in TOUR if k != "treino")
    and at("treino", 20).player().driver_name == "ieieu",
    "mapa_do_circuito": lambda: _map_done("corrida") and _map_done("lmu"),
    "combustivel_medido_e_abastecer": lambda: _fuel_view().fuel.per_lap and _fuel_view().fuel.add > 0,
    "reparo_iracing": lambda: at("box", 20).damage.repair_required_s > 0
    and at("box", 50).damage.repair_required_s == 0,
    "avarias_por_regiao": lambda: max(at("lmu", 20).damage.zones) == 2 and at("lmu", 20).damage.detached
    and max(at("lmu", 33).damage.zones) == 0,
    "contador_batidas_e_fora_de_pista_lmu": lambda: _incident_counts() == (2, 2),
    "selo_de_rank_no_lugar_da_bandeira": lambda: build_standings(at("lmu", 12), StandingsOptions()).player.badge
    in ("rookie", "good", "trusted", "warning", "probation", "creator", "driver", "staff")
    and build_standings(at("corrida", 5), StandingsOptions()).player.badge is None,
    "pneus_temperatura_pressao_desgaste": lambda: {c.temp_state for t in range(0, 35, 2)
                                                   for c in tire_view(at("lmu", t)).cells.values()} >= {"cold", "ok", "hot"}
    and tire_view(at("lmu", 26)).cells["rr"].flat
    and tire_view(at("lmu", 30)).cells["fl"].wear_pct < tire_view(at("lmu", 2)).cells["fl"].wear_pct,
    "bandeiras_digflag": lambda: _primary_flag("corrida", 14) == "yellow" and _primary_flag("corrida", 22) == "blue"
    and _primary_flag("corrida", 27) == "debris" and _primary_flag("corrida", 75) == "checkered"
    and _primary_flag("corrida", 10) is None,
    "spotter_iracing_carro_ao_lado": lambda: at("corrida", 5).side_traffic == (0, 0)
    and at("corrida", 15).side_traffic == (1, 0) and at("corrida", 17).side_traffic == (1, 1)
    and at("corrida", 17).pose is None,
    "spotter_lmu_por_geometria": lambda: side_traffic(at("lmu", 5)) == (0, 0) and side_traffic(at("lmu", 13)) == (1, 0)
    and side_traffic(at("lmu", 15)) == (1, 1),
    "radar_com_carros_ao_redor": lambda: any(abs(c.x) > 2.0 for c in radar_view(at("lmu", 15), 30.0).cars)
    and radar_view(at("lmu", 15)).lateral_real and not radar_view(at("corrida", 17)).lateral_real
    and len(radar_view(at("corrida", 5), 60.0).cars) >= 1,
    "radar_alerta_carro_vindo_de_tras": lambda: _behind_alert_levels("lmu") >= {0, 1, 2},
    "radar_meia_lua_lateral": lambda: _side_glow_sides("lmu") >= {"left", "right"},
    "radar_so_aparece_com_carro_perto": lambda: _radar_near_flags("lmu") == {True, False},
    "spotter_barras_com_posicao_do_carro": lambda: len({round(o, 1) for o in _spotter_offsets("lmu")}) >= 3,
    "pneus_tres_zonas_e_volta": lambda: len(set(tire_view(at("corrida", 20)).cells["fl"].temps)) == 3
    and tire_view(at("corrida", 20)).cells["fl"].low_wear is not None and tire_view(at("corrida", 20)).lap is not None,
    "spotter_animacao_carro_ao_lado": lambda: _spotter_active_sides("lmu") >= {0, 1},
    "trackmap_movimento_suave_lmu": lambda: _smoothing_helps("lmu"),
    "digflag_painel_de_leds": lambda: led_pattern(FLAG_CODE["caution"])[0] and _primary_flag("corrida", 34) == "caution",
    "bandeiras_e_pneus": lambda: all(c.country for c in at("corrida", 5).cars)
    and len({c.tire for c in at("corrida", 5).cars}) >= 3,
}


def _walk(stage, t0, t1, step):
    d = DemoProvider(stage)
    t = t0
    while t < t1:
        d._t0 = time.monotonic() - t
        yield d.poll()
        t += step


def _map_done(stage):
    from kerbhud.core.trackmap import TrackRecorder, map_cars
    rec = TrackRecorder(None)
    shape = None
    for snap in _walk(stage, 0, 35, 0.04):
        shape = rec.update(snap) or shape
    return shape is not None and len(map_cars(snap, shape)) >= 8


def _corner_drag_scales_and_wheel_does_not():
    """A escala muda arrastando o quadrado vermelho (modo de edição); a roda não faz mais isso."""
    from pathlib import Path
    import kerbhud
    src = (Path(kerbhud.__file__).parent / "ui" / "module_base.py").read_text(encoding="utf-8")
    return "_scale_by_drag" in src and "self.zoom(1.0 + 0.05 * steps)" not in src


def _read_src(rel):
    from pathlib import Path
    import kerbhud
    return (Path(kerbhud.__file__).parent / rel).read_text(encoding="utf-8")


OPTION_KEYS_RADAR = {o.key for o in specs_for("radar")}


def _radar_snaps():
    for k in range(0, 400):
        yield at("lmu", k * 0.5)


def _radar_lap_kinds_in_demo():
    from kerbhud.core.radar import lap_kind, radar_view
    kinds = set()
    for s in _radar_snaps():
        for rc in radar_view(s, 60.0).cars:
            kinds.add(lap_kind(rc, s))
    return len(kinds)


def _radar_angles_in_demo():
    from kerbhud.core.radar import car_angle_deg
    s = next(_radar_snaps())
    return any(car_angle_deg(s, c) is not None for c in s.cars if not c.is_player)


def _timing_in_demo(field):
    """Um provedor contínuo (a referência de volta precisa de histórico)."""
    d = DemoProvider("corrida")
    base = time.monotonic()
    for k in range(0, 1400):
        d._t0 = base - k * 0.1
        snap = d.poll()
        t = snap.timing if snap is not None else None
        if t is not None and getattr(t, field) is not None:
            return True
    return False


def _sector_gaps_in_demo():
    """Com a opção ligada, o Delta do DEMO mostra quanto cada setor da última volta ficou atrás do melhor."""
    from kerbhud.core.laptiming import sector_gaps
    d = DemoProvider("corrida")
    base = time.monotonic()
    for k in range(0, 1400):
        d._t0 = base - k * 0.1
        snap = d.poll()
        t = snap.timing if snap is not None else None
        if t is not None and t.last_sectors and t.best_sectors and any(g is not None for g in sector_gaps(t.last_sectors, t.best_sectors)):
            return True
    return False


def _session_log_in_demo():
    """O DEMO alimenta o gravador de CSV (pasta temporária): sai voltas.csv/stints.csv e a média das últimas voltas aparece."""
    import tempfile
    from pathlib import Path
    from kerbhud.core.sessionlog import SessionLogger
    d = DemoProvider("corrida")
    base = time.monotonic()
    clock = [0.0]
    avg = False
    with tempfile.TemporaryDirectory() as tmp:
        log = SessionLogger(Path(tmp), mono=lambda: clock[0])
        for k in range(0, 3000):
            d._t0 = base - k * 0.1
            clock[0] = k * 0.1
            snap = d.poll()
            if snap is None:
                continue
            log.on_snapshot(snap)
            if snap.timing is not None and getattr(snap.timing, "avg_s", None):
                avg = True
        # o DEMO reinicia a corrida em ciclo: cada reinício é uma sessão nova (pasta nova)
        ok = any((f / "voltas.csv").exists() and (f / "stints.csv").exists()
                 and (f / "voltas.csv").read_text(encoding="utf-8-sig").count("\n") >= 2
                 for f in Path(tmp).iterdir()) and "DEMO" in log.folder.name
    return ok, avg


def _gforce_in_demo():
    gs = [at("corrida", k * 0.5).inputs for k in range(0, 120)]
    gs = [i for i in gs if i is not None]
    return any(i.lat_g and abs(i.lat_g) > 0.5 for i in gs) and any(i.long_g and i.long_g < -0.5 for i in gs) \
        and any(i.long_g and i.long_g > 0.3 for i in gs)


def _pace_in_demo():
    from kerbhud.core.pace import PaceTracker
    d = DemoProvider("corrida")
    base = time.monotonic()
    tr = PaceTracker()
    v = None
    for k in range(0, 1400):
        d._t0 = base - k * 0.1
        snap = d.poll()
        if snap is not None and snap.player() is not None:
            v = tr.update(snap)
    return v is not None and v.ahead is not None and v.ahead.diff_avg is not None and v.behind is not None \
        and v.behind.closing is not None


def _spotter_pill_moves_in_demo():
    from kerbhud.core.spotter import SpotterTracker, pill_target
    spots = set()
    for stage in ("lmu", "corrida"):  # LMU (geometria) e iRacing (estimado pela distância na pista)
        spots_stage = _pill_spots(stage, SpotterTracker, pill_target)
        if len(spots_stage) < 3:
            return False
        spots |= spots_stage
    return True


def _pill_spots(stage, SpotterTracker, pill_target):
    d = DemoProvider(stage)
    base = time.monotonic()
    tr = SpotterTracker()
    spots = set()
    for k in range(0, 400):
        d._t0 = base - k * 0.1
        snap = d.poll()
        if snap is None:
            continue
        sides = tr.update(snap)
        if sides and any(sides):
            for i in (0, 1):
                if sides[i]:
                    spots.add(round(pill_target(tr.offsets[i], sides[i]), 1))
    return spots


def _rivals_in_demo():
    from kerbhud.core.rivals import RivalTracker
    d = DemoProvider("corrida")
    base = time.monotonic()
    tr = RivalTracker()
    max_pits, roles = 0, set()
    for k in range(0, 700):
        d._t0 = base - k * 0.1
        snap = d.poll()
        if snap is None or snap.player() is None:
            continue
        v = tr.update(snap, 3, 3, "all")
        for r in v.rows:
            roles.add(r.role)
            max_pits = max(max_pits, r.pits)
    return roles == {"ahead", "me", "behind"} and max_pits >= 1


def _box_snaps():
    d = DemoProvider("box")
    base = time.monotonic()
    for k in range(0, 700):
        d._t0 = base - k * 0.1
        snap = d.poll()
        if snap is not None and snap.player() is not None:
            yield k * 0.1, snap


def _pit_in_demo():
    from kerbhud.core.pitstop import PitTracker
    tr = PitTracker()
    v = None
    for now, snap in _box_snaps():
        v = tr.update(snap, now, manual_loss=20)
    return v is not None and v.in_box_s is not None and v.exit is not None and v.loss_s == 20.0


def _saver_in_demo():
    from kerbhud.core.fuel import FuelTracker
    from kerbhud.core.fuelsaver import build_saver
    ft = FuelTracker()
    states = set()
    for _now, snap in _box_snaps():
        fv = ft.update(snap)
        sv = build_saver(fv.fuel, snap.player().lap_dist_pct)
        if sv.target is not None and sv.avg is not None:
            states.add(sv.state)
    return len(states) >= 2


def _downshift_blips_in_demo():
    """O DEMO reduz marchas com acelerada: a linha do acelerador tem um pico na hora da redução."""
    last, blips = 0, 0
    for k in range(0, 600):
        i = at("corrida", k * 0.2).inputs
        if i is None or i.gear < 1:
            continue
        if last >= 2 and i.gear < last:
            around = [at("corrida", (k + d) * 0.2).inputs for d in range(-2, 5)]
            if any(x is not None and x.throttle > 0.05 for x in around):
                blips += 1
        last = i.gear
    return blips >= 2


def _assists_in_demo():
    """O DEMO mostra ABS, TC e travamento em algum ponto da volta."""
    seen = set()
    for k in range(0, 600):
        i = at("corrida", k * 0.2).inputs
        if i is not None:
            for name in ("abs_active", "tc_active", "lockup"):
                if getattr(i, name) is True:
                    seen.add(name)
    return seen == {"abs_active", "tc_active", "lockup"}


def _standings_lines(options):
    from kerbhud.core.standings import StandingsRow, build_standings, get_standings_options, select_lines_by_counts
    opts = get_standings_options(options)
    view = build_standings(at("corrida", 12), opts)
    return [ln for ln in select_lines_by_counts(view.groups, 40, opts) if isinstance(ln, StandingsRow)]


def _standings_top_and_around():
    """Minha classe mostra o topo + a janela em volta de mim, e o que o usuário escolher vale."""
    me = at("corrida", 12).player()
    own = lambda opts: [r for r in _standings_lines(opts) if r.class_label and r.car.class_name == me.class_name]  # noqa: E731
    return any(r.is_player for r in own({})) and len(own({"top_rows": 1, "around_rows": 3})) < len(own({"top_rows": 5, "around_rows": 9}))


def _standings_sizes():
    """XS/S/M/L mudam a altura da barra do topo e a das linhas; "S" é o tamanho de sempre."""
    from kerbhud.core.standings import FOOTER_H, PAD_BOTTOM, ROW_H, TOP_H, get_standings_options, standings_design_size
    base = get_standings_options({})
    big = get_standings_options({"header_size": "L", "driver_size": "L"})
    small = get_standings_options({"header_size": "XS", "driver_size": "XS"})
    return (base.top_h == TOP_H and base.row_h == ROW_H and big.top_h > TOP_H > small.top_h and big.row_h > ROW_H > small.row_h
            and standings_design_size({"driver_size": "L"})[0] > standings_design_size({})[0])


def _standings_multiclass_and_font():
    """"Outras classes" 0 e 0 esconde as outras categorias; a fonte escolhida é guardada."""
    from kerbhud.core.standings import get_standings_options
    me = at("corrida", 12).player()
    both = {r.car.class_name for r in _standings_lines({})}
    mine = {r.car.class_name for r in _standings_lines({"other_top": 0, "other_around": 0})}
    return len(both) > 1 and mine == {me.class_name} and get_standings_options({"font": "Roboto"}).font == "Roboto"


def _suggestion_and_update_notice():
    """Botão de sugestões (abre a página de nova issue com modelo) e aviso de versão nova (faixa dispensável por versão)."""
    from kerbhud.core.feedback import suggestion_url
    from kerbhud.core.updatenotice import UpdateNotice
    n = UpdateNotice()
    ok = n.banner_visible("9.9.9") and n.should_balloon("9.9.9") and not n.should_balloon("9.9.9")
    n.dismiss("9.9.9")
    from kerbhud.core.feedback import FIELDS, build_submission, encode_form
    sent = encode_form(build_submission("Ideia de teste para o overlay", "", "iRacing", "", "0.17.13")).decode()
    return ok and not n.banner_visible("9.9.9") and n.banner_visible("10.0.0") \
        and suggestion_url("Alezin-web/KerbHUD", "0.17.13").startswith("https://github.com/Alezin-web/KerbHUD/issues/new?") \
        and all(f"{FIELDS[k]}=" in sent for k in ("idea", "simulator", "version"))


def _session_time_has_seconds():
    """A barra da sessão mostra decorrido / total com segundos (00:10:00 / 02:00:00)."""
    import re
    from kerbhud.core.sessioninfo import build_session_bar
    t = build_session_bar(at("corrida", 5)).time_text
    return bool(re.fullmatch(r"\d\d:\d\d:\d\d / \d\d:\d\d:\d\d", t))


def _lmu_team_brands():
    """No LMU a fabricante vem da tabela equipe/número (o nome do carro só cita a equipe)."""
    from kerbhud.core.brands import brand_for_car, set_overrides
    set_overrides([])
    f = lambda v, c: getattr(brand_for_car(None, v, None, c, "lmu"), "key", None)
    return (f("Proton Competition 2025 #99:WEC 99_25_X", "Hypercar") == "porsche"
            and f("Proton Competition 2025 #11:WEC 11_25_X", "LMP2") == "oreca")


def _resilient_engine_and_settings():
    """O DEMO roda no mesmo motor: um erro numa leitura não o derruba, e um settings.json corrompido não impede de abrir."""
    import tempfile
    import time
    from pathlib import Path
    from kerbhud.core.engine import Engine, load_settings
    from kerbhud.providers.demo import DemoProvider
    with tempfile.TemporaryDirectory() as d:
        bad = Path(d) / "settings.json"
        bad.write_text("{ isto não é json", encoding="utf-8")
        cfg = load_settings(bad)
        if cfg["simulator"] != "auto" or not (Path(d) / "settings.json.bad").exists():
            return False
    cfg["simulator"] = "demo"
    demo = DemoProvider()
    real_poll, state = demo.poll, {"n": 0}

    def flaky():
        state["n"] += 1
        if state["n"] in (2, 3):
            raise RuntimeError("erro de leitura simulado")
        return real_poll()

    demo.poll = flaky
    eng = Engine(cfg, providers={"demo": demo, "iracing": DemoProvider(), "lmu": DemoProvider()})
    eng.start()
    t0 = time.time()
    while time.time() - t0 < 3 and state["n"] < 8:
        time.sleep(0.02)
    alive = eng._thread.is_alive()
    eng.stop()
    return alive and state["n"] >= 8 and eng.latest().is_demo


def _live_order_matches_positions():
    """A posição mostrada na corrida segue a ordem na pista (voltas + fração), como a "posição ao vivo" do iRacing."""
    from kerbhud.core.liveorder import LiveOrder
    for t in (6, 12, 18, 24, 30):
        s = at("corrida", t)
        live = LiveOrder().order(s.cars)
        shown = [c.idx for c in sorted((c for c in s.cars if c.position and c.idx in live), key=lambda c: c.position)]
        if len(live) < 5 or live != shown:
            return False
    return True


def _estimated_map_ok():
    """DEMO no estilo iRacing: só o piloto tem posição, e ela é estimada (origem deslocada + deriva); o mapa fecha mesmo assim."""
    import math
    from kerbhud.core.model import CAP_PLAYER_XY_ESTIMATED
    from kerbhud.core.trackmap import TrackRecorder
    first = at("corrida", 5)
    if CAP_PLAYER_XY_ESTIMATED not in first.capabilities or any(c.world_x is not None for c in first.cars if not c.is_player):
        return False
    rec, shape = TrackRecorder(None), None
    for s in _walk("corrida", 0, 35, 0.04):
        shape = rec.update(s) or shape
    if shape is None:
        return False
    (x0, y0), (x1, y1) = shape.xy_at(0.0), shape.xy_at(0.9975)
    return math.hypot(x1 - x0, y1 - y0) < 60.0


def _map_with_pit_on_the_straight():
    """Traçado volta pronto mesmo quando o box cobre a reta de largada (caso de pistas como Navarra)."""
    import dataclasses
    import math
    from kerbhud.core.model import CarState, CarStatus, Inputs, SessionState, Sim, Snapshot
    from kerbhud.core.trackmap import TrackRecorder
    rec, shape = TrackRecorder(None), None
    for i in range(0, 3001):
        pct = (i / 3000) % 1.0
        t = 2 * math.pi * pct
        pit = pct >= 0.94 or pct < 0.07
        me = CarState(idx=0, driver_name="me", is_player=True, lap_dist_pct=pct, world_x=500 * math.cos(t), world_z=500 * math.sin(t),
                      status=CarStatus.PITS if pit else CarStatus.RUNNING)
        s = Snapshot(sim=Sim.IRACING, connected=True, cars=[me], player_idx=0, inputs=Inputs(speed_ms=20.0 if pit else 60.0),
                     session=SessionState(active=True, track_name="Navarra", track_length_m=3900.0))
        shape = rec.update(s) or shape
    return shape is not None


def _tire_letters_in_demo():
    """O DEMO (estilo LMU) tem carros com o mesmo pneu nos quatro cantos (MMMM) e carros com frente e trás diferentes."""
    view = build_standings(at("lmu", 12), get_standings_options({"tire_style": "letters"}))
    letters = [r.tire_letters for r in view.rows if r.tire_letters]
    return any(len(set(x)) == 1 for x in letters) and any(len(set(x)) == 2 for x in letters)


def _ir_delta_in_demo():
    """Na corrida do DEMO (iRacing) há variação projetada de iRating no Standings, e a coluna alarga quando a opção está ligada."""
    from kerbhud.core.standings import column_layout
    view = build_standings(at("corrida", 20), get_standings_options({}))
    wid = lambda o: next(c.w for c in column_layout(get_standings_options(o)) if c.key == "license")  # noqa: E731
    return any(r.ir_delta for r in view.rows) and wid({}) > wid({"show_ir_delta": False})


def _ir_style_sr_sof_in_demo():
    """No DEMO (iRacing, corrida) há variação projetada, SR e SOF por classe com as opções novas ligadas."""
    snap = at("corrida", 20)
    o = get_standings_options({"ir_style": "tinted", "show_sr": True, "class_sof": True})
    view = build_standings(snap, o)
    return o.ir_style == "tinted" and any(r.ir_delta for r in view.rows) and any(r.license_sr_text for r in view.rows) \
        and any(g.sof for g in view.groups)


def _slip_in_demo():
    """O DEMO traz slip angle (positivo e negativo) e o canal novo da Telemetria existe, desligado por padrão."""
    from kerbhud.core.viewmodel import CHANNELS, get_channels
    vals = [s.inputs.slip_deg for s in _walk("corrida", 0, 60, 0.5) if s.inputs is not None and s.inputs.slip_deg is not None]
    return ("slip" in CHANNELS and get_channels({})["slip"] is False and get_channels({"channels": {"slip": True}})["slip"]
            and min(vals, default=0) < -2 and max(vals, default=0) > 2)


def _slip_wheels_in_demo():
    """No DEMO do LMU cada roda tem slip (a dianteira maior); no estilo iRacing não há slip por roda."""
    from kerbhud.core.slipwheels import slip_wheels
    lmu = [slip_wheels(s) for s in _walk("lmu", 5, 15, 1.0)]
    return all(v and all(x is not None for x in v.values()) for v in lmu) and slip_wheels(at("corrida", 5)) is None


def _sector_yellow_in_demo():
    """No DEMO do LMU um setor fica sob amarela e vira trecho no mapa; fora da amarela não há trecho."""
    from kerbhud.core.sectormap import yellow_spans
    on = at("lmu", 14).session
    off = at("lmu", 20).session
    return bool(yellow_spans(on.sector_starts, on.sector_yellow)) and not yellow_spans(off.sector_starts, off.sector_yellow)


def _stint_in_demo():
    """No DEMO o stint conta voltas, combustível e pneus, e lista as últimas voltas com a diferença para a melhor."""
    from kerbhud.core.stint import StintTracker
    t, v = StintTracker(), None
    for k, s in enumerate(_walk("corrida", 0, 60, 0.5)):
        v = t.update(s, k * 0.5)
    return bool(v and v.laps >= 2 and v.fuel_used_l and v.avg_s and v.best_s and len(v.rows) >= 2)


def _lift_lights_in_demo():
    """No DEMO o combustível não chega ao fim: depois de uma volta limpa, as luzes de economia se aproximam e acendem."""
    from kerbhud.core.fuel import FuelTracker
    from kerbhud.core.fuelsaver import build_saver
    from kerbhud.core.liftpoints import LiftAdvisor
    ft, adv, seen = FuelTracker(), LiftAdvisor(), set()
    for k, s in enumerate(_walk("corrida", 0, 200, 0.05)):
        fv = ft.update(s)
        m = fv.fuel if fv.fuel is not None else fv.energy
        me = s.player()
        sv = build_saver(m, me.lap_dist_pct if me is not None else None)
        seen.add(adv.update(s, k * 0.05, sv.save_pct).state)
    return {"approach", "lift"} <= seen


def _indicators_in_demo():
    """Somando as etapas do DEMO, todas as faixas do painel acendem; o amarelo do LMU traz distância e lado."""
    from kerbhud.core.indicators import KEYS, IndicatorTracker
    seen, yellow = set(), set()
    for stage, end in (("corrida", 60), ("lmu", 40), ("box", 60)):
        t = IndicatorTracker()
        for k, s in enumerate(_walk(stage, 0, end, 0.25)):
            for i in t.update(s, k * 0.25):
                if i.lit:
                    seen.add(i.key)
                    if i.key == "yellow" and i.detail:
                        yellow.add(i.detail)
    return seen >= set(KEYS) and any(d.endswith("m>") or d.startswith("<") for d in yellow)


def _sof_in_demo():
    """No DEMO (iRacing) o rodapé do Standings mostra o SOF; desligando a opção, ele some."""
    on = build_standings(at("corrida", 20), get_standings_options({}))
    off = build_standings(at("corrida", 20), get_standings_options({"show_sof": False}))
    return any(c.label == "SOF" for c in on.chips) and not any(c.label == "SOF" for c in off.chips)


def _weather_in_demo():
    """O DEMO traz clima agora e previsão de 4 horários; a chuva varia (passa de seco a chuva)."""
    from kerbhud.core.weather import weather_view
    views = [weather_view(s) for s in _walk("corrida", 0, 60, 1.0)]
    return (all(v.has_data and v.forecast and len(v.forecast) == 4 for v in views)
            and min(v.rain_pct for v in views) < 5 and max(v.rain_pct for v in views) > 30)


def _compact_tires_in_demo():
    """No DEMO (LMU) a camada interna existe e difere da banda; o visual compacto tem tamanho próprio e menor."""
    from kerbhud.core.tireview import tire_view, tires_design_size
    v = tire_view(at("lmu", 10))
    c = v.cells["fl"]
    return (c.has_inner and c.inner_c is not None and c.inner != c.temps
            and tires_design_size({"view": "compact"})[0] < tires_design_size({})[0])


def _damage_views_in_demo():
    """Texto: Body/Aero/Susp/Tyre com dados no DEMO (LMU); figura: roda solta e pneu furado aparecem por canto."""
    from kerbhud.core.damage import damage_view, get_damage_view_mode
    v = damage_view(at("lmu", 22))
    w = damage_view(at("lmu", 26))
    return (v.body is not None and v.aero is not None and v.susp == "danger" and v.susp_corners.get("fl") == "danger"
            and w.tyre == "danger" and w.tyre_corners.get("rr") == "danger"
            and get_damage_view_mode({"view": "text"}) == "text" and get_damage_view_mode({}) == "figure")


def _column_order_in_demo():
    """As colunas do Standings do DEMO podem ser reordenadas sem mudar a largura do módulo."""
    from kerbhud.core.standings import column_layout, standings_design_size
    order = ["name", "pos", "num", "last", "best", "status"]
    keys = [c.key for c in column_layout(get_standings_options({"column_order": order}))]
    view = build_standings(at("corrida", 20), get_standings_options({"column_order": order}))
    return keys[:3] == ["name", "pos", "num"] and keys.index("status") > keys.index("num") and standings_design_size({"column_order": order}) == standings_design_size({}) \
        and len(view.rows) > 3


def _session_style_in_demo():
    """O status da sessão tem nome e ícone no DEMO; as três escolhas são válidas."""
    view = build_standings(at("corrida", 20), StandingsOptions())
    ok = {s: get_standings_options({"session_style": s}).session_style for s in ("icon", "name", "both")}
    return bool(view.bar.name and view.bar.letter != "?" and ok == {"icon": "icon", "name": "name", "both": "both"})


def _last_gain_in_demo():
    """Depois de completar voltas, o DEMO mostra quem ganhou (negativo) e quem perdeu (positivo) na última volta."""
    from kerbhud.core.standings import LapGainTracker
    tr = LapGainTracker()
    gains = {}
    for snap in _walk("corrida", 0, 60, 0.5):
        gains = tr.update(snap)
    return bool(gains) and any(v > 0 for v in gains.values())


def _rear_tires_in_demo():
    """No estilo LMU alguns carros têm o pneu de trás diferente do da frente."""
    view = build_standings(at("lmu", 12), StandingsOptions())
    return any(r.tire_rear and r.tire_rear != r.tire for r in view.rows) and any(not r.tire_rear for r in view.rows)


def _relative_options_in_demo():
    """O Relative do DEMO tem rodapé (tempo de corrida e volta) e SR/DR para esconder pelas opções."""
    from kerbhud.core.relative import FOOTER_H, get_relative_options, relative_design_size
    snap = at("corrida", 20)
    has_ranks = any(c.license_class or c.license_sr is not None for c in snap.cars) or snap.profile.driver_rank or snap.profile.safety_rank
    smaller = relative_design_size({"show_race_time": False, "show_lap": False})[1] == relative_design_size({})[1] - FOOTER_H
    return bool(has_ranks and smaller and not get_relative_options({"show_sr": False}).show_sr)


def _fuel_rows_in_demo():
    """No DEMO a última volta e o alvo por volta existem, então as linhas ÚLT e ALVO mostram número."""
    from kerbhud.core.fuel import fuel_row_usage, get_fuel_layout
    view = _fuel_view()
    m = view.fuel
    lay = get_fuel_layout({"row_avg": False, "row_max": False, "row_min": False, "row_last": True, "row_need": True,
                           "col_add": False, "show_history": False})
    return (lay.rows == ("last", "need") and "add" not in lay.cols and not lay.history
            and fuel_row_usage(m, "last") is not None and fuel_row_usage(m, "need") is not None)


def _fuel_view():
    from kerbhud.core.fuel import FuelTracker
    tr = FuelTracker()
    view = None
    for snap in _walk("box", 0, 28, 0.1):
        view = tr.update(snap)
    return view


def _spotter_active_sides(stage):
    """Lados do spotter que acendem (e portanto animam) durante a etapa: 0 = esquerda, 1 = direita."""
    from kerbhud.core.spotter import SpotterTracker
    tr = SpotterTracker()
    out = set()
    for snap in _walk(stage, 0, 35, 0.2):
        out |= {i for i, n in enumerate(tr.update(snap) or (0, 0)) if n}
    return out


def _spotter_offsets(stage):
    """Posições (m) em que o carro ao lado aparece na barra do spotter durante a etapa."""
    from kerbhud.core.spotter import SpotterTracker
    tr = SpotterTracker()
    out = []
    for snap in _walk(stage, 0, 35, 0.2):
        tr.update(snap)
        out += [o for o in tr.offsets if o is not None]
    return out


def _radar_near_flags(stage):
    """Durante a etapa há momentos COM carro perto (radar aparece) e SEM (radar some)."""
    from kerbhud.core.radar import SHOW_M_CORE
    return {any(rc.distance <= SHOW_M_CORE for rc in radar_view(s, 30.0).cars) for s in _walk(stage, 0, 35, 0.5)}


def _smoothing_helps(stage):
    """No estilo LMU (posição a ~8 Hz) a posição suavizada de algum carro tem passos menores que a posição crua."""
    from kerbhud.core.smooth import PointSmoother
    clock = [0.0]
    sm = PointSmoother(clock=lambda: clock[0])
    raw_max, sm_max, last_raw, last_sm = {}, {}, {}, {}
    for i, snap in enumerate(_walk(stage, 3, 8, 0.016)):
        clock[0] = i * 0.016
        raw = {c.idx: (c.world_x, c.world_z) for c in snap.cars if not c.is_player and c.world_x is not None}
        sm.update(raw)
        pos = sm.frame()
        for k, r in raw.items():
            if k in last_raw and i > 60:  # (o começo é aquecimento: a velocidade ainda não foi estimada)
                raw_max[k] = max(raw_max.get(k, 0.0), math.hypot(r[0] - last_raw[k][0], r[1] - last_raw[k][1]))
                sm_max[k] = max(sm_max.get(k, 0.0), math.hypot(pos[k][0] - last_sm[k][0], pos[k][1] - last_sm[k][1]))
            last_raw[k], last_sm[k] = r, pos[k]
    return any(sm_max[k] < raw_max[k] * 0.6 for k in raw_max if raw_max[k] > 1.0)


def _side_glow_sides(stage):
    """Lados em que a meia-lua lateral do radar acende durante a etapa."""
    from kerbhud.core.radar import side_levels
    sides = set()
    for snap in _walk(stage, 0, 35, 0.25):
        sides |= {k for k, v in side_levels(radar_view(snap, 30.0).cars).items() if v}
    return sides


def _behind_alert_levels(stage):
    """Níveis (0 sem alerta, 1 amarelo, 2 vermelho) da linha de alerta do carro que chega por trás."""
    from kerbhud.core.radar import RadarSmoother, approaching_from_behind, proximity
    clock = [0.0]
    sm = RadarSmoother(clock=lambda: clock[0])
    levels = set()
    for i, snap in enumerate(_walk(stage, 20, 30, 0.05)):
        clock[0] = i * 0.05
        sm.update(radar_view(snap, 60.0))
        for rc in sm.frame().cars:
            if rc.y < -1.0 and abs(rc.x) < 4.5:
                levels.add(proximity(rc) if approaching_from_behind(rc) else 0)
    return levels


def _primary_flag(stage, t):
    return DigFlagTracker().update(at(stage, t)).primary


def _incident_counts():
    from kerbhud.core.incidents import IncidentCounter
    c = IncidentCounter()
    for snap in _walk("lmu", 0, 35, 0.05):
        c.update(snap)
    return c.hits, c.offs


def _skip_changes_stage():
    """Ctrl+Alt+N (e o item do menu) chamam next_stage(): o roteiro tem de ir para a etapa seguinte."""
    d = DemoProvider("tour")
    first = d._where(d._now())[0]
    d.next_stage()
    second = d._where(d._now())[0]
    return first == TOUR[0] and second == TOUR[1]


def _race_end():
    from kerbhud.core.roster import Roster
    r = Roster()
    s = None
    for t in (10, 40, 55, 70, 75, 79):
        s = r.update(at("corrida", t))
    return s.cars


# ---- Mega Att 3.0 (0.20.0) ---------------------------------------------- #
def _m3_new_columns():
    """No DEMO as colunas novas do Standings (modelo, paradas, stint, pedido de pit) têm conteúdo."""
    from kerbhud.core import carstats
    st = carstats.CarStats()
    opts = get_standings_options({})
    seen = {"model": False, "stops": False, "stint": False, "pitreq": False}
    for snap in _walk("corrida", 0, 79, 1.0):
        st.update(snap)
        view = build_standings(snap, opts, None, None, None, None, st)
        for r in view.rows:
            seen["model"] |= bool(r.model)
            seen["stops"] |= bool(r.stops)
            seen["stint"] |= r.stint_laps is not None
    seen["pitreq"] = any(snap.pit_request for snap in _walk("box", 0, 60, 0.5))
    return all(seen.values())


def _m3_favorites():
    """Um favorito escrito pelo nome aparece destacado na lista do DEMO."""
    snap = at("corrida", 20)
    name = next(c.driver_name for c in snap.cars if not c.is_player and c.driver_name)
    opts = get_standings_options({"struct": None, "favorites": name.split()[0]})
    view = build_standings(snap, opts)
    return any(r.favorite for r in view.rows)


def _m3_header_temps():
    w = at("corrida", 20).weather
    return w is not None and w.air_c is not None and w.track_c is not None


def _m3_recent_laps():
    from kerbhud.core import laphistory
    h = laphistory.LapHistory()
    opts = get_standings_options({})
    got = False
    for snap in _walk("corrida", 0, 79, 1.0):
        h.update(snap)
        view = build_standings(snap, opts, None, None, None, h)
        got |= any(r.recent_text not in ("", "—") for r in view.rows)
    return got


def _m3_relative_approach():
    from kerbhud.core.relative import RelativeTracker, get_relative_options
    tr = RelativeTracker()
    opts = get_relative_options({})
    got = False
    for k, snap in enumerate(_walk("corrida", 10, 60, 0.5)):
        v = tr.update(snap, opts, now=k * 0.5)
        got |= any(e.closing_rate for e in v.ahead + v.behind)
    return got


def _m3_trackmap_corners_and_sectors():
    from kerbhud.core.corners import detect_corners
    from kerbhud.providers.demo import _track_xy
    pts = [_track_xy(i / 400) for i in range(400)]
    return len(detect_corners(pts)) >= 3 and len(at("corrida", 20).session.sector_starts) == 3


def _m3_auto_profiles_ignore_demo():
    """Perfis automáticos nunca trocam o layout no DEMO (não há jogo nem pista de verdade)."""
    from kerbhud.core.autoprofile import context_of
    return context_of(at("corrida", 20)) is None


def _h_nrg_only_for_classes_with_it():
    """No DEMO (LMU) as classes sem NRG terminam antes da coluna NRG; as que têm usam a largura toda."""
    from kerbhud.core.standings import HeaderLine, column_layout, columns_width, nrg_line_widths
    snap = at("lmu", 20)
    opts = get_standings_options({"columns": {"nrg": True}})
    cols = column_layout(opts)
    lines = []
    for g in build_standings(snap, opts).groups:
        lines.append(HeaderLine(g.label, g.color, len(g.rows)))
        lines.extend(g.rows)
    w = nrg_line_widths(lines, cols, columns_width(cols))
    return min(w) < max(w)


def _h_times_visible_when_anyone_has_one():
    """No treino do DEMO, quando outro piloto já tem tempo as colunas de tempo aparecem mesmo que o seu ainda não."""
    from kerbhud.core.standings import times_hidden
    opts = get_standings_options({})
    shown = False
    for snap in _walk("treino", 0, 60, 1.0):
        me = snap.player()
        others = any((c.best_lap or c.last_lap) for c in snap.cars if not c.is_player)
        if others and me is not None and not (me.best_lap or me.last_lap):
            shown |= not times_hidden(snap, opts)
    return shown


def _h_race_times_wait_for_first_lap():
    """A corrida do DEMO já tem voltas; sem elas (largada) as colunas ficam escondidas com a opção ligada, e com elas aparecem."""
    from kerbhud.core.standings import times_hidden
    opts = get_standings_options({"times_after_lap_race": True})
    snap = at("corrida", 20)
    shown = not times_hidden(snap, opts)
    for c in snap.cars:
        c.best_lap = c.last_lap = None
    return shown and times_hidden(snap, opts)


def _t_tags_per_driver():
    """No DEMO (corrida) aparecem a bandeira quadriculada, a preta, o cronômetro roxo e o tempo no pit."""
    from kerbhud.core.tags import PitTimer
    opts = get_standings_options({"tag_show": True})
    timer = PitTimer()
    kinds = set()
    for t in range(0, 40):
        snap = at("corrida", float(t))
        snap.timestamp = float(t)
        timer.update(snap)
        for r in build_standings(snap, opts, pit=timer).rows:
            kinds |= {tg.kind for tg in r.tags}
    return {"finish", "black", "purple", "pit_live", "pit_last"} <= kinds


def _t_relative_alert():
    """Corrida do DEMO: a classe mais rápida chega por trás ("HYPER 0.9s · +1 LMP2") e as bandeiras do roteiro aparecem."""
    from kerbhud.core import alerts
    from kerbhud.core.relative import RelativeTracker, get_relative_options
    tr = RelativeTracker()
    opts = get_relative_options({"alert_show": True, "alert_s": 5})
    cls = flag = False
    for k, snap in enumerate(_walk("corrida", 0, 70, 0.5)):
        v = tr.update(snap, opts, now=k * 0.5)
        b = alerts.class_banner(v.behind, opts.extra.alert, snap.sim)
        cls |= bool(b and "+1" in b.text)
        flag |= alerts.flag_banner(snap.session.flags, opts.extra.alert) is not None
    return cls and flag


def _t_bar_items():
    """Cabeçalho/rodapé: no DEMO todo item escolhível tem valor (óleo, TC, ABS, BB, umidade, hora da pista, grip...)."""
    from kerbhud.core import baritems
    from kerbhud.core.sessioninfo import build_session_bar
    seen = set()
    for stage in ("corrida", "treino"):
        for t in range(0, 40, 2):
            snap = at(stage, float(t))
            seen |= {it.key for it in baritems.bar_items(baritems.ITEMS, snap, build_session_bar(snap))}
    return seen == set(baritems.ITEMS)


def _t_wind_monitor():
    """Clima e Vento: no DEMO o vento gira em volta do carro (contra, a favor e lateral) e todos os itens têm valor."""
    from kerbhud.core import windmon as W
    o = W.get_wind_options({})
    kinds, rows = set(), set()
    for t in range(0, 60):
        snap = at("corrida", float(t))
        kinds.add(W.wind_kind(snap.weather.wind_rel_deg))
        rows |= {r.key for r in W.item_rows(snap, o)}
    o = W.get_wind_options({"w_sky": True})
    rows = {r.key for t in range(0, 60) for r in W.item_rows(at("corrida", float(t)), o)}
    return {"de frente", "de trás", "da direita", "da esquerda"} <= kinds and rows >= set(W.ITEMS) - {"wind"}


def _t_obs_link():
    """Link de OBS: funciona com qualquer simulador (inclusive o DEMO): todo módulo tem página e quadro."""
    from kerbhud.core import obslink as OL
    from kerbhud.core.layout import COMPANIONS, MODULES
    mods = [m for m in MODULES if m not in COMPANIONS]
    frames, interest = OL.FrameStore(), OL.Interest()
    return all(OL.route(f"/m/{m}", frames, interest, 30, 8765, mods, {})[0] == 200 and
               OL.route(f"/frame/{m}.png", frames, interest, 30, 8765, mods, {})[0] == 200 for m in mods)


def _t_brakes():
    """Freios: no DEMO os discos passam por frio/ideal/quente e as freadas viram registros (entrada → saída, G)."""
    from kerbhud.core import brakes as B
    tr, levels = B.BrakeTracker(), set()
    o = B.get_brake_options({})
    for k, snap in enumerate(_walk("corrida", 5, 40, 0.1)):
        snap.timestamp = 1000.0 + k * 0.1
        tr.update(snap)
        levels |= {w.level for w in B.brake_view(snap, o).wheels}
    return len(tr.history) >= 3 and {"warm", "ok", "hot"} <= levels


def _t_powertrain():
    """Motor + Híbrido: no DEMO a bateria entrega e recupera, e o aviso de água quente aparece."""
    states, warn = set(), False
    for snap in _walk("corrida", 0, 60, 0.25):
        if snap.hybrid is not None:
            states.add(snap.hybrid.state)
        warn |= bool(snap.engine and snap.engine.warnings)
    return {"deploy", "regen"} <= states and warn


def _t_track_notes():
    """Notas de pista: o DEMO tem notas de exemplo e, depois de uma volta, a nota da próxima curva aparece."""
    from kerbhud.core import tracknotes as TN
    from kerbhud.core.corners import detect_corners
    from kerbhud.core.trackmap import TrackRecorder
    rec, shape, seen = TrackRecorder(None), None, set()
    for snap in _walk("corrida", 0, 150, 0.1):
        shape = rec.update(snap) or shape
        if shape is not None:
            cs = detect_corners(shape.points)
            me = snap.player()
            if me is None:
                continue
            seen |= {u.number for u in TN.upcoming(me.lap_dist_pct, cs, TN.DEMO_NOTES, snap.session.track_length_m, 400)}
    return shape is not None and len(seen) >= 2


def _t_lap_book():
    """Histórico de voltas: no DEMO as voltas completas entram na lista, com setores e combustível."""
    from kerbhud.core import lapbook as LB
    book = LB.LapBook()
    for snap in _walk("corrida", 0, 200, 0.1):
        book.update(snap)
    return len(book.laps) >= 2 and any(r.fuel_l is not None for r in book.laps)


def _t_pit_limiter():
    """Limitador de pit: na etapa "box" o carro entra nos boxes com o limitador ligado e o limite conhecido."""
    from kerbhud.core import pitlimiter as PL
    o = PL.get_limiter_options({})
    states = set()
    for snap in _walk("box", 0, 120, 0.5):
        v = PL.limiter_view(snap, o)
        if v.in_pits and v.limiter_on:
            states.add(v.state)
    return bool(states - {"none"})


CHECKS.update({
    "limitador_de_pit": _t_pit_limiter,
    "historico_de_voltas": _t_lap_book,
    "notas_de_pista": _t_track_notes,
    "motor_e_hibrido": _t_powertrain,
    "freios_discos_e_desempenho_de_freada": _t_brakes,
    "link_de_obs": _t_obs_link,
    "clima_e_vento_bussola_e_itens": _t_wind_monitor,
    "cabecalho_e_rodape_personalizaveis": _t_bar_items,
    "standings_colunas_modelo_paradas_stint_pedido_de_pit": _m3_new_columns,
    "standings_favoritos_destacados": _m3_favorites,
    "standings_cabecalho_com_temperaturas": _m3_header_temps,
    "standings_melhor_volta_recente": _m3_recent_laps,
    "relative_aproximacao_e_afastamento": _m3_relative_approach,
    "trackmap_curvas_e_setores": _m3_trackmap_corners_and_sectors,
    "perfis_automaticos_ignoram_o_demo": _m3_auto_profiles_ignore_demo,
    "standings_nrg_so_nas_classes_que_tem": _h_nrg_only_for_classes_with_it,
    "standings_corrida_tempos_so_depois_da_1a_volta": _h_race_times_wait_for_first_lap,
    "standings_tempos_aparecem_quando_alguem_fez_tempo": _h_times_visible_when_anyone_has_one,
    "standings_etiquetas_por_piloto": _t_tags_per_driver,
    "relative_aviso_de_bandeira_e_classe_mais_rapida": _t_relative_alert,
})


class TestDemoCoversEveryFeature(unittest.TestCase):
    def test_every_declared_feature_has_a_check_and_a_real_stage(self):
        self.assertEqual(set(DEMO_FEATURES), set(CHECKS), "recurso novo? acrescente a verificação em CHECKS")
        for feat, stage in DEMO_FEATURES.items():
            self.assertIn(stage, STAGES, feat)
            self.assertIn(stage, TOUR, f"{feat}: etapa fora do roteiro completo")

    def test_every_feature_is_visible_in_the_demo(self):
        for feat, check in CHECKS.items():
            with self.subTest(feat):
                self.assertTrue(check(), feat)


if __name__ == "__main__":
    unittest.main()
