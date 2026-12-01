"""Gera a folha de novidades de uma versão (grade de prints com título PT + EN) a partir de uma pasta de imagens.

Uso:  python tools/make_novidades.py 0.19 <pasta-com-os-prints> changelog/novidades-0.19.0.png
O conteúdo (qual print, título e legenda) fica em TILES abaixo: edite para a próxima versão. Precisa de Pillow e da fonte Inter.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, MARGIN, GAP, COLS = 3000, 80, 60, 3
BG, PANEL, LINE, RED, WHITE, GRAY = "#15151a", "#1d1d23", "#2a2a31", "#e10600", "#f4f4f5", "#9a9aa6"
BOX_H, CAP_H, TITLE_H = 430, 112, 136
FONTS = Path("/usr/share/fonts/opentype/inter")

# (arquivos [(nome, recorte opcional (l, t, r, b))], título PT, título EN, legenda PT, legenda EN)
TILES = [
    ([("relative.png", None)], "Relative", "Relative", "Esconda tempo, volta, SR e DR", "Hide race time, lap, SR and DR"),
    ([("combustivel.png", None)], "Combustível", "Fuel", "Linhas e colunas à sua escolha", "Rows and columns of your choice"),
    ([("standings.png", None)], "Standings", "Standings", "iRating ▲/▼, SOF e ganho da última volta", "iRating ▲/▼, SOF and last-lap gain"),
    ([("standings-config.png", (0, 840, 615, 1327))], "Colunas e ordem", "Columns and order", "Escolha e reordene as colunas", "Pick and reorder the columns"),
    ([("car-damage.png", None)], "Car Damage em texto", "Text Car Damage", "Aero, Body, Susp e Tyre", "Aero, Body, Susp and Tyre"),
    ([("pneus.png", None)], "Pneus compactos", "Compact tyres", "Camada interna do pneu", "Tyre inner layer"),
    ([("telemetria.png", None)], "Slip no gráfico", "Slip on the graph", "Canal novo na Telemetria e nos Inputs", "New Telemetry and Inputs channel"),
    ([("inputs.png", None)], "Luzes de economia", "Fuel-saving lights", "Estimativa de onde levantar o pé", "Estimate of where to lift off"),
    ([("previsao.png", None), ("clima.png", None)], "Clima e previsão", "Weather and forecast", "Dois módulos, °C ou °F", "Two modules, °C or °F"),
    ([("stint.png", (0, 0, 390, 128))], "Stint", "Stint", "Voltas, combustível, pneus e médias", "Laps, fuel, tyres and averages"),
    ([("slip.png", None)], "Slip angle por roda", "Per-wheel slip angle", "Barras animadas e pico (LMU)", "Animated bars and peak (LMU)"),
    ([("indicadores.png", None)], "Indicadores", "Indicators", "Amarela, tráfego, pit, reparo e mais", "Yellow, traffic, pit, repairs and more"),
]


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"{name}.otf"), size)


def centered(d: ImageDraw.ImageDraw, cx: float, y: float, text: str, f, fill) -> None:
    w = d.textlength(text, font=f)
    d.text((cx - w / 2, y), text, font=f, fill=fill)


def fit(im: Image.Image, w: int, h: int) -> Image.Image:
    s = min(w / im.width, h / im.height, 2.4)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def build(version: str, src: Path) -> Image.Image:
    cw = (W - 2 * MARGIN - (COLS - 1) * GAP) // COLS
    rows = -(-len(TILES) // COLS)
    head = 210
    tile_h = TITLE_H + BOX_H + CAP_H + 40
    img = Image.new("RGB", (W, head + rows * tile_h + MARGIN), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 12], fill=RED)
    f1, f2 = font("Inter-Bold", 92), font("Inter-Regular", 52)
    d.text((MARGIN, 66), "Kerb", font=f1, fill=RED)
    x = MARGIN + d.textlength("Kerb", font=f1)
    d.text((x, 66), f"HUD · Novidades da {version}", font=f1, fill=WHITE)
    x += d.textlength(f"HUD · Novidades da {version}", font=f1) + 24
    d.text((x, 100), f"/ What's new in {version}", font=f2, fill=GRAY)
    ft, fe, fc, fg = font("Inter-Bold", 58), font("Inter-Regular", 46), font("Inter-Regular", 40), font("Inter-Regular", 36)
    for k, (files, pt, en, cpt, cen) in enumerate(TILES):
        col, row = k % COLS, k // COLS
        x0 = MARGIN + col * (cw + GAP)
        y0 = head + row * tile_h
        cx = x0 + cw / 2
        centered(d, cx, y0, pt, ft, WHITE)
        centered(d, cx, y0 + 66, en, fe, RED)
        by = y0 + TITLE_H
        d.rounded_rectangle([x0, by, x0 + cw, by + BOX_H], 18, fill=PANEL, outline=LINE, width=2)
        ims = []
        for name, crop in files:
            im = Image.open(src / name).convert("RGB")
            ims.append(im.crop(crop) if crop else im)
        slot = (BOX_H - 40) // len(ims) - (14 if len(ims) > 1 else 0)
        total = sum(fit(i, cw - 60, slot).height for i in ims) + 14 * (len(ims) - 1)
        y = by + (BOX_H - total) / 2
        for i in ims:
            f = fit(i, cw - 60, slot)
            img.paste(f, (int(cx - f.width / 2), int(y)))
            y += f.height + 14
        centered(d, cx, by + BOX_H + 24, cpt, fc, WHITE)
        centered(d, cx, by + BOX_H + 24 + 52, cen, fg, GRAY)
    return img


if __name__ == "__main__":
    version, src, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    build(version, src).save(out, optimize=True)
    print("folha em", out)
