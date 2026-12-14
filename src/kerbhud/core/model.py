"""Modelo de dados padronizado.

Todos os providers (iRacing, LMU, DEMO) produzem um `Snapshot`. Os módulos
visuais só conhecem este modelo, nunca as APIs dos simuladores.

Regra de ouro do projeto: **nenhum valor é inventado**. Quando uma informação
não está disponível, o campo é `None` e o nome da capacidade correspondente
não aparece em `Snapshot.capabilities`.
"""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Optional


class Sim(str, Enum):
    IRACING = "iracing"
    LMU = "lmu"
    DEMO = "demo"
    NONE = "none"


class CarStatus(str, Enum):
    RUNNING = "running"
    PITS = "pits"
    GARAGE = "garage"
    OUT = "out"  # abandonou / fora do mundo
    DISQUALIFIED = "dsq"
    FINISHED = "finished"


class ProfileSource(str, Enum):
    LIVE = "live"  # lido do simulador em tempo real
    MANUAL = "manual"  # informado pelo usuário nas configurações
    UNAVAILABLE = "unavailable"


# Capacidades: o que o provider atual realmente consegue entregar.
CAP_STANDINGS = "standings"
CAP_GAPS = "gaps"
CAP_BEST_LAST_LAP = "best_last_lap"
CAP_CAR_NUMBER = "car_number"
CAP_CAR_MODEL = "car_model"
CAP_CLASS = "class"
CAP_INPUTS = "inputs"
CAP_STEERING_ANGLE = "steering_angle"
CAP_SHIFT_LIGHTS_SIM = "shift_lights_sim"  # fornecido pelo simulador
CAP_SHIFT_LIGHTS_DERIVED = "shift_lights_derived"  # calculado por RPM
CAP_TRACKMAP_PCT = "trackmap_pct"  # só posição percentual na volta
CAP_TRACKMAP_XY = "trackmap_xy"  # coordenadas de mundo
CAP_PROFILE_IRATING = "profile_irating"
CAP_PROFILE_LICENSE = "profile_license"
CAP_PROFILE_RANKS = "profile_ranks"  # Driver Rank / Safety Rank
CAP_TIRE = "tire"  # composto de pneu de cada carro
CAP_ENERGY = "energy"  # energia virtual / bateria dos carros
CAP_INCIDENTS = "incidents"  # contagem de incidentes do piloto
CAP_FUEL = "fuel"  # combustível do carro do piloto
CAP_DAMAGE = "damage"  # avarias do carro do piloto (LMU: amassados por região; iRacing: tempo de reparo)
CAP_TIRE_DETAIL = "tire_detail"  # temperatura / pressão / desgaste por roda do carro do piloto
CAP_FLAGS = "flags"  # bandeiras mostradas ao piloto
CAP_SIDE_TRAFFIC = "side_traffic"  # carros ao lado (o simulador informa: iRacing CarLeftRight)
CAP_POSE = "pose"  # orientação do carro do piloto: permite achar carros ao lado e montar o radar (LMU)
CAP_CONTACT = "contact"  # batidas e saídas de pista do piloto, contadas a partir da telemetria (LMU)
CAP_PLAYER_XY_ESTIMATED = "player_xy_estimated"  # posição do piloto ESTIMADA por velocidade x rumo (iRacing sem Lat/Lon): só serve para gravar o traçado
CAP_PLAYER_XY = "player_xy"  # só o carro do piloto tem coordenadas (iRacing: GPS Lat/Lon); serve para gravar o traçado


@dataclass
class DriverProfile:
    """Perfil do piloto local (NÃO é telemetria ao vivo)."""

    license_class: Optional[str] = None  # R, D, C, B, A, P
    license_sr: Optional[float] = None  # Safety Rating numérico (iRacing)
    irating: Optional[int] = None
    driver_rank: Optional[str] = None  # LMU
    safety_rank: Optional[str] = None  # LMU (texto, ex.: "S3")
    contact_badge: Optional[str] = None  # LMU: Driver Contact Badge (Rookie, Good, Trusted, Warning, Probation, Creator, Driver, Staff)
    source: ProfileSource = ProfileSource.UNAVAILABLE
    notes: list[str] = field(default_factory=list)


G_MS2 = 9.80665  # aceleração da gravidade, para converter m/s² em G


@dataclass
class Inputs:
    throttle: float = 0.0  # 0..1 (pedal pressionado)
    brake: float = 0.0  # 0..1
    clutch: float = 0.0  # 0..1 (1 = pedal totalmente pressionado)
    steering: float = 0.0  # -1..1 (negativo = esquerda)
    steering_deg: Optional[float] = None  # graus no volante, positivo = direita
    gear: int = 0  # -1 = ré, 0 = neutro
    rpm: float = 0.0
    rpm_max: Optional[float] = None
    speed_ms: float = 0.0
    shift_pct: Optional[float] = None  # 0..1, 1 = hora de trocar
    shift_source: Optional[str] = None  # "sim" | "derived"
    shift_blink: Optional[bool] = None  # LEDs piscando (hora de trocar) segundo o próprio jogo; None = calcular pelo shift_pct
    abs_active: Optional[bool] = None  # ABS atuando agora (None = o simulador não informa)
    tc_active: Optional[bool] = None  # controle de tração atuando agora (None = não informa)
    lockup: Optional[bool] = None  # roda travando (derivado no LMU; None = não dá para saber)
    lat_g: Optional[float] = None  # força lateral em G; positivo = o carro acelera para a DIREITA (curva à direita); None = não informa
    throttle_applied: Optional[float] = None  # acelerador que o carro recebeu (inclui auto-blip e corte do TC); None = não informa
    long_g: Optional[float] = None  # força longitudinal em G; positivo = acelerando, negativo = freando; None = não informa
    pit_limiter: Optional[bool] = None  # limitador de velocidade dos boxes ligado (None = não informa)
    slip_deg: Optional[float] = None  # slip angle do corpo (°); positivo = anda para a direita do nariz; None = não dá para saber (ver core/slip.py)

    @property
    def speed_kmh(self) -> float:
        return self.speed_ms * 3.6

    @property
    def speed_mph(self) -> float:
        return self.speed_ms * 2.2369362921


@dataclass
class CarState:
    idx: int
    driver_name: str = ""
    team_name: Optional[str] = None
    car_number: Optional[str] = None
    car_model: Optional[str] = None
    class_name: Optional[str] = None
    class_color: Optional[str] = None  # "#rrggbb"
    position: Optional[int] = None
    class_position: Optional[int] = None
    laps_completed: Optional[int] = None
    lap_dist_pct: Optional[float] = None  # 0..1
    best_lap: Optional[float] = None  # segundos
    last_lap: Optional[float] = None
    gap_leader: Optional[float] = None  # segundos
    laps_behind_leader: Optional[int] = None
    gap_ahead: Optional[float] = None  # segundos para o carro à frente
    est_lap_time: Optional[float] = None
    status: CarStatus = CarStatus.RUNNING
    is_player: bool = False
    irating: Optional[int] = None
    license: Optional[str] = None  # ex.: "A 3.45"
    world_x: Optional[float] = None  # metros (somente LMU)
    world_z: Optional[float] = None
    fwd_x: Optional[float] = None  # direção da frente do carro no mundo (vetor unitário x/z; somente LMU)
    fwd_z: Optional[float] = None
    license_class: Optional[str] = None  # R, D, C, B, A, P (iRacing)
    license_sr: Optional[float] = None  # Safety Rating numérico (iRacing)
    tire: Optional[str] = None  # composto normalizado: S, M, H, W, I... (None = desconhecido)
    tire_rear: Optional[str] = None  # composto do pneu de trás, quando o jogo informa (LMU); None = não informado
    energy_pct: Optional[float] = None  # 0..100, energia virtual (LMU) quando o carro usa
    vehicle_raw: Optional[str] = None  # texto bruto do carro, usado para inferir a marca
    country: Optional[str] = None  # código ISO em minúsculas (ex.: "br", "gb-eng"); None = desconhecido
    under_yellow: Optional[bool] = None  # carro numa zona de bandeira amarela (LMU `mUnderYellow`); None = não informa
    in_session: bool = True  # False = piloto que SAIU da sessão (lembrado pelo `Roster`, mostrado apagado)
    pit_stops: Optional[int] = None  # paradas feitas, quando o jogo informa (LMU `mNumPitstops`); None = não informa
    penalties: Optional[int] = None  # penalidades pendentes, quando o jogo informa (LMU `mNumPenalties`)
    pit_request: Optional[bool] = None  # pediu parada nos boxes, quando o jogo informa (LMU `mPitState` == 1; VERIFICAR no jogo)


@dataclass
class FuelState:
    """Combustível do carro do piloto (litros). Fonte: telemetria; nada é estimado aqui."""
    level_l: Optional[float] = None
    capacity_l: Optional[float] = None  # tanque; None = o simulador não informa


#: regiões de dano do LMU (ordem de `mDentSeverity`): frente, frente-esq., esquerda, trás-esq., trás, trás-dir.,
#: direita, frente-dir.  VERIFICAR a ordem no jogo.
DAMAGE_ZONES = ("front", "front_left", "left", "rear_left", "rear", "rear_right", "right", "front_right")


@dataclass
class CarDamage:
    """Avarias do carro do piloto. Cada fonte preenche só o que realmente informa (o resto fica None)."""
    zones: Optional[list[int]] = None  # 8 valores 0..2 na ordem de DAMAGE_ZONES (LMU)
    detached: Optional[bool] = None  # peça solta (LMU)
    overheating: Optional[bool] = None  # motor superaquecendo (LMU)
    repair_required_s: Optional[float] = None  # tempo de reparo obrigatório nos boxes (iRacing)
    repair_optional_s: Optional[float] = None  # reparo opcional (iRacing)
    tow_s: Optional[float] = None  # tempo de reboque restante (iRacing)


@dataclass
class WeatherSlot:
    """Uma previsão: daqui a `minutes` minutos (só quando o simulador publica; nada é inventado)."""
    minutes: int
    air_c: Optional[float] = None
    rain_pct: Optional[float] = None  # 0..100
    sky: Optional[str] = None  # clear | partly | cloudy | overcast | rain


@dataclass
class WeatherState:
    """Clima agora. Cada fonte preenche só o que informa; `forecast` é None quando o simulador não publica previsão."""
    air_c: Optional[float] = None
    track_c: Optional[float] = None
    rain_pct: Optional[float] = None  # chuva caindo agora (0..100)
    wetness_pct: Optional[float] = None  # pista molhada (0 = seca, 100 = encharcada)
    sky: Optional[str] = None  # clear | partly | cloudy | overcast | rain
    forecast: Optional[list] = None  # lista de WeatherSlot
    humidity_pct: Optional[float] = None  # umidade relativa do ar (0..100); só o iRacing informa
    wind_ms: Optional[float] = None  # velocidade do vento (m/s)
    wind_rel_deg: Optional[float] = None  # de ONDE o vento vem, em graus a partir do bico do carro (horário; 0 = de frente)
    heading_deg: Optional[float] = None  # para onde o carro aponta, em graus a partir do NORTE (horário); só o iRacing


TIRE_CORNERS = ("fl", "fr", "rl", "rr")  # dianteira esq., dianteira dir., traseira esq., traseira dir.


@dataclass
class TireWheel:
    """Uma roda. Cada fonte preenche só o que realmente informa."""
    temp_c: Optional[float] = None  # média da banda de rodagem (°C)
    optimal_c: Optional[float] = None  # temperatura ideal do composto, se o simulador informa (LMU)
    pressure_kpa: Optional[float] = None
    wear_pct: Optional[float] = None  # 100 = pneu novo, desce com o uso
    temps_c: Optional[tuple[float, float, float]] = None  # temperatura esquerda/centro/direita da banda (°C), se informada
    wear_zones: Optional[tuple[float, float, float]] = None  # desgaste esquerda/centro/direita (100 = novo), se informado
    inner_c: Optional[tuple[float, float, float]] = None  # temperatura da CAMADA INTERNA esquerda/centro/direita (°C), se informada (LMU)
    slip_deg: Optional[float] = None  # slip angle DESTA roda (°, sinal = lado do deslize); só o LMU informa (estimado de velocidades do contato)
    flat: Optional[bool] = None
    detached: Optional[bool] = None
    stale: bool = False  # True = o simulador não está informando agora; são os últimos valores reais (ex.: do último pit)


@dataclass
class TireSet:
    wheels: dict[str, TireWheel] = field(default_factory=dict)  # chaves de TIRE_CORNERS
    compound: Optional[str] = None  # texto do composto (LMU)


#: bandeiras que o overlay sabe mostrar, da MAIS para a MENOS importante
FLAG_PRIORITY = ("red", "black", "disqualify", "repair", "blue", "yellow", "caution", "debris", "white",
                 "checkered", "green")


@dataclass
class PlayerPose:
    """Orientação do carro do piloto no mundo (vetores unitários no plano X/Z)."""
    forward: tuple[float, float]
    left: tuple[float, float]


@dataclass
class ContactState:
    """Leituras brutas para contar batidas e saídas de pista do piloto (quem conta é `core/incidents.py`)."""
    impact_et: Optional[float] = None  # instante da última batida (muda a cada impacto novo)
    impact_mag: Optional[float] = None  # intensidade dessa batida
    wheels_off: Optional[int] = None  # rodas sobre grama/terra/brita (0..4)


@dataclass
class SessionState:
    active: bool = False
    track_name: Optional[str] = None
    track_length_m: Optional[float] = None
    session_type: Optional[str] = None  # Practice / Qualify / Race ...
    time_remaining_s: Optional[float] = None
    laps_total: Optional[int] = None
    flag: Optional[str] = None  # green / fcy / checkered ...
    in_realtime: Optional[bool] = None
    elapsed_s: Optional[float] = None  # tempo decorrido da sessão
    total_s: Optional[float] = None  # duração total (sessões por tempo)
    incidents: Optional[int] = None  # incidentes do piloto local (iRacing)
    incident_limit: Optional[int] = None  # limite da sessão; None = ilimitado/desconhecido
    sector_yellow: Optional[list] = None  # amarela por setor (lista de bool na ordem da volta); None = o simulador não informa
    sector_starts: Optional[list] = None  # início de cada setor (0..1, o primeiro é 0.0); None = desconhecido
    flags: list[str] = field(default_factory=list)  # bandeiras mostradas AO PILOTO agora (ver FLAG_PRIORITY)
    start_phase: Optional[str] = None  # largada: "ready" | "set" | "go" (iRacing) | "lights" (LMU, ver start_lights); None = fora da largada
    start_lights: Optional[tuple] = None  # (luzes acesas, total) na contagem de largada (LMU)
    pit_limit_kph: Optional[float] = None  # limite de velocidade nos boxes, quando o simulador informa (iRacing)
    time_of_day_s: Optional[float] = None  # hora do dia NA PISTA, em segundos desde a meia-noite (VERIFICAR no jogo)
    grip: Optional[str] = None  # aderência/borracha da pista como o jogo descreve (iRacing: texto; LMU: nível); None = não informa


@dataclass
class EngineState:
    """Motor do carro do piloto. None = o simulador não informa (cada carro publica o que tem)."""
    water_c: Optional[float] = None
    oil_c: Optional[float] = None
    oil_press_bar: Optional[float] = None  # iRacing
    fuel_press_bar: Optional[float] = None  # iRacing
    voltage: Optional[float] = None  # iRacing
    boost_bar: Optional[float] = None  # pressão do turbo (LMU) / coletor (iRacing)
    map: Optional[int] = None  # mapa do motor elétrico/potência (LMU: mMotorMap)
    map_max: Optional[int] = None
    warnings: tuple = ()  # "water" | "oil_temp" | "oil_press" | "fuel_press" | "stalled" | "overheat" | "rev_limit"


@dataclass
class HybridState:
    """Parte híbrida (iRacing GTP/LMDh, LMU Hypercar). None em tudo = carro sem híbrido."""
    soc_pct: Optional[float] = None  # carga da bateria (0..100)
    power_kw: Optional[float] = None  # + entregando (deploy), - recuperando (regen)
    state: Optional[str] = None  # "deploy" | "regen" | "idle"
    motor_temp_c: Optional[float] = None  # LMU
    motor_water_c: Optional[float] = None  # LMU
    regen_level: Optional[float] = None  # LMU: mRegen
    deploy_mode: Optional[float] = None  # iRacing: dcMGUKDeployMode
    regen_gain: Optional[float] = None  # iRacing: dcMGUKRegenGain
    lap_deploy_left_pct: Optional[float] = None  # iRacing: quanto ainda pode entregar nesta volta


@dataclass
class BrakeState:
    """Freios do carro do piloto, por roda (chaves de TIRE_CORNERS). None = o simulador não informa.
    * temps_c: temperatura do disco (°C) — LMU; o iRacing não publica.
    * pressure: pressão em cada roda de 0 a 1 (LMU) ou, no iRacing, a pressão na linha em bar (`pressure_bar`)."""
    temps_c: Optional[dict] = None
    pressure: Optional[dict] = None
    pressure_bar: Optional[dict] = None


@dataclass
class CarAids:
    """Ajustes e temperaturas do carro do piloto que o simulador informa (cabeçalho/rodapé). None = não informa."""
    oil_c: Optional[float] = None  # temperatura do óleo (°C)
    tc: Optional[float] = None  # nível do controle de tração escolhido no carro
    abs: Optional[float] = None  # nível do ABS
    bias_front_pct: Optional[float] = None  # balanço de freio: % na dianteira


@dataclass
class Snapshot:
    sim: Sim = Sim.NONE
    connected: bool = False
    is_demo: bool = False
    timestamp: float = field(default_factory=time.time)
    session: SessionState = field(default_factory=SessionState)
    inputs: Optional[Inputs] = None
    cars: list[CarState] = field(default_factory=list)
    player_idx: Optional[int] = None
    fuel: Optional[FuelState] = None
    damage: Optional[CarDamage] = None
    contact: Optional[ContactState] = None
    tires: Optional[TireSet] = None
    weather: Optional[WeatherState] = None  # clima (None = o simulador não informa)
    pit_request: Optional[bool] = None  # parada nos boxes pedida/planejada (None = o simulador não informa)
    side_traffic: Optional[tuple[int, int]] = None  # (carros à esquerda, à direita) quando o simulador informa
    pose: Optional[PlayerPose] = None
    timing: Optional[Any] = None  # `core.laptiming.LapTiming` do piloto (delta, setores, melhor teórica); None = sem dado
    in_garage: Optional[bool] = None  # piloto local na garagem (None = o simulador não informa)
    driving: Optional[bool] = None  # piloto DENTRO do carro, dirigindo (False = replay, tela de resultado, entre sessões; None = não informa)
    profile: DriverProfile = field(default_factory=DriverProfile)
    aids: Optional[CarAids] = None  # óleo, TC, ABS e balanço de freio do carro do piloto
    brakes: Optional[BrakeState] = None  # temperatura dos discos / pressão por roda
    engine: Optional[EngineState] = None  # água, óleo, pressões, turbo, mapa e avisos do motor
    hybrid: Optional[HybridState] = None  # bateria, deploy/regen (carros híbridos)
    capabilities: frozenset[str] = frozenset()
    warnings: list[str] = field(default_factory=list)
    status_text: str = ""
    #: valores brutos do provider, só para diagnóstico (`diag`) e validação com o jogo
    debug: dict[str, Any] = field(default_factory=dict)

    def player(self) -> Optional[CarState]:
        for c in self.cars:
            if c.idx == self.player_idx:
                return c
        return None

    def has(self, capability: str) -> bool:
        return capability in self.capabilities


def to_jsonable(obj: Any) -> Any:
    """Converte Snapshot (ou qualquer dataclass do modelo) em estrutura JSON."""
    if hasattr(obj, "__dataclass_fields__"):
        return to_jsonable(asdict(obj))
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, (set, frozenset)):
        return sorted(to_jsonable(v) for v in obj)
    if isinstance(obj, Enum):
        return obj.value
    return obj
