"""Estrutura do Standings: favoritos, espaço entre classes, itens do cabeçalho e colunas por sessão. Sem Qt."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .model import CarState
from .textfmt import is_race

HEADER_ITEMS = ("time", "incidents", "lap", "count", "sof", "air", "track")
HEADER_LABELS = {"time": "Tempo da sessão", "incidents": "Incidentes", "lap": "Volta", "count": "Quantidade de pilotos",
                 "sof": "SOF (força do grid)", "air": "Temperatura do ar", "track": "Temperatura da pista"}
DEFAULT_HEADER = ("time", "incidents", "lap", "count")  # na ordem de sempre
SESSION_KINDS = ("practice", "qualify", "race")
SESSION_LABELS = {"practice": "Colunas no treino", "qualify": "Colunas na qualificação", "race": "Colunas na corrida"}


@dataclass(frozen=True)
class StructOpts:
    group_gap: bool = False  # espaço extra acima do cabeçalho de cada classe (a partir da segunda)
    favorites: tuple = ()  # nomes (parte do nome) ou #número de carro que ficam sempre visíveis e destacados
    fav_color: str = "pink"
    header_items: tuple = DEFAULT_HEADER  # itens da linha de cima, na ordem escolhida
    session_columns: bool = False  # colunas diferentes em treino / qualificação / corrida
    columns_practice: Optional[frozenset] = None
    columns_qualify: Optional[frozenset] = None
    columns_race: Optional[frozenset] = None
    footer_items: tuple = ()  # itens do rodapé, na ordem (o último encosta na direita)


def session_kind(session_type: Optional[str]) -> str:
    if is_race(session_type):
        return "race"
    return "qualify" if "qual" in (session_type or "").lower() else "practice"


def parse_favorites(raw) -> tuple:
    if not isinstance(raw, str):
        return ()
    out = []
    for part in raw.replace(";", ",").split(","):
        t = part.strip().lower()
        if t and t not in out:
            out.append(t)
    return tuple(out[:30])


def is_favorite(car: CarState, favs: tuple) -> bool:
    if not favs or car.is_player:
        return False
    name = (car.driver_name or "").lower()
    num = (car.car_number or "").lower().lstrip("#")
    for f in favs:
        if f.startswith("#"):
            if num and num == f[1:]:
                return True
        elif f in name:
            return True
    return False


def get_struct(o: dict, column_keys, default_columns) -> StructOpts:
    from .rowstyle import PALETTE
    o = o if isinstance(o, dict) else {}
    from .baritems import parse_items
    items = parse_items(o.get("header_items"), DEFAULT_HEADER, HEADER_ITEMS)

    def cols(key):
        r = o.get(key)
        if not isinstance(r, dict):
            return None
        return frozenset(k for k in column_keys if (r[k] if isinstance(r.get(k), bool) else k in default_columns))

    fav_color = o.get("fav_color")
    return StructOpts(o.get("group_gap") is True, parse_favorites(o.get("favorites")),
                      fav_color if fav_color in PALETTE else "pink", items, o.get("session_columns") is True,
                      cols("columns_practice"), cols("columns_qualify"), cols("columns_race"),
                      parse_items(o.get("footer_items"), ()))


def effective_columns(base: frozenset, st: StructOpts, session_type: Optional[str]) -> frozenset:
    """Colunas da sessão atual: com "colunas por sessão" ligado, cada tipo usa o seu conjunto (se a pessoa definiu)."""
    if not st.session_columns:
        return base
    mine = {"practice": st.columns_practice, "qualify": st.columns_qualify, "race": st.columns_race}[session_kind(session_type)]
    return base if mine is None else mine
