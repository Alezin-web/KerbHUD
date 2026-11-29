import csv
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from kerbhud.core.laptiming import LapTiming
from kerbhud.core.model import CarState, CarStatus, FuelState, SessionState, Sim, Snapshot
from kerbhud.core.sessionlog import SessionLogger


class Clock:
    def __init__(self):
        self.t = 0.0

    def mono(self):
        return self.t


def _snap(laps, last=None, status=CarStatus.RUNNING, fuel=50.0, tire="M", sectors=None, track="Monza", sim=Sim.IRACING):
    me = CarState(idx=0, is_player=True, laps_completed=laps, last_lap=last, status=status, tire=tire, position=3,
                  class_position=2, car_model="GT3 X", energy_pct=None)
    return Snapshot(sim=sim, connected=True, session=SessionState(track_name=track, session_type="Race"), cars=[me],
                    player_idx=0, fuel=FuelState(level_l=fuel),
                    timing=LapTiming(last_sectors=sectors or []) if sectors is not None else None)


def _read(path, delim=";"):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


class SessionLogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = Clock()
        self.style = "pt-BR"
        self.log = SessionLogger(Path(self.tmp.name), style=lambda: self.style, clock=lambda: datetime(2026, 11, 28, 20, 0),
                                 mono=self.clock.mono)

    def feed(self, *snaps, dt=1.0):
        for s in snaps:
            self.clock.t += dt
            self.log.on_snapshot(s)

    def test_writes_laps_with_sectors_fuel_and_stints(self):
        self.feed(_snap(0), _snap(1, 101.5, fuel=48.0, sectors=[30.1, 40.2, 31.2]),
                  _snap(2, 100.25, fuel=46.0, sectors=[30.0, 40.0, 30.25]))
        folder = self.log.folder
        self.assertEqual(folder.name, "2026-11-28_20-00_iRacing_Monza_Race")
        rows = _read(folder / "voltas.csv")
        self.assertEqual([r["volta"] for r in rows], ["1", "2"])
        self.assertEqual(rows[0]["tempo_s"], "101,500")  # vírgula decimal no estilo brasileiro
        self.assertEqual(rows[0]["tempo"], "1:41,500")
        self.assertEqual(rows[0]["setor1_s"], "30,100")
        self.assertEqual(rows[0]["consumo_l"], "")  # sem a volta anterior para comparar
        self.assertEqual(rows[1]["consumo_l"], "2,000")
        self.assertEqual((rows[1]["posicao"], rows[1]["posicao_classe"], rows[1]["pneu"], rows[1]["tipo"]), ("3", "2", "M", "normal"))
        st = _read(folder / "stints.csv")
        self.assertEqual(len(st), 1)
        self.assertEqual((st[0]["voltas"], st[0]["volta_inicial"], st[0]["volta_final"], st[0]["encerrado"]), ("2", "1", "2", "nao"))
        self.assertEqual(st[0]["melhor_s"], "100,250")
        self.assertEqual(st[0]["consumo_medio_l"], "2,000")

    def test_english_style_and_blank_when_game_gives_nothing(self):
        self.style = "en"
        self.feed(_snap(0), _snap(1, 90.0, sectors=None))
        rows = _read(self.log.folder / "voltas.csv", ",")
        self.assertEqual(rows[0]["time_s"], "90.000")
        self.assertEqual(rows[0]["sector1_s"], "")  # sem tempos de setor: em branco
        self.assertEqual(rows[0]["fuel_used_l"], "")

    def test_pit_lap_new_stint_and_no_negative_consumption(self):
        self.feed(_snap(0), _snap(1, 100.0, fuel=40.0))
        self.feed(_snap(1, 100.0, status=CarStatus.PITS, fuel=39.0))  # entrou nos boxes durante a volta 2
        self.feed(_snap(2, 120.0, status=CarStatus.PITS, fuel=39.0))
        self.feed(_snap(2, 120.0, status=CarStatus.RUNNING, fuel=80.0))  # saiu abastecido
        self.feed(_snap(3, 104.0, fuel=78.0))  # volta de saída
        self.feed(_snap(4, 100.5, fuel=76.0))
        rows = _read(self.log.folder / "voltas.csv")
        self.assertEqual([r["tipo"] for r in rows], ["normal", "box", "saida", "normal"])
        self.assertEqual([r["stint"] for r in rows], ["1", "1", "2", "2"])
        self.assertEqual(rows[2]["consumo_l"], "")  # a volta de saída tem reabastecimento: sem consumo falso
        self.assertEqual(rows[3]["consumo_l"], "2,000")
        st = _read(self.log.folder / "stints.csv")
        self.assertEqual([(s["stint"], s["encerrado"]) for s in st], [("1", "sim"), ("2", "nao")])

    def test_waits_for_last_lap_update_and_blank_if_it_never_comes(self):
        self.feed(_snap(0, 99.0), _snap(1, 99.0))  # contou a volta, mas "última volta" ainda não mudou
        self.assertFalse((self.log.folder.exists() if self.log.folder else False))
        self.feed(_snap(1, 101.0))  # chegou
        rows = _read(self.log.folder / "voltas.csv")
        self.assertEqual(rows[0]["tempo_s"], "101,000")
        self.feed(_snap(2, 101.0), dt=4.0)  # nunca atualiza: depois do prazo grava em branco
        self.feed(_snap(2, 101.0), dt=4.0)
        rows = _read(self.log.folder / "voltas.csv")
        self.assertEqual(rows[1]["tempo_s"], "")

    def test_new_session_new_folder_disabled_and_unwritable(self):
        self.feed(_snap(0), _snap(1, 90.0))
        first = self.log.folder
        self.feed(_snap(0, track="Spa"), _snap(1, 140.0, track="Spa"))
        self.assertNotEqual(self.log.folder, first)
        self.assertTrue(first.exists())
        off = SessionLogger(Path(self.tmp.name) / "off", enabled=lambda: False)
        off.on_snapshot(_snap(0)); off.on_snapshot(_snap(1, 90.0))
        self.assertFalse((Path(self.tmp.name) / "off").exists())
        blocked = Path(self.tmp.name) / "arquivo"
        blocked.write_text("x")
        bad = SessionLogger(blocked / "sub")  # não dá para criar a pasta
        bad.on_snapshot(_snap(0)); bad.on_snapshot(_snap(1, 90.0)); bad.on_snapshot(_snap(2, 91.0))  # não levanta erro

    def test_jump_in_lap_counter_is_not_logged(self):
        self.feed(_snap(0), _snap(5, 90.0))
        self.assertIsNone(self.log.folder)


if __name__ == "__main__":
    unittest.main()
