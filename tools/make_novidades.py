"""Gera a folha de novidades de uma versão (grade de prints com título PT + EN) a partir de uma pasta de imagens.

Uso:  python tools/make_novidades.py 0.20 <pasta-com-os-prints> changelog/novidades-0.20.0.png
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
    ([("tema-escuro.png", None)], "Tema escuro", "Dark theme", "O visual de sempre, multiclasse", "The usual look, multiclass"),
    ([("tema-claro.png", None)], "Tema claro", "Light theme", "Linhas claras para telas muito iluminadas", "Light rows for very bright screens"),
    ([("alto-contraste.png", None)], "Alto contraste", "High contrast", "Fundo preto e letras brancas", "Black background and white text"),
    ([("minha-linha.png", None)], "Cor da minha linha", "My row color", "11 cores e intensidade à escolha", "11 colors and a strength of your choice"),
    ([("daltonico.png", None)], "Modo daltônico", "Colorblind mode", "Azul e laranja no lugar de verde e vermelho", "Blue and orange instead of green and red"),
    ([("rivais.png", None)], "Rivais diretos", "Direct rivals", "Carro da frente e de trás destacados", "Car ahead and behind highlighted"),
    ([("casas.png", None)], "Casas decimais", "Decimal places", "Diferença e intervalo com 1 a 3 casas", "Gap and interval with 1 to 3 decimals"),
    ([("lider.png", None)], "Texto do líder", "Leader text", "LEAD, traço, zero ou em branco", "LEAD, dash, zero or blank"),
    ([("favoritos.png", None)], "Nomes e favoritos", "Names and favorites", "MAIÚSCULAS e pilotos sempre visíveis", "UPPERCASE and always-visible drivers"),
    ([("voltas.png", None)], "Voltas recentes", "Recent laps", "Melhor das últimas N voltas e variação", "Best of the last N laps and change"),
    ([("estrutura.png", None)], "Estrutura do Standings", "Standings structure", "Favoritos, espaço entre classes e sessões", "Favorites, class spacing and sessions"),
    ([("cabecalho.png", None)], "Cabeçalho", "Header", "SOF, temperatura do ar e da pista", "SOF, air and track temperature"),
    ([("perfis.png", None)], "Perfis automáticos", "Automatic profiles", "O layout muda por jogo, pista e carro", "The layout changes by game, track and car"),
    ([("volante.png", None)], "Tamanho do volante", "Wheel size", "100%, 125% ou 150%", "100%, 125% or 150%"),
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
        in_row = min(COLS, len(TILES) - row * COLS)
        x0 = MARGIN + col * (cw + GAP) + (COLS - in_row) * (cw + GAP) / 2  # última linha incompleta fica centralizada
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
