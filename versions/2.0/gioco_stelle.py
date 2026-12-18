#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gioco_stelle.py – il gioco della «Fabbrica di stelle» 2.0 (logica e figure, niente Tk qui dentro)
© 2026 Edoardo Battistel · licenza BSD-3

Due giochi nello stesso spazio:
  - NUTRI LA STELLA: nubi di idrogeno arrivano dai bordi; trascinale (o lanciale) nella stella. La stella cresce,
    accende la fusione, vive (il tempo del gioco corre: il Sole vive ~2 minuti), si gonfia in gigante e finisce
    in nebulosa planetaria + nana bianca, in supernova + stella di neutroni o in buco nero, secondo la massa.
    Nutrendo i resti: una nana bianca oltre il limite di Chandrasekhar esplode (supernova Ia), una stella di
    neutroni oltre ~2,2 masse solari diventa un buco nero, un buco nero cresce.
  - COSTRUISCI IL SISTEMA: lancia pianeti e stelle compagne con il mouse. Orbitano con la gravità vera
    (stelle che si attraggono fra loro, pianeti come particelle di prova), lasciano una scia, possono
    scontrarsi, essere inghiottiti da una gigante o sparati via da una supernova (che toglie massa al centro).
Tutto segue la G scelta nella finestra: con G doppia le orbite sono più strette e veloci e i limiti di massa
più bassi.

Unità del mondo: pixel del gioco (a zoom 1) e secondi del gioco; massa in masse solari.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import motore_stelle as ms

K_GRAV = 8.8e6                 # px³/s² per massa solare: un pianeta a 200 px dal Sole fa un giro in ~6 s
MORBIDEZZA = 30.0              # px: niente forze infinite negli incontri ravvicinati
RAGGIO_SOLE_PX = 18.0
RAGGIO_BUCO_NERO_PX = 12.0
NUBI_MASSIME = 8
DISTANZA_PERSA = 3200.0        # oltre questa distanza dalla stella un corpo è perso nello spazio
VITA_NUBE = 45.0
DURATA_GIGANTE_MIN = 8.0

TRAGUARDI = [
    ("fusione", "Accendi la fusione dell'idrogeno"),
    ("nana_gialla", "Crea una nana gialla come il Sole"),
    ("stella_blu", "Fai crescere una stella azzurra o blu"),
    ("gigante", "Guarda la stella diventare gigante"),
    ("nebulosa", "Nebulosa planetaria e nana bianca"),
    ("supernova", "Fai esplodere una supernova"),
    ("neutroni", "Crea una stella di neutroni"),
    ("buco_nero", "Crea un buco nero"),
    ("ia", "Supernova Ia: nutri una nana bianca"),
    ("orbita", "Un pianeta che fa 3 giri"),
    ("tre_pianeti", "Tre pianeti in orbita insieme"),
    ("inghiottito", "Un pianeta inghiottito dalla stella"),
    ("scontro_stelle", "Due stelle che si fondono"),
    ("g_diversa", "Finisci una stella con un'altra G"),
]
PUNTI_TRAGUARDO = 100

TIPI_PIANETA = [
    ("roccioso", "Pianeta roccioso", (0.78, 0.52, 0.34), 5.0, 3.0e-6),
    ("oceano", "Pianeta oceano", (0.30, 0.55, 0.95), 5.5, 3.0e-6),
    ("gigante", "Gigante gassoso", (0.92, 0.76, 0.52), 9.0, 9.5e-4),
    ("ghiaccio", "Gigante ghiacciato", (0.55, 0.85, 0.95), 7.5, 5.0e-5),
]


def raggio_gioco(r_sole):
    """Raggio sul gioco (px a zoom 1) di una stella di raggio r (raggi solari): il Sole 18 px, Betelgeuse ~180."""
    return min(260.0, max(4.0, RAGGIO_SOLE_PX * r_sole ** 0.35))


def vita_gioco(anni):
    """Secondi di gioco della sequenza principale: Sole 120 s, 10 masse solari ~20 s, nane rosse fino a 15 min."""
    return min(900.0, max(15.0, 120.0 * (anni / 1e10) ** 0.3))


# =========================================================================== corpi
class Corpo:
    _contatore = 0

    def __init__(self, tipo, x, y, vx=0.0, vy=0.0, m=0.0, r=5.0, colore=(1, 1, 1), nome="", sottotipo=""):
        Corpo._contatore += 1
        self.id = Corpo._contatore
        self.tipo, self.sottotipo, self.nome = tipo, sottotipo, nome
        self.x, self.y, self.vx, self.vy = float(x), float(y), float(vx), float(vy)
        self.m, self.r, self.colore = float(m), float(r), colore
        self.vivo = True
        self.tenuto = False
        self.eta = 0.0
        self.scia = []
        self.angolo = None
        self.giri = 0.0
        self.seme = random.randint(0, 10 ** 6)

    def massiccio(self):
        return self.tipo in ("stella", "compagna")


class Particella:
    __slots__ = ("x", "y", "vx", "vy", "vita", "durata", "colore", "r", "attrito")

    def __init__(self, x, y, vx, vy, durata, colore, r=2.0, attrito=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.vita, self.durata, self.colore, self.r, self.attrito = 0.0, durata, colore, r, attrito


# =========================================================================== il mondo
class Mondo:
    """Tutto lo stato del gioco. passo(dt) lo fa avanzare; gli eventi per la finestra sono in self.eventi."""

    def __init__(self, g=1.0, seme=None):
        self.rng = random.Random(seme)
        self.g = g
        self.vista = 600.0                    # metà del lato visibile (px del mondo), la aggiorna la finestra
        self.fatti = {k: False for k, _ in TRAGUARDI}
        self.punti = 0
        self.nuova_partita()

    # ------------------------------------------------------------------ partita
    def nuova_partita(self, massa=0.05):
        self.t = 0.0
        self.corpi = []
        self.particelle = []
        self.effetti = []                     # (tipo, x, y, t0, durata, colore)
        self.eventi = []                      # (titolo, testo) da mostrare
        self.massa_mangiata = 0.0
        self.prossima_nube = 1.0
        self.stella = Corpo("stella", 0, 0, m=massa, nome="Nube che si contrae")
        self.corpi.append(self.stella)
        self.fase = "protostella"
        self.frazione = 0.0                   # frazione della vita sulla sequenza principale
        self.t_fase = 0.0
        self.durata_fase = 0.0
        self.attesa_rinascita = 0.0
        self.g_alla_nascita = self.g
        self._s = None
        self._chiave_s = None
        self._aggiorna_stella()
        for _ in range(3):
            self.aggiungi_nube()

    # ------------------------------------------------------------------ stella centrale
    def limiti(self):
        f = self.g ** -1.5
        lim = ms.limiti(self.g)
        lim["supernova"] = 8.0 * f
        lim["buco_nero_diretto"] = 25.0 * f
        return lim

    def delta(self):
        m, g = self.stella.m, self.g
        if self.fase == "gigante":
            p = min(1.0, self.t_fase / max(1e-6, self.durata_fase))
            p = p * p * (3 - 2 * p)
            fattore = 400.0 if m >= self.limiti()["supernova"] else 60.0
            return -2 * math.log10(1 + (fattore - 1) * p)
        if self.fase in ("nana_bianca", "neutroni", "buco_nero"):
            return ms.delta_per(self.fase, m, g)
        return 0.0

    def stato(self):
        """La stella centrale come la calcola motore_stelle (con una piccola memoria)."""
        if self.fase == "vuoto":
            return None
        chiave = (round(math.log10(max(self.stella.m, 1e-3)), 3), round(self.g, 4), round(self.delta(), 2), self.fase)
        if chiave != self._chiave_s:
            self._chiave_s = chiave
            self._s = ms.calcola(self.stella.m, self.g, self.delta())
        return self._s

    def _aggiorna_stella(self):
        s = self.stato()
        st = self.stella
        if s is None:
            st.r = 0.0
            return
        if self.fase == "buco_nero":
            st.r = RAGGIO_BUCO_NERO_PX * (1 + 0.15 * math.log10(max(1.0, st.m / 3)))
        else:
            st.r = raggio_gioco(s["r"])
        st.nome = s["nome"]
        st.colore = s["colore"]

    def raggio_presa(self):
        """Raggio entro cui la stella inghiotte: per il buco nero anche il disco."""
        return self.stella.r * (3.0 if self.fase == "buco_nero" else 1.0)

    def gm(self, corpo):
        return K_GRAV * self.g * corpo.m

    def nutri(self, m, x=None, y=None, colore=(1.0, 0.6, 0.8)):
        """La stella riceve massa m (masse solari) da una nube, un pianeta o una compagna."""
        st = self.stella
        if self.fase == "vuoto":
            return
        st.m += m
        self.massa_mangiata += m
        self.punti += int(round(10 * m)) + 1
        if x is not None:
            self.schizzi(x, y, 14, colore, 90, 0.7)
        lim = self.limiti()
        if self.fase == "protostella" and st.m >= lim["fusione"]:
            self.frazione = 0.0                      # una stella nuova: tutta la vita davanti
            self._cambia_fase("sequenza")
            self.effetti.append(("anello", st.x, st.y, self.t, 1.2, (1.0, 0.9, 0.4)))
            self.evento("La fusione si accende!", "Nel centro la temperatura ha superato ~4 milioni di gradi: "
                        "l'idrogeno comincia a fondersi in elio. È nata una stella.", "fusione")
        elif self.fase == "nana_bianca" and st.m > lim["chandrasekhar"]:
            self._supernova_ia()
        elif self.fase == "neutroni" and st.m > lim["neutroni"]:
            self._cambia_fase("buco_nero")
            self.effetti.append(("anello", st.x, st.y, self.t, 1.5, (0.7, 0.8, 1.0)))
            self.evento("La stella di neutroni collassa!", f"Oltre {ms.numero(lim['neutroni'])} masse solari "
                        "nemmeno i neutroni reggono: ora è un buco nero.", "buco_nero")
        self._aggiorna_stella()

    def _cambia_fase(self, fase, durata=0.0):
        self.fase = fase
        self.t_fase = 0.0
        self.durata_fase = durata
        self._chiave_s = None

    def _evolvi(self, dt):
        st = self.stella
        lim = self.limiti()
        self.t_fase += dt
        if self.fase == "vuoto":
            self.attesa_rinascita -= dt
            if self.attesa_rinascita <= 0:
                st.m = 0.05
                self.frazione = 0.0
                st.vivo = True
                if st not in self.corpi:
                    self.corpi.append(st)
                self._cambia_fase("protostella")
                self.evento("Dai resti nasce una nuova nube", "Il gas sparso dall'esplosione si raccoglie di nuovo: "
                            "nutrila per accendere una nuova stella.")
            return
        if self.fase == "sequenza":
            s = self.stato()
            if s["nome"] == "Nana gialla":
                self.traguardo("nana_gialla")
            if s["nome"] in ("Stella azzurra", "Stella blu"):
                self.traguardo("stella_blu")
            if st.m > lim["massima"]:                 # troppo massiccia: la luce soffia via gli strati esterni
                perso = (0.25 * (st.m - lim["massima"]) + 0.01 * st.m) * dt
                st.m -= perso
                self.vento(st.x, st.y, st.r, s["colore"], max(1, int(perso * 40)))
                self._chiave_s = None
            vita = vita_gioco(s["vita_anni"] or 1e10)
            self.frazione += dt / vita
            if self.frazione >= 1.0:
                durata = max(DURATA_GIGANTE_MIN, 0.15 * vita)
                self._cambia_fase("gigante", durata)
                self.evento("L'idrogeno nel centro è finito", "Il nucleo si contrae e si scalda, gli strati esterni "
                            "si gonfiano: la stella diventa una gigante e inghiotte i pianeti vicini.", "gigante")
        elif self.fase == "gigante":
            self._chiave_s = None
            if self.t_fase >= self.durata_fase:
                self._fine_vita()
        self._aggiorna_stella()

    def _fine_vita(self):
        st = self.stella
        lim = self.limiti()
        m = st.m
        if self.g != 1.0 and abs(math.log10(self.g)) > 0.02:
            self.traguardo("g_diversa")
        if m < lim["supernova"]:
            resto = min(0.9 * lim["chandrasekhar"], 0.47 + 0.08 * m)
            resto = min(resto, m)
            self.nebulosa(st.x, st.y, st.r)
            st.m = resto
            self._cambia_fase("nana_bianca")
            self.evento("Nebulosa planetaria!", f"La gigante soffia via i suoi strati esterni ({ms.numero(m - resto)} "
                        f"masse solari di gas colorato). Resta il nucleo: una nana bianca di {ms.numero(resto)} masse "
                        "solari, grande come la Terra.", "nebulosa")
            return
        self._esplosione(st.x, st.y, forza=1.0)
        if m < lim["buco_nero_diretto"]:
            resto = 0.64 * lim["neutroni"]
            st.m = min(resto, m)
            self._cambia_fase("neutroni")
            self.evento("SUPERNOVA!", f"Il nucleo di ferro crolla in un istante e rimbalza: la stella esplode e "
                        f"per qualche settimana brilla più di una galassia. Resta una stella di neutroni di "
                        f"{ms.numero(st.m)} masse solari che gira come un faro.", "supernova")
            self.traguardo("neutroni")
        else:
            st.m = max(1.2 * lim["neutroni"], 0.35 * m)
            self._cambia_fase("buco_nero")
            self.evento("SUPERNOVA... e buco nero!", f"Il nucleo è troppo pesante anche per i neutroni: collassa in "
                        f"un buco nero di {ms.numero(st.m)} masse solari.", "supernova")
            self.traguardo("buco_nero")
        self._aggiorna_stella()

    def _supernova_ia(self):
        st = self.stella
        self._esplosione(st.x, st.y, forza=1.4, colore=(1.0, 1.0, 0.85))
        self.evento("SUPERNOVA Ia!", f"La nana bianca ha superato il limite di Chandrasekhar "
                    f"({ms.numero(self.limiti()['chandrasekhar'])} masse solari): il carbonio si accende tutto insieme "
                    "e la stella si disintegra senza lasciare niente. Queste esplosioni servono per misurare "
                    "l'Universo.", "ia")
        st.vivo = False
        st.m = 0.0
        self._cambia_fase("vuoto")
        self.attesa_rinascita = 6.0
        self._aggiorna_stella()

    def _esplosione(self, x, y, forza=1.0, colore=(1.0, 0.75, 0.35)):
        """Lampo, onda d'urto, pezzi di stella; i corpi vicini ricevono una spinta verso l'esterno."""
        self.effetti.append(("lampo", x, y, self.t, 0.5, (1, 1, 1)))
        self.effetti.append(("anello", x, y, self.t, 2.5, colore))
        self.effetti.append(("anello", x, y, self.t + 0.25, 2.8, (1.0, 0.45, 0.2)))
        for _ in range(int(220 * forza)):
            a = self.rng.uniform(0, 2 * math.pi)
            v = self.rng.uniform(150, 650) * forza
            c = self.rng.choice([colore, (1.0, 0.95, 0.8), (1.0, 0.5, 0.2), (0.6, 0.7, 1.0)])
            self.particelle.append(Particella(x, y, v * math.cos(a), v * math.sin(a), self.rng.uniform(1.2, 2.8), c,
                                              self.rng.uniform(1.5, 4.0), attrito=0.6))
        for c in self.corpi:
            if c is self.stella or not c.vivo:
                continue
            dx, dy = c.x - x, c.y - y
            d = math.hypot(dx, dy) + 1
            spinta = 260 * forza * min(1.0, 300 / d)
            c.vx += spinta * dx / d
            c.vy += spinta * dy / d

    # ------------------------------------------------------------------ oggetti
    def aggiungi_nube(self, x=None, y=None, vx=None, vy=None, m=None):
        if sum(1 for c in self.corpi if c.tipo == "nube" and c.vivo) >= NUBI_MASSIME and x is None:
            return None
        if x is None:
            a = self.rng.uniform(0, 2 * math.pi)
            d = self.vista * self.rng.uniform(0.85, 1.05)
            x, y = self.stella.x + d * math.cos(a), self.stella.y + d * math.sin(a)
            # verso la stella, ma non proprio: alcune la mancano e girano attorno
            v = self.rng.uniform(25, 70)
            dev = self.rng.uniform(-0.9, 0.9)
            vx, vy = -v * math.cos(a + dev), -v * math.sin(a + dev)
        if m is None:
            m = 10 ** self.rng.uniform(-1.5, -0.3)
        r = 12 + 34 * m ** 0.5
        n = Corpo("nube", x, y, vx or 0.0, vy or 0.0, m=m, r=r, colore=(0.95, 0.55, 0.8),
                  nome=f"Nube di idrogeno ({ms.numero(m)} masse solari)")
        self.corpi.append(n)
        return n

    def aggiungi_pianeta(self, x, y, vx, vy, sottotipo=None):
        chiave, nome, colore, r, m = (next(t for t in TIPI_PIANETA if t[0] == sottotipo) if sottotipo
                                      else self.rng.choice(TIPI_PIANETA))
        p = Corpo("pianeta", x, y, vx, vy, m=m, r=r, colore=colore, nome=nome, sottotipo=chiave)
        self.corpi.append(p)
        return p

    def aggiungi_compagna(self, x, y, vx, vy, m):
        r0 = ms.r_sequenza(m) * self.g
        s = ms.calcola(m, self.g, 0.0)
        c = Corpo("compagna", x, y, vx, vy, m=m, r=raggio_gioco(r0), colore=s["colore"],
                  nome=f"Stella compagna: {s['nome'].lower()} di {ms.numero(m)} masse solari")
        self.corpi.append(c)
        return c

    def velocita_circolare(self, x, y):
        """Velocità per un'orbita circolare attorno alla stella centrale (verso antiorario)."""
        st = self.stella
        dx, dy = x - st.x, y - st.y
        d = math.hypot(dx, dy) + 1e-6
        v = math.sqrt(K_GRAV * self.g * max(st.m, 1e-3) * d * d / (d * d + MORBIDEZZA ** 2) ** 1.5)
        return st.vx - v * dy / d, st.vy + v * dx / d

    def corpo_in(self, x, y, margine=6.0):
        """Il corpo più vicino sotto il punto (x, y) del mondo, stella centrale esclusa."""
        migliore, dist = None, 1e18
        for c in self.corpi:
            if not c.vivo or c is self.stella:
                continue
            d = math.hypot(c.x - x, c.y - y)
            if d < max(c.r, 6) + margine and d < dist:
                migliore, dist = c, d
        return migliore

    def traiettoria(self, x, y, vx, vy, passi=260, dt=1 / 30):
        """Orbita prevista di una particella lanciata da (x, y), con le stelle ferme dove sono adesso."""
        punti = []
        stelle = [(c.x, c.y, self.gm(c), c.r) for c in self.corpi if c.vivo and c.massiccio() and c.m > 0]
        for _ in range(passi):
            ax = ay = 0.0
            fermo = False
            for sx, sy, gm, r in stelle:
                dx, dy = sx - x, sy - y
                d2 = dx * dx + dy * dy
                if d2 < r * r:
                    fermo = True
                inv = gm / (d2 + MORBIDEZZA ** 2) ** 1.5
                ax += dx * inv
                ay += dy * inv
            vx += ax * dt
            vy += ay * dt
            x += vx * dt
            y += vy * dt
            punti.append((x, y))
            if fermo:
                break
        return punti

    # ------------------------------------------------------------------ effetti
    def schizzi(self, x, y, n, colore, v, durata):
        for _ in range(n):
            a = self.rng.uniform(0, 2 * math.pi)
            w = self.rng.uniform(0.3, 1.0) * v
            self.particelle.append(Particella(x, y, w * math.cos(a), w * math.sin(a), durata * self.rng.uniform(0.6, 1.2),
                                              colore, self.rng.uniform(1.5, 3.0), attrito=1.5))

    def vento(self, x, y, r, colore, n):
        for _ in range(n):
            a = self.rng.uniform(0, 2 * math.pi)
            v = self.rng.uniform(80, 200)
            self.particelle.append(Particella(x + r * math.cos(a), y + r * math.sin(a), v * math.cos(a), v * math.sin(a),
                                              1.5, colore, 2.0))

    def nebulosa(self, x, y, r):
        self.effetti.append(("anello", x, y, self.t, 3.5, (0.4, 0.9, 0.9)))
        for _ in range(170):
            a = self.rng.uniform(0, 2 * math.pi)
            v = self.rng.uniform(40, 95)
            c = self.rng.choice([(0.35, 0.9, 0.85), (0.95, 0.4, 0.55), (0.6, 0.55, 1.0), (0.9, 0.85, 0.5)])
            self.particelle.append(Particella(x + r * math.cos(a), y + r * math.sin(a), v * math.cos(a),
                                              v * math.sin(a), self.rng.uniform(4.0, 7.0), c,
                                              self.rng.uniform(2.0, 4.5), attrito=0.15))

    def evento(self, titolo, testo, traguardo=None):
        self.eventi.append((titolo, testo))
        if traguardo:
            self.traguardo(traguardo)

    def traguardo(self, chiave):
        if chiave in self.fatti and not self.fatti[chiave]:
            self.fatti[chiave] = True
            self.punti += PUNTI_TRAGUARDO
            nome = dict(TRAGUARDI)[chiave]
            self.eventi.append(("Traguardo raggiunto!", f"{nome} (+{PUNTI_TRAGUARDO} punti)"))

    # ------------------------------------------------------------------ fisica
    def passo(self, dt):
        """Fa avanzare il mondo di dt secondi di gioco (in passetti da al massimo 1/60 s)."""
        n = max(1, int(math.ceil(dt / (1 / 60))))
        h = dt / n
        for _ in range(n):
            self._passetto(h)
        self.t += dt
        self._evolvi(dt)
        self._nubi(dt)
        self._particelle(dt)
        self._orbite()

    def _passetto(self, h):
        stelle = [c for c in self.corpi if c.vivo and c.massiccio() and c.m > 0]
        for c in self.corpi:
            if not c.vivo or c.tenuto:
                continue
            ax = ay = 0.0
            for s in stelle:
                if s is c:
                    continue
                dx, dy = s.x - c.x, s.y - c.y
                inv = self.gm(s) / (dx * dx + dy * dy + MORBIDEZZA ** 2) ** 1.5
                ax += dx * inv
                ay += dy * inv
            if c.tipo == "nube":                     # le nubi sentono anche un po' di attrito del gas
                ax -= 0.05 * c.vx
                ay -= 0.05 * c.vy
            c.vx += ax * h
            c.vy += ay * h
        for c in self.corpi:
            if c.vivo and not c.tenuto:
                c.x += c.vx * h
                c.y += c.vy * h
        self._scontri()

    def _scontri(self):
        st = self.stella
        vivi = [c for c in self.corpi if c.vivo]
        for c in vivi:
            if c is st or not c.vivo:
                continue
            if self.fase != "vuoto" and st.vivo:
                d = math.hypot(c.x - st.x, c.y - st.y)
                presa = self.raggio_presa() + (0.35 * c.r if c.tipo == "nube" else 0.5 * c.r)
                if d < presa:
                    self._inghiotti(c)
                    continue
            if c.tipo in ("pianeta", "compagna", "nube"):
                for o in vivi:
                    if o is c or o is st or not o.vivo or not c.vivo or o.id < c.id:
                        continue
                    d = math.hypot(c.x - o.x, c.y - o.y)
                    if c.tipo == "nube" and o.tipo == "nube":
                        continue
                    if d < (c.r + o.r) * 0.6:
                        self._scontro(c, o)

    def _inghiotti(self, c):
        st = self.stella
        c.vivo = False
        if c.tipo == "nube":
            self.nutri(c.m, c.x, c.y, (1.0, 0.6, 0.8))
        elif c.tipo == "pianeta":
            st.vx += (c.vx - st.vx) * c.m / max(st.m, 1e-3)
            self.nutri(c.m, c.x, c.y, c.colore)
            self.evento("Pianeta inghiottito!", f"{c.nome} è caduto nella stella" +
                        (" (la gigante si è gonfiata fino alla sua orbita)." if self.fase == "gigante" else "."),
                        "inghiottito")
        elif c.tipo == "compagna":
            st.vx = (st.vx * st.m + c.vx * c.m) / (st.m + c.m)
            st.vy = (st.vy * st.m + c.vy * c.m) / (st.m + c.m)
            self.effetti.append(("lampo", c.x, c.y, self.t, 0.4, (1, 1, 1)))
            self.effetti.append(("anello", st.x, st.y, self.t, 1.5, c.colore))
            self.nutri(c.m, c.x, c.y, c.colore)
            self.evento("Due stelle si fondono!", f"La compagna di {ms.numero(c.m)} masse solari si è scontrata con "
                        f"la stella: ora la stella ha {ms.numero(st.m)} masse solari.", "scontro_stelle")

    def _scontro(self, a, b):
        """Due corpi che non sono la stella centrale si toccano."""
        if a.tipo == "nube" and b.tipo == "compagna":
            a, b = b, a
        if b.tipo == "nube" and a.tipo == "compagna":
            a.m += b.m
            b.vivo = False
            self.schizzi(b.x, b.y, 8, b.colore, 60, 0.6)
            return
        if b.tipo == "nube" or a.tipo == "nube":     # una nube che passa su un pianeta: niente
            return
        grande, piccolo = (a, b) if a.m >= b.m else (b, a)
        m = grande.m + piccolo.m
        grande.vx = (grande.vx * grande.m + piccolo.vx * piccolo.m) / m
        grande.vy = (grande.vy * grande.m + piccolo.vy * piccolo.m) / m
        grande.m = m
        piccolo.vivo = False
        self.schizzi(piccolo.x, piccolo.y, 20, piccolo.colore, 110, 0.9)
        if grande.tipo == "compagna" and piccolo.tipo == "compagna":
            s = ms.calcola(grande.m, self.g, 0.0)
            grande.r = raggio_gioco(ms.r_sequenza(grande.m) * self.g)
            grande.colore = s["colore"]
            grande.nome = f"Stella compagna: {s['nome'].lower()} di {ms.numero(grande.m)} masse solari"
            self.evento("Due stelle si fondono!", "Le due compagne si sono scontrate e ora sono una sola stella.",
                        "scontro_stelle")
        elif grande.tipo == "pianeta":
            grande.r = min(12.0, (grande.r ** 3 + piccolo.r ** 3) ** (1 / 3))
            self.eventi.append(("Scontro fra pianeti!", f"{piccolo.nome} si è schiantato su {grande.nome.lower()}."))

    def _nubi(self, dt):
        self.prossima_nube -= dt
        if self.prossima_nube <= 0:
            self.aggiungi_nube()
            self.prossima_nube = self.rng.uniform(2.5, 5.5)
        for c in self.corpi:
            if c.vivo and c.tipo == "nube":
                c.eta += dt
                if c.eta > VITA_NUBE and not c.tenuto:
                    c.vivo = False                      # la nube si disperde
        st = self.stella
        for c in self.corpi:
            if c.vivo and c is not st and math.hypot(c.x - st.x, c.y - st.y) > DISTANZA_PERSA:
                c.vivo = False
                if c.tipo in ("pianeta", "compagna"):
                    self.eventi.append(("Perso nello spazio", f"{c.nome} è sfuggito alla gravità della stella."))
        self.corpi = [c for c in self.corpi if c.vivo or c is st]

    def _particelle(self, dt):
        vive = []
        for p in self.particelle:
            p.vita += dt
            if p.vita >= p.durata:
                continue
            smorza = math.exp(-p.attrito * dt)
            p.vx *= smorza
            p.vy *= smorza
            p.x += p.vx * dt
            p.y += p.vy * dt
            vive.append(p)
        self.particelle = vive[-600:]
        self.effetti = [e for e in self.effetti if self.t - e[3] < e[4]]

    def _orbite(self):
        st = self.stella
        in_orbita = 0
        for c in self.corpi:
            if not c.vivo or c.tipo not in ("pianeta", "compagna") or self.fase == "vuoto":
                continue
            a = math.atan2(c.y - st.y, c.x - st.x)
            if c.angolo is not None and not c.tenuto:
                d = (a - c.angolo + math.pi) % (2 * math.pi) - math.pi
                c.giri += abs(d) / (2 * math.pi)
            c.angolo = a
            prima = int(c.giri)
            if c.tipo == "pianeta":
                if c.giri >= 3 and prima >= 3 and not self.fatti["orbita"]:
                    self.traguardo("orbita")
                if c.giri >= 1:
                    in_orbita += 1
            c.scia.append((c.x, c.y))
            if len(c.scia) > 90:
                del c.scia[0]
        if in_orbita >= 3:
            self.traguardo("tre_pianeti")
        for c in self.corpi:
            if c.vivo and c.tipo == "pianeta" and int(c.giri) > getattr(c, "_contati", 0):
                self.punti += 5 * (int(c.giri) - getattr(c, "_contati", 0))
                c._contati = int(c.giri)

    # ------------------------------------------------------------------ descrizioni
    def descrizione(self, c):
        st = self.stella
        if c is st:
            s = self.stato()
            if s is None:
                return "Qui c'era una stella"
            fase = {"protostella": "nube che si contrae: nutrila fino a 0,08 masse solari",
                    "sequenza": f"brucia idrogeno · vita al {ms.numero(100 * min(1, self.frazione), 2)} %",
                    "gigante": "gigante: si sta gonfiando", "nana_bianca": "nana bianca",
                    "neutroni": "stella di neutroni", "buco_nero": "buco nero"}.get(self.fase, "")
            return f"{s['nome']} · {ms.numero(st.m)} masse solari\n{fase}"
        d = math.hypot(c.x - st.x, c.y - st.y)
        v = math.hypot(c.vx - st.vx, c.vy - st.vy)
        energia = 0.5 * v * v - K_GRAV * self.g * max(st.m, 1e-3) / math.sqrt(d * d + MORBIDEZZA ** 2)
        legato = "in orbita" if energia < 0 else "sta scappando"
        if c.tipo == "nube":
            return f"{c.nome}\ntrascinala o lanciala nella stella"
        testo = f"{c.nome}\n{legato} · {ms.numero(c.giri, 2)} giri"
        return testo


# =========================================================================== figure (Pillow, con trasparenza)
_CACHE = {}


def _rgb(c, k=1.0):
    return tuple(int(255 * max(0.0, min(1.0, v * k))) for v in c)


def figura_nube(raggio, seme):
    """Nube rosa-viola sfumata, sempre uguale per lo stesso seme."""
    raggio = max(4, int(raggio))
    chiave = ("nube", raggio, seme % 5)
    if chiave in _CACHE:
        return _CACHE[chiave]
    rng = np.random.default_rng(seme % 5)
    n = 2 * raggio + 2
    a = np.zeros((n, n), np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) - n / 2
    for _ in range(9):
        cx, cy = rng.normal(0, raggio * 0.28, 2)
        s = raggio * rng.uniform(0.25, 0.5)
        a += np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * s * s))
    a = a / a.max()
    a *= np.clip(1 - np.hypot(xx, yy) / (raggio + 1), 0, 1)
    col = np.array([245, 140, 205], np.float32)
    col2 = np.array([150, 110, 255], np.float32)
    t = np.clip(np.hypot(xx, yy) / raggio, 0, 1)[..., None]
    rgb = col * (1 - t) + col2 * t
    rgba = np.dstack([rgb, np.clip(a * 210, 0, 255)]).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA")
    _CACHE[chiave] = im
    return im


def figura_pianeta(raggio, sottotipo, colore):
    raggio = max(3, int(round(raggio)))
    chiave = ("pianeta", raggio, sottotipo)
    if chiave in _CACHE:
        return _CACHE[chiave]
    s = 4
    n = (2 * raggio + 4) * s
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n // 2
    R = raggio * s
    d.ellipse((c - R, c - R, c + R, c + R), fill=_rgb(colore) + (255,))
    if sottotipo == "gigante":
        for k, y in enumerate(range(-R, R, max(2, R // 3))):
            d.rectangle((c - R, c + y, c + R, c + y + max(1, R // 6)), fill=_rgb(colore, 0.8 if k % 2 else 1.1) + (255,))
    if sottotipo == "oceano":
        d.ellipse((c - R * 0.4, c - R * 0.5, c + R * 0.1, c - R * 0.1), fill=(90, 160, 80, 255))
    # ombra dal lato opposto alla luce
    ombra = Image.new("L", (n, n), 0)
    do = ImageDraw.Draw(ombra)
    do.ellipse((c - R * 0.55, c - R * 0.55, c + R * 1.6, c + R * 1.6), fill=140)
    ombra = ombra.filter(ImageFilter.GaussianBlur(R * 0.35))
    nero = Image.new("RGBA", (n, n), (0, 0, 0, 255))
    maschera = Image.new("L", (n, n), 0)
    ImageDraw.Draw(maschera).ellipse((c - R, c - R, c + R, c + R), fill=255)
    im = Image.composite(Image.composite(nero, im, ombra), Image.new("RGBA", (n, n), (0, 0, 0, 0)), maschera)
    im = im.resize((n // s, n // s), Image.LANCZOS)
    _CACHE[chiave] = im
    return im


def figura_stella_compagna(raggio, colore):
    raggio = max(2, int(round(raggio)))
    chiave = ("compagna", raggio, tuple(round(v, 2) for v in colore))
    if chiave in _CACHE:
        return _CACHE[chiave]
    n = int(raggio * 4.2) + 4
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) - n / 2
    d = np.hypot(xx, yy) / raggio
    disco = np.clip(raggio * (1 - d) + 0.5, 0, 1)
    alone = np.where(d > 1, np.exp(-(d - 1) / 0.45), 1.0) * np.clip((2.0 - d) / 0.4, 0, 1) * 0.55
    alfa = np.maximum(disco, alone)
    mu = np.sqrt(np.clip(1 - d * d, 0, 1))
    luce = np.where(d <= 1, 0.55 + 0.45 * mu, 1.0)
    rgb = np.array(colore, np.float32)[None, None, :] * 255 * luce[..., None]
    rgba = np.dstack([np.clip(rgb, 0, 255), alfa * 255]).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA")
    _CACHE[chiave] = im
    return im


def cielo(larghezza, altezza, seme=9):
    rng = np.random.default_rng(seme)
    f = np.zeros((altezza, larghezza, 3), np.float32)
    f[:] = (4, 6, 14)
    n = int(larghezza * altezza / 700)
    xs, ys = rng.integers(0, larghezza, n), rng.integers(0, altezza, n)
    lum = rng.uniform(50, 220, n) * (rng.uniform(0, 1, n) ** 3 * 0.85 + 0.15)
    f[ys, xs] += lum[:, None]
    # una tenue via lattea diagonale
    yy, xx = np.mgrid[0:altezza, 0:larghezza].astype(np.float32)
    banda = np.exp(-(((xx * 0.45 - yy + altezza * 0.2) / (0.18 * altezza)) ** 2))
    f += banda[..., None] * np.array([14, 12, 22], np.float32)
    return Image.fromarray(np.clip(f, 0, 255).astype(np.uint8), "RGB")


# =========================================================================== prova
def autotest_gioco(stampa=print):
    prove = []

    def prova(nome, ok, dettaglio=""):
        prove.append(bool(ok))
        stampa(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {dettaglio}" if dettaglio else ""))

    # orbita: un pianeta a 200 px dal Sole fa un giro in ~6 s e resta in orbita
    w = Mondo(seme=1)
    w.corpi = [w.stella]
    w.stella.m = 1.0
    w._cambia_fase("sequenza")
    vx, vy = w.velocita_circolare(200, 0)
    p = w.aggiungi_pianeta(200, 0, vx, vy, "roccioso")
    for _ in range(int(6.5 * 30)):
        w._passetto(1 / 30)
        w._orbite()
    d = math.hypot(p.x, p.y)
    prova("orbita circolare: un giro in ~6 s, distanza costante", 0.8 < p.giri < 1.3 and 180 < d < 220,
          f"{p.giri:.2f} giri, distanza {d:.0f} px")
    # nutrire: dalla protostella alla fusione
    w = Mondo(seme=2)
    w.corpi = [w.stella]
    w.prossima_nube = 1e9
    w.nutri(0.05)
    prova("nutrire oltre 0,08 masse solari accende la fusione", w.fase == "sequenza" and w.fatti["fusione"],
          f"{w.stella.m:.2f} masse solari, fase {w.fase}")
    # vita del Sole → gigante → nebulosa + nana bianca
    w.nutri(0.9)
    t = 0
    pianeta = w.aggiungi_pianeta(60, 0, *w.velocita_circolare(60, 0), "roccioso")
    while w.fase in ("sequenza", "gigante") and t < 300:
        w.passo(0.25)
        t += 0.25
    prova("il Sole vive, diventa gigante e finisce in nana bianca", w.fase == "nana_bianca" and w.fatti["nebulosa"],
          f"{t:.0f} s di gioco, resto {ms.numero(w.stella.m)} masse solari")
    prova("la gigante inghiotte il pianeta vicino", not pianeta.vivo and w.fatti["inghiottito"])
    # nutrire la nana bianca → supernova Ia → rinascita
    for _ in range(12):
        if w.fase == "nana_bianca":
            w.nutri(0.1)
    prova("nana bianca oltre Chandrasekhar → supernova Ia", w.fatti["ia"] and w.fase == "vuoto")
    w.prossima_nube = 1e9
    for _ in range(40):
        w.passo(0.25)
    prova("dai resti rinasce una nube", w.fase == "protostella")
    # 15 masse solari → supernova → stella di neutroni → (nutrita) buco nero
    w = Mondo(seme=3)
    w.corpi = [w.stella]
    w.prossima_nube = 1e9
    w.nutri(14.95)
    t = 0
    while w.fase in ("sequenza", "gigante") and t < 200:
        w.passo(0.25)
        t += 0.25
    prova("15 masse solari: supernova e stella di neutroni", w.fase == "neutroni" and w.fatti["supernova"],
          f"{t:.0f} s, resto {ms.numero(w.stella.m)}")
    w.nutri(1.0)
    prova("stella di neutroni nutrita → buco nero", w.fase == "buco_nero")
    # 40 masse solari → buco nero diretto; G doppia
    w = Mondo(g=2.0, seme=4)
    w.corpi = [w.stella]
    w.prossima_nube = 1e9
    w.nutri(9.95)
    t = 0
    while w.fase in ("sequenza", "gigante") and t < 200:
        w.passo(0.25)
        t += 0.25
    prova("G doppia: 10 masse solari bastano per un buco nero (limiti ∝ G^-1,5)",
          w.fase == "buco_nero" and w.fatti["g_diversa"], f"{w.fase}, {ms.numero(w.stella.m)} masse solari")
    # supernova: la massa persa slega i pianeti
    w = Mondo(seme=5)
    w.corpi = [w.stella]
    w.prossima_nube = 1e9
    w.nutri(11.95)
    p = w.aggiungi_pianeta(300, 0, *w.velocita_circolare(300, 0), "gigante")
    while w.fase in ("sequenza", "gigante"):
        w.passo(0.25)
    for _ in range(80):
        w.passo(0.25)
    prova("dopo la supernova il pianeta lontano scappa", not p.vivo or math.hypot(p.x, p.y) > 900,
          f"distanza {math.hypot(p.x, p.y):.0f} px")
    # compagna che cade sulla stella
    w = Mondo(seme=6)
    w.corpi = [w.stella]
    w.prossima_nube = 1e9
    w.nutri(0.95)
    w.aggiungi_compagna(150, 0, 0, 0, 0.5)
    for _ in range(60):
        w.passo(1 / 15)
    prova("una compagna lanciata contro la stella si fonde", w.fatti["scontro_stelle"] and abs(w.stella.m - 1.5) < 0.05,
          f"{ms.numero(w.stella.m)} masse solari")
    # nubi che arrivano da sole
    w = Mondo(seme=7)
    for _ in range(600):
        w.passo(0.1)
    prova("nubi che arrivano e nutrono la stella", w.massa_mangiata > 0 and w.punti > 0,
          f"mangiate {ms.numero(w.massa_mangiata)} masse solari, {w.punti} punti")
    # figure
    ok = all(im.size[0] > 0 for im in (figura_nube(30, 1), figura_pianeta(6, "gigante", (0.9, 0.7, 0.5)),
                                       figura_stella_compagna(10, (1, 0.8, 0.6)), cielo(200, 120)))
    prova("figure di nubi, pianeti, compagne e cielo", ok)
    prova("traiettoria prevista", len(Mondo(seme=8).traiettoria(200, 0, 0, 150)) > 10)
    return sum(prove), len(prove)


if __name__ == "__main__":
    ok, n = autotest_gioco()
    print(f"{ok}/{n}")
