#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
animazione_stelle.py – la stella che gira, per la «Fabbrica di stelle» 1.1–1.2 (1.2: il mouse inclina l'asse e legge i punti)
© 2026 Edoardo Battistel · licenza BSD-3

Disegna con numpy e Pillow (niente Tk qui dentro) un fotogramma alla volta:
  - stelle normali, giganti, nane bianche: una sfera con granuli, celle di convezione, macchie (o bande, per
    le nane brune) che ruota attorno a un asse inclinato verso di noi, con l'oscuramento al bordo, l'alone e lo
    schiacciamento ai poli quando gira vicino al limite di rottura;
  - stella di neutroni: piccola sfera con due punti caldi ai poli magnetici e due fasci di luce che spazzano lo
    spazio come un faro (lampo quando un fascio punta verso di noi);
  - buco nero: ombra nera, anello di fotoni, disco di accrescimento che gira più in fretta all'interno
    (rotazione kepleriana), più luminoso dal lato che viene verso di noi (effetto Doppler), e l'immagine del
    retro del disco piegata sopra e sotto l'ombra dalla gravità.
Il disegno si fa a risoluzione ridotta (≤ 760 pixel di larghezza) e si ingrandisce: è veloce anche a 20
fotogrammi al secondo. Sul fondo fisso (stelle e alone) si aggiorna solo il riquadro della stella.
"""
import math

import numpy as np
from PIL import Image

import motore_stelle as ms

LARGHEZZA_MASSIMA = 760          # pixel di calcolo; il fotogramma si ingrandisce alla misura vera
INCLINAZIONE_ASSE = math.radians(25)   # di quanto l'asse di rotazione è piegato verso di noi
PIEGA_SCHERMO = math.radians(12)       # asse leggermente storto sullo schermo
ANGOLO_MAGNETICO = math.radians(40)    # stella di neutroni: asse magnetico rispetto a quello di rotazione
INCLINAZIONE_DISCO = math.radians(76)  # buco nero: disco visto quasi di taglio
WT, HT = 512, 256                      # misura delle mappe della superficie (longitudine × latitudine)


# =========================================================================== tempi
def periodo_animazione(periodo_vero, fattore=1.0):
    """Secondi per un giro nell'animazione: 25 giorni → ~7,6 s, 1 ms → 0,6 s, 100 anni → 20 s."""
    giorni = max(periodo_vero, 1e-6) / 86400.0
    return min(20.0, max(0.6, 4.0 * giorni ** 0.2)) * fattore


# =========================================================================== mappe della superficie
def _onde(n, frequenza, ampiezza, rng, lat, lon):
    """Rumore sulla sfera: somma di n onde piane in 3D con numero d'onda ~ frequenza (nessuna cucitura)."""
    x, y, z = np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)
    tot = np.zeros_like(x)
    for _ in range(n):
        k = rng.normal(size=3)
        k *= frequenza * rng.uniform(0.7, 1.3) / np.linalg.norm(k)
        tot += np.cos(k[0] * x + k[1] * y + k[2] * z + rng.uniform(0, 2 * math.pi))
    return ampiezza * tot / math.sqrt(n / 2)


def _macchie(lat, lon, rng, n, raggio, profondita, fascia=(10, 35)):
    fattore = np.ones_like(lat)
    for _ in range(n):
        la = math.radians(rng.uniform(*fascia)) * rng.choice((-1, 1))
        lo = rng.uniform(0, 2 * math.pi)
        r = math.radians(raggio * rng.uniform(0.6, 1.4))
        cosd = np.sin(lat) * math.sin(la) + np.cos(lat) * math.cos(la) * np.cos(lon - lo)
        d = np.arccos(np.clip(cosd, -1, 1))
        ombra = profondita * np.exp(-(d / r) ** 2)
        penombra = 0.35 * profondita * np.exp(-(d / (2.2 * r)) ** 2)
        fattore *= 1 - np.maximum(ombra, penombra)
    return fattore


def famiglia(s):
    """Che tipo di superficie disegnare."""
    tipo, t = s["tipo"], s["t"]
    if tipo == "buco_nero":
        return "buco_nero"
    if tipo == "neutroni":
        return "neutroni"
    if tipo == "nana_bianca":
        return "liscia"
    if tipo == "nana_bruna":
        return "bande"
    if tipo in ("gigante", "supergiante"):
        return "celle" if t < 5200 else "calda"
    if t < 3700:
        return "rossa"
    if t < 7000:
        return "solare"
    return "calda"


_CACHE_MAPPE = {}


def mappa(fam):
    """Mappa d'intensità (HT × WT, media ~1) della superficie, sempre uguale per la stessa famiglia."""
    if fam in _CACHE_MAPPE:
        return _CACHE_MAPPE[fam]
    rng = np.random.default_rng({"solare": 1, "rossa": 2, "calda": 3, "celle": 4, "liscia": 5, "bande": 6,
                                 "neutroni": 7}.get(fam, 0))
    lat = np.linspace(-math.pi / 2, math.pi / 2, HT)[:, None] * np.ones((1, WT))
    lon = np.linspace(0, 2 * math.pi, WT, endpoint=False)[None, :] * np.ones((HT, 1))
    if fam == "solare":
        m = 1 + _onde(220, 70, 0.06, rng, lat, lon)
        m *= _macchie(lat, lon, rng, 6, 5.0, 0.65)
    elif fam == "rossa":
        m = 1 + _onde(120, 30, 0.05, rng, lat, lon) + _onde(30, 6, 0.06, rng, lat, lon)
        m *= _macchie(lat, lon, rng, 3, 14.0, 0.45, fascia=(15, 60))
    elif fam == "celle":                         # pochi enormi granuli di convezione (come Betelgeuse)
        m = 1 + _onde(40, 4, 0.22, rng, lat, lon) + _onde(80, 11, 0.09, rng, lat, lon)
    elif fam == "calda":
        m = 1 + _onde(60, 12, 0.025, rng, lat, lon)
    elif fam == "liscia":
        m = 1 + _onde(30, 6, 0.03, rng, lat, lon)
    elif fam == "bande":                         # nana bruna: bande di nubi come Giove
        disturbo = _onde(40, 8, 0.35, rng, lat, lon)
        m = 1 + 0.16 * np.sin(9 * lat + disturbo) + _onde(60, 20, 0.03, rng, lat, lon)
    elif fam == "neutroni":                      # punti caldi ai poli magnetici
        m = np.ones_like(lat)
        for la, lo in ((math.pi / 2 - ANGOLO_MAGNETICO, 0.0), (-(math.pi / 2 - ANGOLO_MAGNETICO), math.pi)):
            cosd = np.sin(lat) * math.sin(la) + np.cos(lat) * math.cos(la) * np.cos(lon - lo)
            m += 1.4 * np.exp(-(np.arccos(np.clip(cosd, -1, 1)) / 0.35) ** 2)
    else:
        m = np.ones_like(lat)
    m = np.clip(m, 0.05, 3).astype(np.float32)
    _CACHE_MAPPE[fam] = m
    return m


_CACHE_DISCO = {}


def mappa_disco():
    """Disco del buco nero: (64 anelli × 512 angoli), striature lunghe lungo l'orbita."""
    if "d" in _CACHE_DISCO:
        return _CACHE_DISCO["d"]
    rng = np.random.default_rng(11)
    a = rng.normal(size=(64, 512))
    for _ in range(3):                           # liscia lungo l'angolo (striature) e un po' lungo il raggio
        a = (np.roll(a, 1, 1) + a + np.roll(a, -1, 1)) / 3
        k = np.cumsum(np.pad(a, ((0, 0), (20, 20)), mode="wrap"), axis=1)
        a = (k[:, 40:] - k[:, :-40])[:, :512] / 40
    a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0)) / 3
    a = (a - a.mean()) / a.std()
    d = np.clip(1 + 0.45 * a, 0.15, 2.5).astype(np.float32)
    _CACHE_DISCO["d"] = d
    return d


# =========================================================================== la scena
class Scena:
    """imposta(stella, larghezza, altezza) quando cambia la stella o la misura; poi fotogramma(fase) per ogni
    istante (fase in giri: 0 → 1 è un giro). sfondo() è l'immagine fissa a piena misura."""

    def __init__(self):
        self.stella = None
        self.W = self.H = 0
        self.b = INCLINAZIONE_ASSE                   # inclinazione dell'asse verso di noi (il mouse la cambia)

    # ------------------------------------------------------------------ preparazione
    def imposta(self, s, larghezza, altezza, inclinazione=None, raggio_px=None):
        """raggio_px: modo «sprite» per il gioco – raggio fisso, fondo trasparente (vedi sprite_rgba)."""
        if inclinazione is not None:
            self.b = inclinazione
        self.stella = s
        self.sprite = raggio_px is not None
        self.W, self.H = max(8, int(larghezza)), max(8, int(altezza))
        limite = 420 if self.sprite else LARGHEZZA_MASSIMA
        self.k = max(1, math.ceil(max(self.W, self.H) / limite))
        w, h = max(4, self.W // self.k), max(4, self.H // self.k)
        self.w, self.h = w, h
        self.fam = famiglia(s)
        lato = min(w, h * 1.1)
        if self.sprite:
            self.cx, self.cy = w / 2.0, h / 2.0
            self.R = max(1.5, raggio_px / self.k)
            self.R_sole = self.R
            self.fondo = np.zeros((h, w, 3), np.float32)
        else:
            self.cx, self.cy = w / 2.0, h * 0.5
            self.R = max(2.5, ms._raggio_disegno(s["r"]) / 0.88 * 0.40 * lato)
            if self.fam == "buco_nero":              # l'ombra resta piccola, ma il disco deve vedersi bene
                self.R = max(self.R, 0.085 * lato)
            self.R_sole = ms._raggio_disegno(1.0) / 0.88 * 0.40 * lato
        self.colore = np.array(s["colore"], dtype=np.float32)
        if hasattr(self, "_finestra_bordi"):
            del self._finestra_bordi
        if not self.sprite:
            self.fondo = self._cielo(w, h)
        if self.fam == "buco_nero":
            self._prepara_buco_nero()
        else:
            self._prepara_sfera()
        self._sfondo_grande = None
        return self

    def _cielo(self, w, h):
        rng = np.random.default_rng(5)
        f = np.zeros((h, w, 3), np.float32)
        f[:] = np.array([5, 7, 15], np.float32)
        n = int(w * h / 900)
        xs, ys = rng.integers(0, w, n), rng.integers(0, h, n)
        lum = rng.uniform(60, 230, n) * (rng.uniform(0, 1, n) ** 3 * 0.8 + 0.2)
        tinte = np.array([[1, 1, 1], [0.8, 0.88, 1], [1, 0.9, 0.75]], np.float32)[rng.integers(0, 3, n)]
        f[ys, xs] += lum[:, None] * tinte
        return f

    def _alone(self, forza, larghezza):
        """Alone attorno alla stella (aggiunto al fondo fisso)."""
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        d = np.hypot(xx - self.cx, (yy - self.cy) * (1 + self.schiacciamento)) / self.R
        g = np.where(d > 1, np.exp(-(d - 1) / larghezza), 1.0)
        g += 0.12 * np.exp(-d / (6 * larghezza))
        return (forza * 255 * g)[:, :, None] * self.colore[None, None, :]

    def _prepara_sfera(self):
        s = self.stella
        rot = s["rotazione"]
        self.schiacciamento = float(rot["schiacciamento"])
        f = self.schiacciamento
        R, cx, cy = self.R, self.cx, self.cy
        neutroni = self.fam == "neutroni"
        # alone: più grande per le stelle piccole e calde, che sul disegno sarebbero puntini
        largo = 0.35 if not neutroni and self.fam != "liscia" else 1.4
        forza = 0.55 if neutroni or self.fam == "liscia" else 0.45
        self.alone = self._alone(forza, largo)
        base = self.fondo + (0 if neutroni else self.alone)
        self.base = np.clip(base, 0, 255)
        self.mappa = mappa(self.fam)
        self._geometria_sfera()

    def _geometria_sfera(self):
        """Riquadro e coordinate di ogni pixel sulla stella: si rifà quando il mouse inclina l'asse."""
        f = self.schiacciamento
        R, cx, cy = self.R, self.cx, self.cy
        neutroni = self.fam == "neutroni"
        m = 2
        x0, x1 = int(max(0, cx - R - m)), int(min(self.w, cx + R + m + 1))
        y0, y1 = int(max(0, cy - R * (1 - f) - m)), int(min(self.h, cy + R * (1 - f) + m + 1))
        if neutroni:                                 # i fasci attraversano tutto il quadro
            x0, y0, x1, y1 = 0, 0, self.w, self.h
        self.riquadro = (x0, y0, x1, y1)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        x = (xx + 0.5 - cx) / R
        y = (cy - (yy + 0.5)) / (R * (1 - f))
        rr = np.hypot(x, y)
        alfa = np.clip((1 - rr) * R + 0.5, 0, 1)
        dentro = alfa > 0
        self.idx = np.nonzero(dentro)
        self.punto = np.full(dentro.shape, -1, np.int32)        # pixel del riquadro → indice del punto
        self.punto[self.idx] = np.arange(len(self.idx[0]), dtype=np.int32)
        x, y, a = x[dentro], y[dentro], alfa[dentro]
        z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
        # schermo → asse storto → coordinate della stella
        c, sn = math.cos(PIEGA_SCHERMO), math.sin(PIEGA_SCHERMO)
        xp, yp = c * x + sn * y, -sn * x + c * y
        b = self.b
        X = xp
        Y = yp * math.sin(b) - z * math.cos(b)
        Z = yp * math.cos(b) + z * math.sin(b)
        self.lon0 = np.arctan2(Y, X).astype(np.float32)
        self.Z = Z.astype(np.float32)
        self.v = np.clip(((np.arcsin(np.clip(Z, -1, 1)) + math.pi / 2) / math.pi * (HT - 1)).astype(np.int32), 0, HT - 1)
        oscuramento = {"calda": 0.4, "celle": 0.75, "liscia": 0.3, "neutroni": 0.2}.get(self.fam, 0.6)
        self.luce = ((1 - oscuramento * (1 - z)) * 255).astype(np.float32)
        self.alfa = a.astype(np.float32)
        if neutroni:
            dx = (np.arange(x0, x1, dtype=np.float32) + 0.5 - cx)[None, :]
            dy = (cy - (np.arange(y0, y1, dtype=np.float32) + 0.5))[:, None]
            self.dist = np.hypot(dx, dy)
            self.ang = np.arctan2(dy, dx)
            self.lungo = 0.55 * math.hypot(self.w, self.h)

    def _prepara_buco_nero(self):
        self.schiacciamento = 0.0
        Rs = self.R                                   # raggio dell'ombra sul disegno
        cx, cy = self.cx, self.cy
        alone = self._alone(0.0, 1.0)
        self.base = np.clip(self.fondo + alone, 0, 255)
        self.mappa_d = mappa_disco()
        self._geometria_buco_nero()

    def _geometria_buco_nero(self):
        Rs = self.R
        cx, cy = self.cx, self.cy
        # il mouse cambia da quanto in alto guardiamo il disco: 25° → disco inclinato 76°, 80° → 45°
        self.incl_disco = math.radians(90) - abs(self.b) * 0.56
        self.sotto = self.b < 0
        x0, x1 = int(max(0, cx - 4.7 * Rs)), int(min(self.w, cx + 4.7 * Rs + 1))
        alto = max(1.7, 4.6 * math.cos(self.incl_disco))       # disco più aperto se lo guardiamo dall'alto
        y0, y1 = int(max(0, cy - alto * Rs)), int(min(self.h, cy + alto * Rs + 1))
        self.riquadro = (x0, y0, x1, y1)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        x = (xx + 0.5 - cx) / Rs
        yup = (cy - (yy + 0.5)) / Rs
        cos_i = math.cos(self.incl_disco)
        Yd = yup / cos_i * (-1 if self.sotto else 1)
        r = np.hypot(x, Yd)
        th = np.arctan2(Yd, x)
        rin, rout = 1.35, 4.5
        nel_disco = (r >= rin) & (r <= rout)
        rho = np.hypot(x, yup)
        self.ombra = rho < 1.0
        self.lontano = nel_disco & (Yd > 0)
        self.vicino = nel_disco & (Yd <= 0)
        t = np.clip((r - rin) / (rout - rin), 0, 1)
        caldo = np.array([1.0, 0.95, 0.85], np.float32)
        freddo = np.array([1.0, 0.42, 0.10], np.float32)
        colore = caldo[None, None, :] * (1 - t[..., None]) + freddo[None, None, :] * t[..., None]
        doppler = np.clip(1 - 0.55 * x / np.maximum(r, 1e-3), 0.3, 1.8)
        bordo = np.clip((rout - r) / 0.6, 0, 1) * np.clip((r - rin) / 0.15, 0, 1)
        self.disco_luce = (255 * 0.95 * (r / rin) ** -1.6 * doppler * bordo).astype(np.float32)[..., None] * colore
        self.disco_ir = np.clip(((r - rin) / (rout - rin) * 63), 0, 63).astype(np.int32)
        self.disco_th = th.astype(np.float32)
        self.disco_om = np.clip(r / rin, 1, None) ** -1.5
        # immagine del retro del disco piegata attorno all'ombra + anello di fotoni
        anello = np.exp(-((rho - 1.12) / 0.11) ** 2) * (rho > 1.0)
        sopra = 0.55 + 0.45 * np.clip(yup / np.maximum(rho, 1e-3), -1, 1)
        self.lente_luce = (255 * 0.8 * anello * sopra * np.clip(1 - 0.4 * x / np.maximum(rho, 1e-3), 0.4, 1.6)
                           ).astype(np.float32)[..., None] * caldo[None, None, :]
        self.lente_th = np.arctan2(yup, x).astype(np.float32)
        self.lente_ir = np.clip(((rho - 1.0) * 40), 0, 63).astype(np.int32)
        fotoni = np.exp(-((rho - 1.0) / 0.03) ** 2)
        self.fotoni = (255 * 1.1 * fotoni).astype(np.float32)[..., None] * np.array([1.0, 0.9, 0.7], np.float32)
        self.r_disco = r.astype(np.float32)
        self.nel_disco = nel_disco

    # ------------------------------------------------------------------ fotogrammi
    def sfondo(self):
        """Il fondo fisso (cielo e alone) alla misura vera."""
        if self._sfondo_grande is None:
            im = Image.fromarray(self.base.astype(np.uint8), "RGB")
            self._sfondo_grande = im.resize((self.w * self.k, self.h * self.k), Image.BILINEAR) if self.k > 1 else im
        return self._sfondo_grande

    def fotogramma(self, fase):
        """(immagine del riquadro alla misura vera, (x, y) del suo angolo in alto a sinistra)."""
        x0, y0, x1, y1 = self.riquadro
        quadro = self.base[y0:y1, x0:x1].copy()
        if self.fam == "buco_nero":
            self._disegna_buco_nero(quadro, fase)
        else:
            self._disegna_sfera(quadro, fase)
        im = Image.fromarray(np.clip(quadro, 0, 255).astype(np.uint8), "RGB")
        if self.k > 1:
            im = im.resize(((x1 - x0) * self.k, (y1 - y0) * self.k), Image.BILINEAR)
        return im, (x0 * self.k, y0 * self.k)

    def _disegna_sfera(self, quadro, fase):
        ang = 2 * math.pi * fase
        u = (((self.lon0 + ang) * (WT / (2 * math.pi))).astype(np.int32)) % WT
        intens = self.mappa[self.v, u] * self.luce
        rgb = intens[:, None] * self.colore[None, :]
        if self.fam == "neutroni":
            self._fasci(quadro, ang)
        iy, ix = self.idx
        a = self.alfa[:, None]
        quadro[iy, ix] = a * rgb + (1 - a) * quadro[iy, ix]

    def _fasci(self, quadro, ang):
        """I due fasci della pulsar: l'asse magnetico gira attorno all'asse di rotazione."""
        a = ANGOLO_MAGNETICO
        mX, mY, mZ = math.sin(a) * math.cos(-ang), math.sin(a) * math.sin(-ang), math.cos(a)
        b = self.b
        # stella → schermo (inverso della trasformazione di _prepara_sfera)
        xp = mX
        yp = mY * math.sin(b) + mZ * math.cos(b)
        z = -mY * math.cos(b) + mZ * math.sin(b)
        c, sn = math.cos(PIEGA_SCHERMO), math.sin(PIEGA_SCHERMO)
        vx, vy = c * xp - sn * yp, sn * xp + c * yp
        proiezione = math.hypot(vx, vy)
        colore = np.array([0.62, 0.78, 1.0], np.float32)
        for verso in (1, -1):
            lampo = max(0.0, verso * z) ** 8               # il fascio punta verso di noi: lampo
            if lampo > 0.01:
                quadro += (90 * lampo) * self.alone[self.riquadro[1]:self.riquadro[3],
                                                    self.riquadro[0]:self.riquadro[2]] / max(1e-3, self.alone.max() / 255)
            if proiezione < 0.05:
                continue
            dirz = math.atan2(verso * vy, verso * vx)
            d = np.angle(np.exp(1j * (self.ang - dirz)))
            larghezza = 0.05 + 0.25 * max(0.0, verso * z) ** 2
            fascio = np.exp(-(d / larghezza) ** 2) * np.exp(-self.dist / (self.lungo * proiezione + 1)) \
                * (self.dist > self.R * 0.8)
            quadro += (210 * fascio)[..., None] * colore[None, None, :]

    def _disegna_buco_nero(self, quadro, fase):
        ang = 2 * math.pi * fase
        n = self.mappa_d.shape[1]
        # rotazione kepleriana: l'interno gira più in fretta (velocità angolare ∝ r^-1,5)
        th = self.disco_th - ang * self.disco_om
        j = (((th % (2 * math.pi)) * (n / (2 * math.pi))).astype(np.int32)) % n
        disco = self.disco_luce * self.mappa_d[self.disco_ir, j][..., None]
        quadro += disco * self.lontano[..., None]
        quadro[self.ombra] = 0
        jl = ((((self.lente_th - ang) % (2 * math.pi)) * (n / (2 * math.pi))).astype(np.int32)) % n
        quadro += self.lente_luce * self.mappa_d[self.lente_ir, jl][..., None]
        quadro += self.fotoni
        quadro += disco * self.vicino[..., None]

    def sprite_rgba(self, fase):
        """Modo «sprite»: tutta la scena (stella, alone, fasci o disco) su fondo trasparente, alla misura chiesta."""
        img = self.base.copy()
        x0, y0, x1, y1 = self.riquadro
        quadro = img[y0:y1, x0:x1]
        if self.fam == "buco_nero":
            self._disegna_buco_nero(quadro, fase)
        else:
            self._disegna_sfera(quadro, fase)
        alfa = np.clip(img.max(axis=2) / 150.0, 0, 1)
        if self.fam == "buco_nero":
            alfa[y0:y1, x0:x1][self.ombra] = 1.0
        else:
            iy, ix = self.idx
            parte = alfa[y0:y1, x0:x1]
            parte[iy, ix] = np.maximum(parte[iy, ix], self.alfa)
        if not hasattr(self, "_finestra_bordi") or self._finestra_bordi.shape != alfa.shape:
            yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
            d = np.hypot((xx + 0.5 - self.w / 2) / (self.w / 2), (yy + 0.5 - self.h / 2) / (self.h / 2))
            self._finestra_bordi = np.clip((1 - d) / 0.3, 0, 1)          # niente riquadro visibile attorno
        alfa = alfa * self._finestra_bordi
        if self.fam == "buco_nero":
            alfa[y0:y1, x0:x1][self.ombra] = 1.0
        rgb = np.clip(img / np.maximum(alfa, 1e-3)[..., None], 0, 255)
        rgba = np.dstack([rgb, alfa * 255]).astype(np.uint8)
        im = Image.fromarray(rgba, "RGBA")
        if self.k > 1:
            im = im.resize((self.W, self.H), Image.BILINEAR)
        return im

    # ------------------------------------------------------------------ mouse
    def inclina(self, b):
        """Nuova inclinazione dell'asse (radianti, fra -80° e +80°): rifà solo la geometria, non il fondo."""
        self.b = max(-math.radians(80), min(math.radians(80), b))
        if self.stella is None:
            return
        if self.fam == "buco_nero":
            self._geometria_buco_nero()
        else:
            self._geometria_sfera()

    def info(self, xd, yd, fase):
        """Che cosa c'è sotto il mouse (coordinate alla misura vera, relative alla scena): dizionario o None."""
        if self.stella is None:
            return None
        x, y = int(xd / self.k), int(yd / self.k)
        x0, y0, x1, y1 = self.riquadro
        if not (x0 <= x < x1 and y0 <= y < y1):
            return None
        s = self.stella
        if self.fam == "buco_nero":
            if np.hypot((x + 0.5 - self.cx) / self.R, (self.cy - y - 0.5) / self.R) < 1.0:
                return dict(tipo="ombra")
            if not self.nel_disco[y - y0, x - x0]:
                return None
            r = float(self.r_disco[y - y0, x - x0]) / 1.35 * 3.0          # in raggi di Schwarzschild
            v = 1 / math.sqrt(2 * r)                                      # velocità orbitale / c
            t = 1.0e7 * (r / 3.0) ** -0.75 * (s["m"] / 10) ** -0.25       # disco sottile: T ∝ r^-3/4 M^-1/4
            return dict(tipo="disco", r_rs=r, v_c=v, t=t)
        i = int(self.punto[y - y0, x - x0])
        if i < 0:
            return None
        lat = math.asin(max(-1.0, min(1.0, float(self.Z[i]))))
        lon = (float(self.lon0[i]) + 2 * math.pi * fase) % (2 * math.pi)
        u = int(lon * WT / (2 * math.pi)) % WT
        v = int(self.v[i])
        lum = float(self.mappa[v, u])
        rot = s["rotazione"]
        return dict(tipo="superficie", lat=math.degrees(lat), lon=math.degrees(lon), t=s["t"] * lum ** 0.25,
                    lum=lum, v=rot["v_eq"] * math.cos(lat), macchia=lum < 0.8, polo_magnetico=lum > 1.6)

    # ------------------------------------------------------------------ misure per i disegni di Tk
    def centro(self):
        return self.cx * self.k, self.cy * self.k

    def raggio(self):
        return self.R * self.k

    def raggio_sole(self):
        return self.R_sole * self.k


def misura_sprite(s, raggio_px):
    """(larghezza, altezza) del riquadro di uno sprite con raggio raggio_px (alone, fasci o disco compresi)."""
    fam = famiglia(s)
    if fam == "buco_nero":
        return int(11.0 * raggio_px) + 6, int(7.0 * raggio_px) + 6
    if fam == "neutroni":
        lato = int(max(60, 14 * raggio_px))
        return lato, lato
    lato = int(2 * raggio_px * 1.75) + 6
    return lato, lato


# =========================================================================== prova
def autotest_animazione(stampa=print):
    import time
    prove = []

    def prova(nome, ok, dettaglio=""):
        prove.append(bool(ok))
        stampa(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {dettaglio}" if dettaglio else ""))

    sc = Scena()
    tempi = []
    for nome, _, _ in ms.ESEMPI:
        m, d = ms.esempio(nome)
        s = ms.calcola(m, 1.0, d)
        sc.imposta(s, 1500, 1050)
        a, _ = sc.fotogramma(0.0)
        t0 = time.perf_counter()
        b, pos = sc.fotogramma(0.25)
        tempi.append(time.perf_counter() - t0)
        diversi = np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).mean()
        prova(f"{nome}: fotogramma {b.size[0]}×{b.size[1]}, gira", b.size[0] > 0 and diversi > 0.01,
              f"{famiglia(s)}, differenza {diversi:.2f}, {1000 * tempi[-1]:.0f} ms")
    prova("tempo medio per fotogramma < 60 ms", np.mean(tempi) < 0.06, f"{1000 * np.mean(tempi):.0f} ms")
    prova("periodi dell'animazione", abs(periodo_animazione(25 * 86400) - 7.6) < 0.3 and
          periodo_animazione(1e-3) == 0.6 and periodo_animazione(3e9) == 20.0,
          f"Sole {periodo_animazione(25 * 86400):.1f} s")
    return sum(prove), len(prove)


if __name__ == "__main__":
    ok, n = autotest_animazione()
    print(f"{ok}/{n}")
