"""Primeira abertura: oferece baixar as logos de carros e as bandeiras (Qt-free, testado sem a interface).

A pergunta só aparece quando falta mesmo alguma coisa: quem já baixou (menu, .bat) ou colocou os próprios arquivos
não vê nada, e quem responde "Agora não" não é perguntado de novo. O download em si é o de sempre (`fetch_logos` /
`fetch_flags`), que nunca sobrescreve arquivos da pessoa.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .flags import ALL_CODES, installed_flags
from .logos import CANDIDATES, installed_logos

SETTING = "assets_prompt"  # "" (ainda não decidido) | "done" (nada a perguntar/baixado) | "declined" (disse "Agora não")
ENOUGH = 0.5  # com mais da metade do catálogo na pasta, conta como "já tem"


@dataclass(frozen=True)
class AssetsNeeds:
    logos: bool
    flags: bool

    @property
    def any(self) -> bool:
        return self.logos or self.flags


def _enough(have: int, total: int) -> bool:
    return total <= 0 or have > total * ENOUGH


def assets_needed(logos_dir: Path, flags_dir: Path) -> AssetsNeeds:
    """O que falta de verdade nas pastas (catálogo = marcas que existem no repositório de download)."""
    total_logos = sum(1 for v in CANDIDATES.values() if v)
    have_logos = len([k for k in installed_logos(logos_dir) if CANDIDATES.get(k)])
    return AssetsNeeds(not _enough(have_logos, total_logos), not _enough(len(installed_flags(flags_dir)), len(ALL_CODES)))


def should_ask(settings: dict, logos_dir: Path, flags_dir: Path) -> tuple[bool, AssetsNeeds]:
    """(perguntar agora?, o que falta). Não pergunta se a pessoa já decidiu ou se não falta nada."""
    needs = assets_needed(logos_dir, flags_dir)
    if str(settings.get(SETTING) or "") in ("done", "declined"):
        return False, needs
    return needs.any, needs
