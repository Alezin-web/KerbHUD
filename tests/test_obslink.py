"""Link de OBS: opções, rotas, quem pediu o quê, posições do overlay inteiro e o servidor de verdade (localhost)."""
import json
import socket
import unittest
import urllib.error
import urllib.request

from kerbhud.core import obslink as OL
from kerbhud.core.layout import ScreenInfo


class TestOptions(unittest.TestCase):
    def test_defaults_and_bad_values(self):
        self.assertEqual(OL.get_obs_options({}), OL.ObsOpts(False, 8765, 30, False))
        o = OL.get_obs_options({"obs_enabled": True, "obs_port": 80, "obs_fps": 7, "obs_hide_screen": True})
        self.assertEqual((o.enabled, o.port, o.fps, o.hide_screen), (True, 8765, 30, True))
        self.assertEqual(OL.get_obs_options({"obs_port": "9000", "obs_fps": 60}).port, 9000)
        self.assertEqual(OL.module_url(9000, "relative"), "http://localhost:9000/m/relative")


class TestRoutes(unittest.TestCase):
    def setUp(self):
        self.t = [0.0]
        self.frames, self.interest = OL.FrameStore(), OL.Interest(clock=lambda: self.t[0])
        self.mods = ["standings", "relative", "wind"]

    def get(self, path):
        return OL.route(path, self.frames, self.interest, 30, 8765, self.mods, {"relative": "RELATIVE"})

    def test_pages_and_frames(self):
        st, ctype, body = self.get("/")
        self.assertEqual(st, 200)
        self.assertIn(b"http://localhost:8765/overlay", body)
        self.assertIn(b"/m/relative", body)
        st, _c, body = self.get("/m/relative")
        self.assertEqual(st, 200)
        self.assertIn(b"/frame/", body)
        self.assertIn(b'"relative"', body)
        self.assertEqual(self.interest.active(), ["relative"])
        st, ctype, body = self.get("/frame/relative.png?t=123")
        self.assertEqual((st, ctype, body), (200, "image/png", OL.BLANK_PNG))  # ainda sem quadro: transparente
        self.frames.put("relative", b"PNG!")
        self.assertEqual(self.get("/frame/relative.png")[2], b"PNG!")
        self.assertEqual(self.get("/m/nada")[0], 404)
        self.assertEqual(self.get("/frame/../../x.png")[0], 404)

    def test_interest_expires(self):
        self.get("/frame/wind.png")
        self.assertEqual(self.interest.active(), ["wind"])
        self.t[0] += OL.INTEREST_S + 0.1  # OBS fechado: o app para de desenhar
        self.assertEqual(self.interest.active(), [])

    def test_overlay_map_keeps_modules_alive(self):
        self.frames.set_layout(OL.overlay_layout(1920, 1080, {"standings": (10, 20, 300, 200)}))
        st, ctype, body = self.get("/layout.json")
        lay = json.loads(body)
        self.assertEqual((lay["width"], lay["modules"][0]["id"], lay["modules"][0]["x"]), (1920, "standings", 10))
        self.assertIn("standings", self.interest.active())
        self.assertEqual(self.get("/overlay")[0], 200)


class TestOverlayRects(unittest.TestCase):
    def test_second_monitor_is_scaled_to_the_reference(self):
        main = ScreenInfo("A", 0, 0, 1920, 1080)
        side = ScreenInfo("B", 1920, 0, 3840, 2160)
        w, h, r = OL.overlay_rects({"relative": (1920 + 400, 200, 800, 400), "standings": (10, 10, 500, 300)},
                                   [main, side], main)
        self.assertEqual((w, h), (1920, 1080))
        self.assertEqual(r["standings"], (10, 10, 500, 300))
        self.assertEqual(r["relative"], (200, 100, 400, 200))
        self.assertEqual(OL.overlay_rects({}, [], None), (1920, 1080, {}))


class TestServer(unittest.TestCase):
    def test_real_server_on_localhost(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        frames, interest = OL.FrameStore(), OL.Interest()
        frames.put("relative", OL.BLANK_PNG)
        srv = OL.ObsServer(frames, interest, ["relative"], {}, lambda: 30)
        self.assertIsNone(srv.start(port))
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/frame/relative.png", timeout=5) as r:
                self.assertEqual(r.headers["Content-Type"], "image/png")
                self.assertEqual(r.read(), OL.BLANK_PNG)
            tag = frames.etag("relative")
            req = urllib.request.Request(f"http://127.0.0.1:{port}/frame/relative.png", headers={"If-None-Match": tag})
            with self.assertRaises(urllib.error.HTTPError) as cm:  # quadro igual: 304, sem corpo
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(cm.exception.code, 304)
            frames.put("relative", b"novo")
            self.assertNotEqual(frames.etag("relative"), tag)
            busy = OL.ObsServer(frames, interest, ["relative"], {}, lambda: 30)
            self.assertIsNotNone(busy.start(port))  # porta ocupada: devolve o erro (o app mostra "escolha outra")
            self.assertFalse(busy.running)
        finally:
            srv.stop()
        self.assertFalse(srv.running)


if __name__ == "__main__":
    unittest.main()
