#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Icona della «Fabbrica di stelle»: una stella che brilla su un fondo blu notte, una nana bianca, un buco nero
con il suo anello e due cursori dorati. © 2026 Edoardo Battistel · licenza BSD-3
Uso: python3 crea_icona.py  → fabbrica_stelle.png (256×256) e fabbrica_stelle.ico"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

N = 1024          # si disegna grande e si rimpicciolisce: bordi lisci


def crea(percorso_png="fabbrica_stelle.png", percorso_ico="fabbrica_stelle.ico"):
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    fondo = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(fondo)
    d.rounded_rectangle((16, 16, N - 16, N - 16), radius=190, fill=(10, 16, 40, 255))
    rnd = random.Random(3)
    for _ in range(140):
        x, y, r = rnd.uniform(60, N - 60), rnd.uniform(60, N - 60), rnd.uniform(2, 6)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rnd.randint(90, 220)))
    im = Image.alpha_composite(im, fondo)
    # alone della stella grande
    cx, cy, R = 430, 420, 250
    alone = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    da = ImageDraw.Draw(alone)
    da.ellipse((cx - R * 1.45, cy - R * 1.45, cx + R * 1.45, cy + R * 1.45), fill=(255, 170, 60, 150))
    alone = alone.filter(ImageFilter.GaussianBlur(70))
    im = Image.alpha_composite(im, alone)
    # corpo con oscuramento al bordo
    corpo = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    dc = ImageDraw.Draw(corpo)
    for k in range(120):
        f = 1 - k / 120
        mu = math.sqrt(max(0.0, 1 - f * f))
        luce = 0.55 + 0.45 * (1 - 0.7 * (1 - mu))
        c = (int(255 * min(1, luce * 1.05)), int(200 * luce + 40 * mu), int(110 * luce + 90 * mu ** 3), 255)
        r = R * f
        dc.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    im = Image.alpha_composite(im, corpo)
    # nana bianca azzurra
    nb = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    dn = ImageDraw.Draw(nb)
    dn.ellipse((760 - 70, 250 - 70, 760 + 70, 250 + 70), fill=(150, 190, 255, 160))
    nb = nb.filter(ImageFilter.GaussianBlur(25))
    dn = ImageDraw.Draw(nb)
    dn.ellipse((760 - 34, 250 - 34, 760 + 34, 250 + 34), fill=(225, 235, 255, 255))
    im = Image.alpha_composite(im, nb)
    # buco nero con anello
    bh = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    db = ImageDraw.Draw(bh)
    bx, by = 780, 560
    db.ellipse((bx - 150, by - 34, bx + 150, by + 34), fill=(251, 146, 60, 200))
    db.ellipse((bx - 72, by - 72, bx + 72, by + 72), outline=(253, 224, 120, 255), width=16)
    db.ellipse((bx - 56, by - 56, bx + 56, by + 56), fill=(0, 0, 0, 255))
    db.rectangle((bx - 150, by + 4, bx + 150, by + 34), fill=(0, 0, 0, 0))
    db.chord((bx - 150, by - 34, bx + 150, by + 34), 0, 180, fill=(251, 146, 60, 230))
    im = Image.alpha_composite(im, bh)
    # due cursori dorati
    dk = ImageDraw.Draw(im)
    for y, pos in ((800, 0.62), (900, 0.30)):
        dk.rounded_rectangle((120, y - 12, N - 120, y + 12), radius=12, fill=(120, 130, 160, 255))
        dk.rounded_rectangle((120, y - 12, 120 + pos * (N - 240), y + 12), radius=12, fill=(245, 190, 60, 255))
        x = 120 + pos * (N - 240)
        dk.ellipse((x - 38, y - 38, x + 38, y + 38), fill=(255, 215, 90, 255), outline=(255, 255, 255, 255), width=6)
    piccola = im.resize((256, 256), Image.LANCZOS)
    piccola.save(percorso_png)
    piccola.save(percorso_ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return percorso_png, percorso_ico


if __name__ == "__main__":
    print(*crea())
