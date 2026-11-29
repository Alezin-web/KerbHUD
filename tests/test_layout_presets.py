import unittest

from kerbhud.core import layout as L


class PresetOverlapTest(unittest.TestCase):
    def test_presets_have_no_overlapping_modules(self):
        for make in L.PRESETS:
            lay = make()
            rects = {k: tuple(m.rect) for k, m in lay.modules.items() if getattr(m, "enabled", getattr(m, "visible", True))
                     and not (k == "spotter_right")}
            keys = list(rects)
            for i, a in enumerate(keys):
                for b in keys[i + 1:]:
                    ax, ay, aw, ah = rects[a]
                    bx, by, bw, bh = rects[b]
                    ox = min(ax + aw, bx + bw) - max(ax, bx)
                    oy = min(ay + ah, by + bh) - max(ay, by)
                    self.assertFalse(ox > 0.002 and oy > 0.002, f"{lay.name}: {a} x {b} se sobrepõem")
            for k, (x, y, w, h) in rects.items():
                self.assertTrue(x >= 0 and y >= 0 and x + w <= 1.0001 and y + h <= 1.0001, f"{lay.name}: {k} sai da tela")


    def test_modules_are_not_smaller_than_their_minimum_size(self):
        """Abaixo do mínimo a janela cresce sozinha e passaria por cima do vizinho."""
        for make in L.PRESETS:
            lay = make()
            for k, m in lay.modules.items():
                if not m.visible:
                    continue
                spec = L.MODULES[k]
                fx, fy, fw, fh = m.rect
                self.assertGreaterEqual(round(fw * 1920) + 2, spec.min_w, f"{lay.name}/{k}: largura abaixo do mínimo")
                self.assertGreaterEqual(round(fh * 1080) + 2, spec.min_h, f"{lay.name}/{k}: altura abaixo do mínimo")


if __name__ == "__main__":
    unittest.main()
