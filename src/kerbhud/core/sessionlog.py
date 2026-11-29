"""Histórico de voltas e stints em arquivos CSV (sem Qt, testável).

Para cada sessão cria uma pasta com `voltas.csv` (uma linha por volta concluída) e `stints.csv` (um resumo por stint,
reescrito a cada volta). Só ESCREVE na pasta de dados do próprio KerbHUD; nunca toca em arquivos do jogo. O que o jogo
não informa fica em branco. Estilo do arquivo: em português usa ponto e vírgula e vírgula decimal (abre direto no Excel
brasileiro); nos demais, vírgula e ponto decimal.
"""
from __future__ import annotations

import csv
import io
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .laptiming import format_lap
from .log import get_logger
from .model import CarStatus, Sim, Snapshot

SLOW_FACTOR = 1.12  # volta mais de 12% mais lenta que a melhor do stint não entra na média
FINALIZE_TIMEOUT_S = 3.0  # espera o jogo atualizar "última volta" depois de cruzar a linha

LAP_COLUMNS = ("volta", "stint", "tipo", "tempo_s", "tempo", "setor1_s", "setor2_s", "setor3_s", "posicao",
               "posicao_classe", "combustivel_l", "consumo_l", "energia_pct", "pneu", "carro", "hora")
STINT_COLUMNS = ("stint", "volta_inicial", "volta_final", "voltas", "duracao_s", "media_s", "melhor_s",
                 "combustivel_final_l", "consumo_medio_l", "pneu", "encerrado")
EN_HEADERS = {"volta": "lap", "stint": "stint", "tipo": "type", "tempo_s": "time_s", "tempo": "time", "setor1_s": "sector1_s",
              "setor2_s": "sector2_s", "setor3_s": "sector3_s", "posicao": "position", "posicao_classe": "class_position",
              "combustivel_l": "fuel_l", "consumo_l": "fuel_used_l", "energia_pct": "energy_pct", "pneu": "tire",
              "carro": "car", "hora": "time_of_day", "volta_inicial": "first_lap", "volta_final": "last_lap",
              "voltas": "laps", "duracao_s": "duration_s", "media_s": "average_s", "melhor_s": "best_s",
              "combustivel_final_l": "end_fuel_l",
              "consumo_medio_l": "avg_fuel_used_l", "encerrado": "closed"}
EN_VALUES = {"normal": "normal", "box": "pit", "saida": "outlap", "sim": "yes", "nao": "no"}


def safe_name(text: Optional[str], default: str = "x") -> str:
    t = re.sub(r"[^0-9A-Za-z]+", "-", (text or "").strip()).strip("-")
    return (t or default)[:40]


class SessionLogger:
    def __init__(self, base_dir: Path, enabled: Callable[[], bool] = lambda: True,
                 style: Callable[[], str] = lambda: "pt-BR", clock: Callable[[], datetime] = datetime.now,
                 mono: Callable[[], float] = time.monotonic) -> None:
        self._base = Path(base_dir)
        self._enabled = enabled
        self._style = style
        self._clock = clock
        self._mono = mono
        self.folder: Optional[Path] = None  # pasta da sessão atual (criada na primeira volta gravada)
        self._broken = False
        self._reset_session()

    # ---- estado --------------------------------------------------------- #
    def _reset_session(self) -> None:
        self._key: Optional[tuple] = None
        self.folder = None
        self._prev_laps: Optional[int] = None
        self._pending: Optional[dict] = None
        self._last_seen_time: Optional[float] = None
        self._prev_last: Optional[float] = None
        self._pit_this_lap = False
        self._last_status = None
        self._prev_was_box = False
        self._prev_fuel_end: Optional[float] = None
        self._stint = 1
        self._laps: list[dict] = []  # linhas já gravadas (para o resumo dos stints)

    # ---- entrada -------------------------------------------------------- #
    def on_snapshot(self, snap: Snapshot) -> None:
        try:
            self._on_snapshot(snap)
        except Exception:  # noqa: BLE001 - o histórico nunca pode derrubar o motor
            get_logger().warning("Falha ao registrar o histórico de voltas", exc_info=True)

    def _on_snapshot(self, snap: Snapshot) -> None:
        me = snap.player() if snap.connected else None
        if me is None or not self._enabled():
            if me is None:
                self._reset_session()
            return
        key = (snap.sim, snap.session.track_name, snap.session.session_type, me.car_model)
        if key != self._key:
            self._reset_session()
            self._key = key
            self._broken = False
        now = self._mono()
        if me.status == CarStatus.PITS and self._last_status is not None and self._last_status != CarStatus.PITS:
            self._pit_this_lap = True  # entrou nos boxes (só a ENTRADA conta; começar a volta dentro dos boxes, não)
        self._last_status = me.status
        n = me.laps_completed
        if n is not None:
            prev = self._prev_laps
            if prev is not None and n == prev + 1:
                self._finalize(snap, force=True)  # a volta anterior ainda esperando "última volta"
                self._pending = self._capture(snap, me, n, now)
                self._pit_this_lap = False  # a próxima volta já começou
            elif prev is not None and n != prev:  # contagem pulou ou voltou: não dá para confiar nesta volta
                self._pending = None
                self._pit_this_lap = False
            self._prev_laps = n
        self._finalize(snap)
        self._prev_last = me.last_lap

    def _capture(self, snap: Snapshot, me, lap: int, now: float) -> dict:
        tipo = "box" if self._pit_this_lap else ("saida" if self._prev_was_box else "normal")
        return {"lap": lap, "tipo": tipo, "t0": now, "old_last": self._prev_last, "fuel": snap.fuel.level_l if snap.fuel else None,
                "energy": me.energy_pct, "pos": me.position, "cpos": me.class_position, "tire": me.tire,
                "car": me.car_model, "hora": self._clock().strftime("%H:%M:%S")}

    def _finalize(self, snap: Snapshot, force: bool = False) -> None:
        p = self._pending
        if p is None:
            return
        me = snap.player()
        last = me.last_lap if me is not None else None
        changed = last is not None and last > 0 and last != p["old_last"]
        if not (changed or force or self._mono() - p["t0"] >= FINALIZE_TIMEOUT_S):
            return
        self._pending = None
        t = last if changed else None  # o jogo não atualizou a "última volta": tempo em branco, nunca inventado
        timing = snap.timing
        sectors = list(getattr(timing, "last_sectors", []) or []) if (t is not None and timing is not None) else []
        fuel, prev_fuel = p["fuel"], self._prev_fuel_end
        used = None
        if p["tipo"] == "normal" and fuel is not None and prev_fuel is not None and prev_fuel - fuel >= 0:
            used = prev_fuel - fuel
        row = {"volta": p["lap"], "stint": self._stint, "tipo": p["tipo"], "tempo_s": t,
               "tempo": (format_lap(t).replace(".", ",") if self._style() != "en" else format_lap(t)) if t else None, "setor1_s": None, "setor2_s": None,
               "setor3_s": None, "posicao": p["pos"], "posicao_classe": p["cpos"], "combustivel_l": fuel, "consumo_l": used,
               "energia_pct": p["energy"], "pneu": p["tire"], "carro": p["car"], "hora": p["hora"]}
        for i, v in enumerate(sectors[:3]):
            row[f"setor{i + 1}_s"] = v
        self._prev_fuel_end = fuel
        self._prev_was_box = p["tipo"] == "box"
        self._laps.append(row)
        self._write(row, snap)
        if p["tipo"] == "box":
            self._stint += 1  # a volta de entrada nos boxes fecha o stint; a próxima abre outro

    # ---- arquivos ------------------------------------------------------- #
    def _fmt(self, v, places: int = 3) -> str:
        if v is None or v == "":
            return ""
        if isinstance(v, int):
            return str(v)
        if isinstance(v, float):
            s = f"{v:.{places}f}"
            return s.replace(".", ",") if self._style() != "en" else s
        return str(v)

    def _dialect(self) -> dict:
        return {"delimiter": ";" if self._style() != "en" else ","}

    def _tr(self, value):
        return EN_VALUES.get(value, value) if self._style() == "en" else value

    def _header(self, cols) -> list[str]:
        return [EN_HEADERS.get(c, c) for c in cols] if self._style() == "en" else list(cols)

    def _ensure_folder(self, snap: Snapshot) -> Optional[Path]:
        if self.folder is not None:
            return self.folder
        s = snap.session
        sim = {Sim.IRACING: "iRacing", Sim.LMU: "LMU", Sim.DEMO: "DEMO"}.get(snap.sim, "sim")
        name = f"{self._clock().strftime('%Y-%m-%d_%H-%M')}_{sim}_{safe_name(s.track_name, 'pista')}_{safe_name(s.session_type, 'sessao')}"
        d = self._base / name
        n = 2
        while d.exists():  # duas sessões no mesmo minuto
            d = self._base / f"{name}-{n}"
            n += 1
        d.mkdir(parents=True, exist_ok=True)
        self.folder = d
        return d

    def _write(self, row: dict, snap: Snapshot) -> None:
        if self._broken:
            return
        try:
            folder = self._ensure_folder(snap)
            path = folder / "voltas.csv"
            new = not path.exists()
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\r\n", **self._dialect())
            if new:
                w.writerow(self._header(LAP_COLUMNS))
            w.writerow([self._lap_cell(c, row.get(c)) for c in LAP_COLUMNS])
            with open(path, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
                f.write(buf.getvalue())
            self._write_stints(folder)
        except OSError:
            self._broken = True  # pasta sem permissão/disco cheio: avisa uma vez e para de tentar nesta sessão
            get_logger().warning("Não foi possível gravar o histórico de voltas", exc_info=True)

    def _lap_cell(self, col: str, v) -> str:
        if col == "tipo":
            return str(self._tr(v))
        if col in ("tempo_s", "setor1_s", "setor2_s", "setor3_s", "combustivel_l", "consumo_l"):
            return self._fmt(v, 3)
        if col == "energia_pct":
            return self._fmt(v, 1)
        return self._fmt(v)

    def stints(self) -> list[dict]:
        """Resumo por stint das voltas gravadas (o último fica "em andamento")."""
        out: list[dict] = []
        for n in sorted({r["stint"] for r in self._laps}):
            rows = [r for r in self._laps if r["stint"] == n]
            times = [r["tempo_s"] for r in rows if r["tempo_s"]]
            normal = [r["tempo_s"] for r in rows if r["tipo"] == "normal" and r["tempo_s"]]
            best = min(normal) if normal else None
            clean = [t for t in normal if best is not None and t <= best * SLOW_FACTOR]
            used = [r["consumo_l"] for r in rows if r["consumo_l"] is not None]
            fuels = [r["combustivel_l"] for r in rows if r["combustivel_l"] is not None]
            out.append({"stint": n, "volta_inicial": rows[0]["volta"], "volta_final": rows[-1]["volta"], "voltas": len(rows),
                        "duracao_s": sum(times) if times else None, "media_s": sum(clean) / len(clean) if clean else None,
                        "melhor_s": min(times) if times else None,
                        "combustivel_final_l": fuels[-1] if fuels else None,
                        "consumo_medio_l": sum(used) / len(used) if used else None, "pneu": rows[0]["pneu"],
                        "encerrado": "sim" if rows[-1]["tipo"] == "box" else "nao"})
        return out

    def _write_stints(self, folder: Path) -> None:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n", **self._dialect())
        w.writerow(self._header(STINT_COLUMNS))
        for s in self.stints():
            w.writerow([self._tr(s[c]) if c == "encerrado" else (self._fmt(s[c], 1 if c == "duracao_s" else 3)
                        if c in ("duracao_s", "media_s", "melhor_s", "combustivel_final_l", "consumo_medio_l")
                        else self._fmt(s[c])) for c in STINT_COLUMNS])
        tmp = folder / "stints.csv.tmp"
        tmp.write_text(buf.getvalue(), encoding="utf-8-sig", newline="")
        os.replace(tmp, folder / "stints.csv")
