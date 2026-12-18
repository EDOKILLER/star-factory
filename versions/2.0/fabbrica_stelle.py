#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fabbrica di stelle 2.0 – nutri la stella, costruisci il suo sistema e guardala vivere
© 2026 Edoardo Battistel · licenza BSD-3

Finestra costruita con la libreria comune finestra_comune.py 1.1; la fisica è in motore_stelle.py,
l'animazione (stella che ruota, pulsar, disco del buco nero) in animazione_stelle.py, il gioco in gioco_stelle.py.
Uso:
    python3 fabbrica_stelle.py                 finestra
    python3 fabbrica_stelle.py --scala 200     dimensione del testo all'avvio
    python3 fabbrica_stelle.py --autotest      prove dei calcoli + finestra (controlla_finestra)
"""
import argparse
import math
import sys
import time
import traceback
from pathlib import Path

import motore_stelle as ms
import animazione_stelle as an
import gioco_stelle as gs

VERSIONE = ms.VERSIONE
NOME = "Fabbrica di stelle"
PERSONALIZZATA = "Stella fatta da te"
STELLA_DEL_GIOCO = "La stella del gioco"
BASE = dict(log_m=0.0, log_g=0.0, delta=0.0, esempio="Sole", velocita="Normale", strumento="Un pianeta",
            compagna="0,5 masse solari")
VELOCITA = {"Lenta": 2.0, "Normale": 1.0, "Veloce": 0.4}
INTERVALLO_MS = 40                      # 25 fotogrammi al secondo al massimo
STATI = (("naturale", "Stato naturale"), ("gigante", "Gigante"), ("nana_bianca", "Nana bianca"),
         ("neutroni", "Stella di neutroni"), ("buco_nero", "Buco nero"))


def etichetta_minima(fc):
    """Etichetta che, quando la sua pagina è nascosta, va a capo a 16 caratteri «0» invece che ogni 40 px. Sul PC (autotest del 17/12) le pagine scorrevoli
    nascoste sono larghe 1 px: le Etichette normali andavano a capo ogni 40 px, la pagina dei numeri diventava
    alta decine di migliaia di pixel e X si chiudeva con «BadAlloc … X_CreatePixmap» (come Microlensing il 6/12)."""

    class EtichettaMinima(fc.Etichetta):
        def __init__(self, padre, testo="", **opzioni):
            super().__init__(padre, testo, **opzioni)
            self._minimo = fc._f(None).larghezza_colonna(16)
            fc._f(None).al_cambio_scala(lambda s: setattr(self, "_minimo", fc._f(None).larghezza_colonna(16)))

        def _adatta(self, evento):
            # solo quando la pagina è nascosta (larga pochi pixel) si usa il minimo
            w = evento.width - 2 if evento.width > 80 else self._minimo
            if abs(w - self._ultima) > 2:
                self._ultima = w
                self.configure(wraplength=w)
    return EtichettaMinima


class RigaCursore:
    """Titolo e valore sopra, poi «−», cursore e «+». Costruita dentro una cornice ttk."""

    def __init__(self, fc, ttk, tk, padre, titolo, minimo, massimo, valore, passo, comando):
        self.minimo, self.massimo, self.passo, self.comando = minimo, massimo, passo, comando
        self._blocca = False
        self.cornice = ttk.Frame(padre)
        c = self.cornice
        c.columnconfigure(0, weight=1)
        self.titolo = fc.Etichetta(c, titolo)
        self.titolo.grid(row=0, column=0, sticky="ew")
        self.valore = fc.Etichetta(c, "", style="Valore.TLabel")
        self.valore.grid(row=1, column=0, sticky="ew")
        fila = ttk.Frame(c)
        fila.grid(row=2, column=0, sticky="ew", pady=(2, 0))
        fila.columnconfigure(1, weight=1)
        self.var = tk.DoubleVar(padre, value=valore)
        self.meno = ttk.Button(fila, text="−", width=3, command=lambda: self.sposta(-1))
        self.meno.grid(row=0, column=0, sticky="w")
        self.scala = ttk.Scale(fila, from_=minimo, to=massimo, orient="horizontal", variable=self.var,
                               command=self._mosso)
        self.scala.grid(row=0, column=1, sticky="ew", padx=6)
        self.piu = ttk.Button(fila, text="+", width=3, command=lambda: self.sposta(+1))
        self.piu.grid(row=0, column=2, sticky="e")
        fc._f(None).importante(self.scala)

    def get(self):
        return float(self.var.get())

    def set(self, valore, avvisa=False):
        self._blocca = not avvisa
        self.var.set(min(self.massimo, max(self.minimo, float(valore))))
        self._blocca = False
        if avvisa:
            self.comando(self.get())

    def sposta(self, verso):
        self.set(self.get() + verso * self.passo, avvisa=True)

    def _mosso(self, _valore):
        if not self._blocca:
            self.comando(self.get())


class Animazione:
    """La scheda «Animazione»: una tela Tk con il fondo fisso, il riquadro della stella che cambia a ogni
    fotogramma (animazione_stelle.Scena) e i testi e il righello disegnati da Tk sopra."""

    def __init__(self, prog, padre):
        import tkinter as tk
        from PIL import ImageTk
        self.ImageTk = ImageTk
        self.prog, self.f = prog, prog.f
        self.tela = tk.Canvas(padre, background="#05070f", highlightthickness=0, borderwidth=0,
                              width=200, height=150)
        self.tela.pack(fill="both", expand=True)
        self.scena = an.Scena()
        self.stella = None
        self.pronta = False
        self.ferma = False
        self.fase = 0.0
        self.fotogrammi = 0
        self.ms_ultimo = 0.0
        self.ultimo_tempo = None
        self._attesa = None
        self._misura = (0, 0)
        self.y0 = 0
        self._img_sfondo = self._img_stella = None
        self.id_sfondo = self.tela.create_image(0, 0, anchor="nw")
        self.id_stella = self.tela.create_image(0, 0, anchor="nw")
        self.tela.bind("<Configure>", lambda e: self._programma(), add="+")
        self.f.al_cambio_scala(lambda sc: self._programma())
        # mouse: trascinare fa girare (e inclinare) la stella, la rotella la schiaccia o la gonfia
        self.inclinazione = an.INCLINAZIONE_ASSE
        self.spinta = 0.0                       # giri al secondo dati con la mano, si smorzano piano piano
        self._presa = None                      # (x, y, tempo) dell'ultimo movimento col tasto premuto
        self._vx = 0.0
        self.mouse = (None, None)
        self.tela.configure(cursor="fleur")
        for evento, funzione in (("<ButtonPress-1>", self._premi), ("<B1-Motion>", self._trascina),
                                 ("<ButtonRelease-1>", self._lascia), ("<Double-Button-1>", self._raddrizza),
                                 ("<Motion>", self._passa), ("<Leave>", self._esci),
                                 ("<MouseWheel>", self._rotella), ("<Button-4>", self._rotella),
                                 ("<Button-5>", self._rotella)):
            self.tela.bind(evento, funzione, add="+")
        self.f.radice.after(INTERVALLO_MS, self._passo)

    def visibile(self):
        try:
            return bool(self.tela.winfo_viewable()) and self.tela.winfo_width() > 50 and self.tela.winfo_height() > 50
        except Exception:
            return False

    def imposta(self, stella):
        self.stella = stella
        self._programma()

    def _programma(self):
        if self._attesa is not None:
            try:
                self.tela.after_cancel(self._attesa)
            except Exception:
                pass
        self._attesa = self.tela.after(30, self._ricostruisci)

    def _ricostruisci(self):
        """Tre fasce: in alto nome, classe e avviso; in mezzo la scena che gira; in basso rotazione, dati e
        righello. Così i testi non finiscono mai sopra la stella (prima prova del 17/12: si sovrapponevano)."""
        self._attesa = None
        if self.stella is None or not self.visibile():
            self.pronta = False
            return
        w, h = self.tela.winfo_width(), self.tela.winfo_height()
        self._misura = (w, h)
        self.tela.delete("testi")
        alto = self._testi_alto(w)
        basso = self._testi_basso(w, h)
        self.y0 = alto
        area = max(60, basso - alto)
        self.scena.imposta(self.stella, w, area, self.inclinazione)
        self._img_sfondo = self.ImageTk.PhotoImage(self.scena.sfondo(), master=self.tela)
        self.tela.itemconfigure(self.id_sfondo, image=self._img_sfondo)
        self.tela.coords(self.id_sfondo, 0, self.y0)
        self._sole()
        self.tela.tag_raise("testi")
        self.pronta = True
        self._disegna()

    def periodo(self):
        fattore = VELOCITA.get(self.prog.t_velocita.get(), 1.0)
        return an.periodo_animazione(self.stella["rotazione"]["periodo"], fattore)

    def _testi_alto(self, w):
        """Nome, classe e (se c'è) l'avviso; restituisce dove finisce la fascia in alto."""
        t, s, f = self.tela, self.stella, self.f
        riga = f.altezza_riga()
        m = int(0.5 * riga)
        a = t.create_text(m, m, text=s["nome"], fill="#f3f4f6", anchor="nw", font="FCTitolo", tags="testi")
        x = t.bbox(a)[2] + riga
        b = t.create_text(x, t.bbox(a)[3], text=f"classe {s['classe']}", fill="#d1d5db", anchor="sw",
                          font="FCPiccolo", tags="testi")
        if t.bbox(b)[2] > w - m:                     # non ci sta accanto al nome: va sotto
            t.coords(b, m, t.bbox(a)[3])
            t.itemconfigure(b, anchor="nw")
        fondo = max(t.bbox(a)[3], t.bbox(b)[3])
        if s["avviso"]:
            c = t.create_text(m, fondo + int(0.2 * riga), text=s["avviso"], fill="#fbbf24", anchor="nw",
                              width=w - 2 * m, font="FCPiccolo", justify="left", tags="testi")
            fondo = t.bbox(c)[3]
        return fondo + int(0.2 * riga)

    def _testi_basso(self, w, h):
        """Righello in fondo, sopra due righe (rotazione e dati); restituisce dove comincia la fascia in basso."""
        t, s, f = self.tela, self.stella, self.f
        riga = f.altezza_riga()
        m = int(0.5 * riga)
        grigio = "#9ca3af"
        x0, x1 = 0.04 * w, 0.91 * w

        def X(km):
            return x0 + (x1 - x0) * (math.log10(km) + 1) / 12.0
        # numeri sotto la linea, solo ogni 2 decadi, «km» una volta in fondo a destra
        yb = h - int(1.25 * riga)
        t.create_line(x0, yb, x1, yb, fill=grigio, tags="testi")
        for e in range(-1, 12, 2):
            t.create_line(X(10 ** e), yb, X(10 ** e), yb + 0.2 * riga, fill=grigio, tags="testi")
            t.create_text(X(10 ** e), yb + 0.25 * riga, text="10" + str(e).translate(ms._APICI), fill=grigio,
                          anchor="n", font="FCPiccolo", tags="testi")
        t.create_text(x1 + 0.3 * riga, yb, text="km", fill=grigio, anchor="w", font="FCPiccolo", tags="testi")
        # nomi su due livelli, così «Terra», «Giove» e «Sole» (vicini) non si sovrappongono
        cima = yb
        for km, nome, livello in ((10, "neutroni", 0), (ms.R_TERRA_KM, "Terra", 1), (ms.R_GIOVE_KM, "Giove", 0),
                                  (ms.R_SOLE / ms.KM, "Sole", 1), (ms.UA_KM, "Terra-Sole", 0)):
            alto = (0.5 + 0.85 * livello) * riga
            t.create_line(X(km), yb, X(km), yb - alto, fill="#4b5563", tags="testi")
            i = t.create_text(X(km), yb - alto, text=nome, fill=grigio, anchor="s", font="FCPiccolo", tags="testi")
            cima = min(cima, t.bbox(i)[1])
        km = min(max(s["r"] * ms.R_SOLE / ms.KM, 0.1), 1e11)
        c = s["colore"] if s["tipo"] != "buco_nero" else (0.98, 0.75, 0.14)
        colore = "#%02x%02x%02x" % tuple(int(255 * v) for v in c)
        q = 0.32 * riga
        t.create_polygon(X(km) - q, yb - 2.2 * q, X(km) + q, yb - 2.2 * q, X(km), yb - 0.2 * q, fill=colore,
                         outline="white", tags="testi")
        # rotazione e dati, a sinistra, sopra il righello
        rot = s["rotazione"]
        giro = ms.tempo(rot["periodo"])
        if s["tipo"] == "buco_nero":
            riga_rot = f"Il bordo interno del disco fa un giro in {giro}"
        elif s["tipo"] == "neutroni":
            riga_rot = f"Un giro in {giro}: i fasci spazzano lo spazio come un faro"
        else:
            riga_rot = f"Un giro su se stessa in {giro}"
            if rot["schiacciamento"] > 0.01:
                riga_rot += f", schiacciata del {ms.numero(100 * rot['schiacciamento'])} % ai poli"
        riga_rot += f" (animazione: un giro ogni {ms.numero(self.periodo())} s)"
        # i numeri completi sono nella scheda «Numeri»: qui solo la rotazione, per lasciare spazio alla stella
        d = t.create_text(m, cima - int(0.3 * riga), text=riga_rot, fill="#e5e7eb", anchor="sw",
                          width=w - 2 * m, font="FCPiccolo", justify="left", tags="testi")
        return t.bbox(d)[1] - int(0.2 * riga)

    def _sole(self):
        """Il Sole tratteggiato, per confronto."""
        t, s = self.tela, self.stella
        cx, cy = self.scena.centro()
        cy += self.y0
        rs = self.scena.raggio_sole()
        if abs(rs - self.scena.raggio()) > 0.05 * rs and s["tipo"] != "buco_nero":
            t.create_oval(cx - rs, cy - rs, cx + rs, cy + rs, outline="#6b7280", dash=(4, 4), tags="testi")
            t.create_text(cx + 0.72 * rs, cy - 0.72 * rs, text="Sole", fill="#6b7280", anchor="sw",
                          font="FCPiccolo", tags="testi")

    def _passo(self):
        inizio = time.perf_counter()
        try:
            if self.pronta and not self.ferma and self.visibile():
                adesso = time.perf_counter()
                if self.ultimo_tempo is not None:
                    dt = adesso - self.ultimo_tempo
                    if self._presa is None:              # mentre la si tiene in mano non gira da sola
                        self.fase = (self.fase + dt / self.periodo() + self.spinta * dt) % 1.0
                        self.spinta *= math.exp(-dt / 2.0)
                self.ultimo_tempo = adesso
                if (self.tela.winfo_width(), self.tela.winfo_height()) != self._misura:
                    self._programma()
                else:
                    self._disegna()
            else:
                self.ultimo_tempo = None
        except Exception:
            self.prog.errori.append(traceback.format_exc())
            print(self.prog.errori[-1], file=sys.stderr)
        trascorso = 1000 * (time.perf_counter() - inizio)
        try:
            self.f.radice.after(max(10, int(INTERVALLO_MS - trascorso)), self._passo)
        except Exception:
            pass

    def _disegna(self):
        t0 = time.perf_counter()
        im, (x, y) = self.scena.fotogramma(self.fase)
        self._img_stella = self.ImageTk.PhotoImage(im, master=self.tela)
        self.tela.itemconfigure(self.id_stella, image=self._img_stella)
        self.tela.coords(self.id_stella, x, y + self.y0)
        self.fotogrammi += 1
        if self.mouse[0] is not None and self.fotogrammi % 5 == 0:
            self._suggerimento()
        self.ms_ultimo = 1000 * (time.perf_counter() - t0)

    # ------------------------------------------------------------------ mouse
    def _raggio_px(self):
        return max(8.0, self.scena.raggio())

    def _premi(self, e):
        self._presa = (e.x, e.y, time.perf_counter())
        self._vx = 0.0
        self.spinta = 0.0
        self.tela.focus_set()

    def _trascina(self, e):
        if self._presa is None or not self.pronta:
            return
        x, y, t = self._presa
        adesso = time.perf_counter()
        dx, dy = e.x - x, e.y - y
        R = self._raggio_px()
        # la superficie segue il mouse: dx pixel all'equatore = dx / (2π R) giri
        self.fase = (self.fase - dx / (2 * math.pi * R)) % 1.0
        if abs(dy) > 0:
            self.inclinazione = max(-math.radians(80), min(math.radians(80), self.inclinazione + dy / R))
            self.scena.inclina(self.inclinazione)
        dt = max(1e-3, adesso - t)
        self._vx = 0.6 * self._vx + 0.4 * (dx / dt)
        self._presa = (e.x, e.y, adesso)
        self._disegna()
        self._passa(e)

    def _lascia(self, e):
        if self._presa is not None and time.perf_counter() - self._presa[2] < 0.12:
            # lanciata: continua a girare e rallenta piano piano
            self.spinta = max(-4.0, min(4.0, -self._vx / (2 * math.pi * self._raggio_px())))
        self._presa = None

    def _raddrizza(self, e=None):
        self.inclinazione = an.INCLINAZIONE_ASSE
        self.spinta = 0.0
        if self.pronta:
            self.scena.inclina(self.inclinazione)
            self._disegna()
        self.f.stato("Asse di nuovo dritto")

    def _rotella(self, e):
        su = getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0
        verso = 1 if su else -1
        p = self.prog
        stato = int(getattr(e, "state", 0))
        if stato & 0x0004:                          # Ctrl: massa
            p.c_massa.set(p.c_massa.get() + verso * p.c_massa.passo, avvisa=True)
            p.f.stato(f"Massa: {ms.numero(10 ** p.c_massa.get())} masse solari")
        elif stato & 0x0001:                        # Maiusc: G
            p.c_g.set(p.c_g.get() + verso * p.c_g.passo, avvisa=True)
            p.f.stato(f"G = {ms.numero(10 ** p.c_g.get())} × G vera")
        else:                                       # avanti: schiacci, indietro: gonfi
            p.c_delta.set(p.c_delta.get() + verso * p.c_delta.passo, avvisa=True)
            p.f.stato(("Schiacci" if su else "Gonfi") + f" la stella: raggio {ms.raggio_testo(p.stella['r'])}")
        return "break"

    def _esci(self, _e=None):
        self.mouse = (None, None)
        self.tela.delete("suggerimento")

    def _passa(self, e):
        self.mouse = (e.x, e.y)
        self._suggerimento()

    def _suggerimento(self):
        t = self.tela
        t.delete("suggerimento")
        x, y = self.mouse
        if x is None or not self.pronta:
            return
        d = self.scena.info(x, y - self.y0, self.fase)
        if d is None:
            return
        if d["tipo"] == "ombra":
            testo = "Ombra del buco nero: da qui non esce niente, nemmeno la luce"
        elif d["tipo"] == "disco":
            testo = (f"Disco di gas a {ms.numero(d['r_rs'])} raggi di Schwarzschild\n"
                     f"gira al {ms.numero(100 * d['v_c'])} % della velocità della luce · circa {ms.numero(d['t'])} K"
                     " (raggi X)")
        else:
            lat = d["lat"]
            dove = "equatore" if abs(lat) < 2 else f"latitudine {ms.numero(abs(lat), 2)}° {'nord' if lat > 0 else 'sud'}"
            cosa = ""
            if d["polo_magnetico"]:
                cosa = " · polo magnetico: punto caldissimo"
            elif d["macchia"]:
                cosa = " · macchia: campo magnetico intenso, gas più freddo"
            testo = (f"{dove}{cosa}\ntemperatura qui circa {ms.numero(d['t'])} K · "
                     f"gira a {ms.numero(d['v'] / 1000)} km/s")
        riga = self.f.altezza_riga()
        w = t.winfo_width()
        a = "nw" if x < 0.6 * w else "ne"
        dx = 0.8 * riga if a == "nw" else -0.8 * riga
        i = t.create_text(x + dx, y + 0.8 * riga, text=testo, fill="#111827", anchor=a, font="FCPiccolo",
                          justify="left", width=max(200, int(0.45 * w)), tags="suggerimento")
        x0, y0, x1, y1 = t.bbox(i)
        m = int(0.25 * riga)
        r = t.create_rectangle(x0 - m, y0 - m, x1 + m, y1 + m, fill="#fef3c7", outline="#92400e", tags="suggerimento")
        t.tag_lower(r, i)
        t.tag_raise("suggerimento")

    def immagine(self):
        """Il fotogramma attuale a piena misura (senza i testi), per salvarlo."""
        fondo = self.scena.sfondo().copy()
        im, pos = self.scena.fotogramma(self.fase)
        fondo.paste(im, pos)
        return fondo


class Gioco:
    """La scheda «Gioco»: nutri la stella con le nubi e costruisci il suo sistema lanciando pianeti e compagne.
    La logica è in gioco_stelle.Mondo; qui ci sono la tela, il mouse, i disegni e i testi."""

    STRUMENTI = {"Un pianeta": "pianeta", "Una stella compagna": "compagna", "Una nube di gas": "nube"}
    MASSE_COMPAGNA = {"0,1 masse solari": 0.1, "0,5 masse solari": 0.5, "1 massa solare": 1.0,
                      "3 masse solari": 3.0, "10 masse solari": 10.0}
    TEMPO = {"Lenta": 0.5, "Normale": 1.0, "Veloce": 3.0}

    def __init__(self, prog, padre):
        import tkinter as tk
        from PIL import ImageTk
        self.ImageTk = ImageTk
        self.prog, self.f = prog, prog.f
        self.tela = tk.Canvas(padre, background="#04060e", highlightthickness=0, borderwidth=0, width=200, height=150)
        self.tela.pack(fill="both", expand=True)
        self.mondo = gs.Mondo(g=10 ** prog.c_g.get())
        self.zoom = 1.0
        self.cam = [0.0, 0.0]
        self.oggetti = {}                  # id del corpo → (immagine, scia)
        self.foto = {}                     # chiave → PhotoImage (nubi, pianeti, compagne alla misura dello zoom)
        self.particelle = []               # ovali riutilizzati
        self.scena = an.Scena()
        self._chiave_scena = None
        self._img_stella = None
        self.fase_rot = 0.0
        self.id_stella = self.tela.create_image(0, 0, anchor="center")
        self.id_sfondo = self.tela.create_image(0, 0, anchor="nw")
        self.tela.tag_lower(self.id_sfondo)
        self._img_sfondo = None
        self._misura = (0, 0)
        self.messaggi = []                 # (titolo, testo) in coda
        self._messaggio = None             # (titolo, testo, scadenza)
        self.presa = None                  # corpo tenuto con il mouse
        self.fionda = None                 # (x, y) schermo da dove parte il lancio
        self.mouse = (None, None)
        self._ultimo = None
        self._vel_presa = [0.0, 0.0]
        self._sync = 0.0
        self._ultimo_sync = None
        self.fotogrammi = 0
        self.ms_ultimo = 0.0
        self.tela.configure(cursor="crosshair")
        for evento, funzione in (("<ButtonPress-1>", self._premi), ("<B1-Motion>", self._trascina),
                                 ("<ButtonRelease-1>", self._lascia), ("<ButtonPress-3>", self._destro),
                                 ("<Motion>", self._passa), ("<Leave>", self._esci),
                                 ("<MouseWheel>", self._rotella), ("<Button-4>", self._rotella),
                                 ("<Button-5>", self._rotella)):
            self.tela.bind(evento, funzione, add="+")
        self.f.radice.after(INTERVALLO_MS, self._ciclo)

    # ------------------------------------------------------------------ misure
    def attivo(self):
        try:
            return bool(self.tela.winfo_viewable()) and self.tela.winfo_width() > 50 and self.tela.winfo_height() > 50
        except Exception:
            return False

    @property
    def z(self):
        """Zoom vero: quello della rotella per la misura della scheda (a zoom 1 si vedono ~800 px del mondo)."""
        w, h = self._misura
        return self.zoom * max(0.5, min(w, h) / 800.0)

    def schermo(self, x, y):
        w, h = self._misura
        z = self.z
        return w / 2 + (x - self.cam[0]) * z, h / 2 + (y - self.cam[1]) * z

    def mondo_da(self, sx, sy):
        w, h = self._misura
        z = self.z
        return self.cam[0] + (sx - w / 2) / z, self.cam[1] + (sy - h / 2) / z

    def _sfondo(self):
        w, h = self.tela.winfo_width(), self.tela.winfo_height()
        if (w, h) != self._misura:
            self._misura = (w, h)
            self._img_sfondo = self.ImageTk.PhotoImage(gs.cielo(w, h), master=self.tela)
            self.tela.itemconfigure(self.id_sfondo, image=self._img_sfondo)
            self.tela.tag_lower(self.id_sfondo)

    # ------------------------------------------------------------------ ciclo
    def _ciclo(self):
        inizio = time.perf_counter()
        try:
            if self.attivo():
                adesso = time.perf_counter()
                dt_vero = 0.0 if self._ultimo is None else min(0.1, adesso - self._ultimo)
                self._ultimo = adesso
                self._sfondo()
                fermo = self.prog.animazione.ferma
                if not fermo and dt_vero > 0:
                    self.avanza(dt_vero)
                self.disegna(dt_vero)
            else:
                self._ultimo = None
        except Exception:
            self.prog.errori.append(traceback.format_exc())
            print(self.prog.errori[-1], file=sys.stderr)
        trascorso = 1000 * (time.perf_counter() - inizio)
        try:
            self.f.radice.after(max(10, int(INTERVALLO_MS - trascorso)), self._ciclo)
        except Exception:
            pass

    def avanza(self, dt_vero):
        m = self.mondo
        m.g = 10 ** self.prog.c_g.get()
        w, h = self._misura
        m.vista = 0.5 * math.hypot(w, h) / self.z
        dt = dt_vero * self.TEMPO.get(self.prog.t_velocita.get(), 1.0)
        m.passo(dt)
        st = m.stella
        k = min(1.0, dt_vero * 3)
        self.cam[0] += (st.x - self.cam[0]) * k
        self.cam[1] += (st.y - self.cam[1]) * k
        if self.presa is not None and not self.presa.vivo:
            self.presa = None
        while m.eventi:
            self.messaggi.append(m.eventi.pop(0))
        self._sync += dt_vero
        if self._sync > 0.3:
            self._sync = 0.0
            self.verso_cursori()

    # ------------------------------------------------------------------ cursori ↔ gioco
    def verso_cursori(self):
        """La stella del gioco diventa la stella di tutta la finestra (cursori, numeri, animazione)."""
        m = self.mondo
        if m.fase == "vuoto":
            return
        chiave = (round(math.log10(max(m.stella.m, 1e-3)), 3), round(m.delta(), 2))
        if chiave == self._ultimo_sync:
            return
        self._ultimo_sync = chiave
        p = self.prog
        p.c_massa.set(math.log10(min(500.0, max(0.01, m.stella.m))))
        p.c_delta.set(m.delta())
        p.t_esempio.set(STELLA_DEL_GIOCO)
        p.aggiorna()

    def da_cursori(self):
        """Hai mosso il cursore della massa (o scelto un esempio): la stella del gioco prende quella massa."""
        m = self.mondo
        if m.fase == "vuoto":
            return
        nuova = 10 ** self.prog.c_massa.get()
        m.stella.m = nuova
        lim = m.limiti()
        if m.fase == "protostella" and nuova >= lim["fusione"]:
            m.nutri(0.0)
        elif m.fase == "sequenza" and nuova < lim["fusione"]:
            m._cambia_fase("protostella")
        else:
            m.nutri(0.0)
        m._chiave_s = None
        m._aggiorna_stella()
        self._ultimo_sync = None

    # ------------------------------------------------------------------ disegno
    def _foto(self, chiave, fabbrica):
        f = self.foto.get(chiave)
        if f is None:
            if len(self.foto) > 400:
                self.foto.clear()
            f = self.foto[chiave] = self.ImageTk.PhotoImage(fabbrica(), master=self.tela)
        return f

    def disegna(self, dt_vero):
        t0 = time.perf_counter()
        t, m, z = self.tela, self.mondo, self.z
        vivi = set()
        for c in m.corpi:
            if c is m.stella or not c.vivo:
                continue
            vivi.add(c.id)
            if c.id not in self.oggetti:
                scia = t.create_line(0, 0, 0, 0, fill="#334155", width=1, state="hidden", tags="corpo")
                img = t.create_image(0, 0, anchor="center", tags="corpo")
                self.oggetti[c.id] = (img, scia)
            img, scia = self.oggetti[c.id]
            r = max(2, int(round(c.r * z)))
            if c.tipo == "nube":
                foto = self._foto(("n", r, c.seme % 5), lambda: gs.figura_nube(r, c.seme))
            elif c.tipo == "pianeta":
                rp = max(2, r)
                foto = self._foto(("p", rp, c.sottotipo), lambda: gs.figura_pianeta(rp, c.sottotipo, c.colore))
            else:
                foto = self._foto(("c", r, tuple(round(v, 2) for v in c.colore)),
                                  lambda: gs.figura_stella_compagna(r, c.colore))
            x, y = self.schermo(c.x, c.y)
            t.itemconfigure(img, image=foto)
            t.coords(img, x, y)
            if len(c.scia) >= 2 and c.tipo in ("pianeta", "compagna"):
                punti = []
                for px, py in c.scia[::2]:
                    punti.extend(self.schermo(px, py))
                punti.extend((x, y))
                colore = "#%02x%02x%02x" % tuple(int(90 * v + 30) for v in c.colore)
                t.coords(scia, *punti)
                t.itemconfigure(scia, state="normal", fill=colore)
        for cid in list(self.oggetti):
            if cid not in vivi:
                for item in self.oggetti.pop(cid):
                    t.delete(item)
        self._disegna_stella(dt_vero)
        self._disegna_particelle()
        self._disegna_effetti()
        self._hud()
        self._disegna_fionda()
        if self.mouse[0] is not None and self.fotogrammi % 4 == 0 and self.fionda is None:
            self._suggerimento()
        t.tag_raise("particella")
        t.tag_raise("effetto")
        t.tag_raise("fionda")
        t.tag_raise("hud")
        t.tag_raise("suggerimento")
        self.fotogrammi += 1
        self.ms_ultimo = 1000 * (time.perf_counter() - t0)

    def _disegna_stella(self, dt_vero):
        t, m = self.tela, self.mondo
        if m.fase == "vuoto" or not m.stella.vivo:
            t.itemconfigure(self.id_stella, state="hidden")
            return
        s = m.stato()
        R = max(2.0, m.stella.r * self.z)
        chiave = (s["nome"], s["classe"], round(R, 0 if R < 40 else -1), tuple(round(v, 2) for v in s["colore"]))
        if chiave != self._chiave_scena:
            self._chiave_scena = chiave
            w, h = an.misura_sprite(s, R)
            self.scena.imposta(s, w, h, raggio_px=R)
        periodo = an.periodo_animazione(s["rotazione"]["periodo"], 1.0)
        self.fase_rot = (self.fase_rot + dt_vero / periodo) % 1.0
        self._img_stella = self.ImageTk.PhotoImage(self.scena.sprite_rgba(self.fase_rot), master=t)
        x, y = self.schermo(m.stella.x, m.stella.y)
        t.itemconfigure(self.id_stella, image=self._img_stella, state="normal")
        t.coords(self.id_stella, x, y)
        t.tag_raise(self.id_stella)

    def _disegna_particelle(self):
        t, m = self.tela, self.mondo
        visibili = m.particelle[-350:]
        while len(self.particelle) < len(visibili):
            self.particelle.append(t.create_oval(0, 0, 0, 0, outline="", tags="particella"))
        for i, p in enumerate(visibili):
            item = self.particelle[i]
            x, y = self.schermo(p.x, p.y)
            r = max(1.0, p.r * min(2.0, self.z))
            k = max(0.0, 1 - p.vita / p.durata)
            colore = "#%02x%02x%02x" % tuple(int(255 * v * k + 6 * (1 - k)) for v in p.colore)
            t.coords(item, x - r, y - r, x + r, y + r)
            t.itemconfigure(item, fill=colore, state="normal")
        for item in self.particelle[len(visibili):]:
            t.itemconfigure(item, state="hidden")

    def _disegna_effetti(self):
        t, m = self.tela, self.mondo
        t.delete("effetto")
        w, h = self._misura
        for tipo, x, y, t0, durata, colore in m.effetti:
            p = (m.t - t0) / durata
            if p < 0:
                continue
            sx, sy = self.schermo(x, y)
            k = max(0.0, 1 - p)
            col = "#%02x%02x%02x" % tuple(int(255 * v * k + 6 * (1 - k)) for v in colore)
            if tipo == "anello":
                r = (30 + 520 * p) * self.z
                t.create_oval(sx - r, sy - r, sx + r, sy + r, outline=col, width=max(1, int(6 * k)), tags="effetto")
            elif tipo == "lampo" and p < 1:
                motivo = "gray50" if p < 0.3 else ("gray25" if p < 0.6 else "gray12")
                t.create_rectangle(0, 0, w, h, fill="white", outline="", stipple=motivo, tags="effetto")

    def _hud(self):
        """Testi compatti in alto (stella, vita, punti, prossimo traguardo) e in basso (messaggi e aiuto), così il
        centro resta libero per il gioco (prima prova: i testi coprivano la stella)."""
        t, m, f = self.tela, self.mondo, self.f
        t.delete("hud")
        w, h = self._misura
        riga = f.altezza_riga()
        mg = int(0.4 * riga)
        s = m.stato()
        if s is None:
            titolo, sotto = "Nessuna stella", "il gas dell'esplosione si sta raccogliendo"
        else:
            titolo = f"{s['nome']} · {ms.numero(m.stella.m)} masse solari"
            sotto = {"protostella": f"nutrila fino a {ms.numero(m.limiti()['fusione'])} masse solari",
                     "sequenza": "brucia idrogeno",
                     "gigante": "l'idrogeno è finito: si gonfia",
                     "nana_bianca": f"esplode oltre {ms.numero(m.limiti()['chandrasekhar'])} masse solari",
                     "neutroni": f"collassa oltre {ms.numero(m.limiti()['neutroni'])} masse solari",
                     "buco_nero": "mangia tutto quello che ci cade dentro"}.get(m.fase, "")
        punti = t.create_text(w - mg, mg, text=f"{m.punti} punti", fill="#fbbf24", anchor="ne", font="FCGrande",
                              tags="hud")
        a = t.create_text(mg, mg, text=titolo, fill="#f3f4f6", anchor="nw", font="FCGrande", tags="hud")
        y = t.bbox(a)[3]
        if t.bbox(a)[2] > t.bbox(punti)[0] - riga:           # non ci stanno sulla stessa riga
            t.coords(punti, w - mg, y)
            y = t.bbox(punti)[3]
        fatti = sum(m.fatti.values())
        prossimo = next((testo for k, testo in gs.TRAGUARDI if not m.fatti[k]), "tutti fatti!")
        riga2 = f"{sotto} · traguardi {fatti}/{len(gs.TRAGUARDI)} · prossimo: {prossimo[:1].lower() + prossimo[1:]}"
        b = t.create_text(mg, y, text=riga2, fill="#cbd5e1", anchor="nw", font="FCPiccolo", width=w - 2 * mg,
                          tags="hud")
        y = t.bbox(b)[3] + int(0.2 * riga)
        if m.fase == "sequenza":
            larg = int(0.35 * w)
            alto = max(5, int(0.28 * riga))
            frazione = min(1.0, m.frazione)
            colore = "#22c55e" if frazione < 0.7 else ("#f59e0b" if frazione < 0.9 else "#ef4444")
            t.create_rectangle(mg, y, mg + larg, y + alto, outline="#6b7280", tags="hud")
            t.create_rectangle(mg, y, mg + larg * frazione, y + alto, fill=colore, outline="", tags="hud")
            t.create_text(mg + larg + 0.4 * riga, y + alto / 2, text=f"vita {ms.numero(100 * frazione, 2)} %",
                          fill="#cbd5e1", anchor="w", font="FCPiccolo", tags="hud")
        aiuto = ("nubi: trascinale nella stella · clic: " + {"pianeta": "pianeta", "compagna": "compagna",
                 "nube": "nube"}[self.strumento()] + " in orbita · trascina: lancia · destro: pianeta · rotella: zoom")
        c = t.create_text(mg, h - mg, text=aiuto, fill="#94a3b8", anchor="sw", font="FCPiccolo", width=w - 2 * mg,
                          tags="hud")
        # messaggio in basso, sopra l'aiuto
        adesso = time.perf_counter()
        if (self._messaggio is None or adesso > self._messaggio[2]) and self.messaggi:
            titolo_m, testo_m = self.messaggi.pop(0)
            self._messaggio = (titolo_m, testo_m, adesso + (2.5 if titolo_m.startswith("Traguardo") else 5.5))
        if self._messaggio is not None and adesso <= self._messaggio[2]:
            titolo_m, testo_m, _ = self._messaggio
            fondo = t.bbox(c)[1] - int(0.4 * riga)
            i2 = t.create_text(w / 2, fondo, text=testo_m, fill="#f9fafb", anchor="s", font="FCPiccolo",
                               width=int(0.9 * w - 2 * riga), justify="center", tags="hud")
            i1 = t.create_text(w / 2, t.bbox(i2)[1], text=titolo_m, fill="#fbbf24", anchor="s", font="FCGrande",
                               tags="hud")
            x0, y0, x1, _ = t.bbox(i1)
            x0b, _, x1b, y1b = t.bbox(i2)
            r = t.create_rectangle(min(x0, x0b) - 0.6 * riga, y0 - 0.3 * riga, max(x1, x1b) + 0.6 * riga,
                                   y1b + 0.3 * riga, fill="#111827", outline="#92400e", tags="hud")
            t.tag_lower(r, i2)                                   # sotto a tutti e due i testi

    # ------------------------------------------------------------------ mouse
    def strumento(self):
        return self.STRUMENTI.get(self.prog.t_strumento.get(), "pianeta")

    def _premi(self, e):
        self.tela.focus_set()
        x, y = self.mondo_da(e.x, e.y)
        c = self.mondo.corpo_in(x, y, 8 / self.z)
        if c is not None:
            self.presa = c
            c.tenuto = True
            self._presa_t = time.perf_counter()
            self._presa_xy = (x, y)
            self._vel_presa = [0.0, 0.0]
        else:
            self.fionda = (e.x, e.y)
            self._fionda_ora = (e.x, e.y)

    def _trascina(self, e):
        self.mouse = (e.x, e.y)
        if self.presa is not None:
            x, y = self.mondo_da(e.x, e.y)
            adesso = time.perf_counter()
            dt = max(1e-3, adesso - self._presa_t)
            vx, vy = (x - self._presa_xy[0]) / dt, (y - self._presa_xy[1]) / dt
            self._vel_presa = [0.5 * self._vel_presa[0] + 0.5 * vx, 0.5 * self._vel_presa[1] + 0.5 * vy]
            self.presa.x, self.presa.y = x, y
            self.presa.vx, self.presa.vy = 0.0, 0.0
            self.presa.scia.clear()
            self._presa_t, self._presa_xy = adesso, (x, y)
        elif self.fionda is not None:
            self._fionda_ora = (e.x, e.y)

    def _lascia(self, e):
        m = self.mondo
        if self.presa is not None:
            c = self.presa
            c.tenuto = False
            if time.perf_counter() - self._presa_t < 0.12:
                v = math.hypot(*self._vel_presa)
                k = min(1.0, 900 / max(v, 1e-6))
                c.vx, c.vy = self._vel_presa[0] * k, self._vel_presa[1] * k
            else:
                c.vx, c.vy = m.stella.vx, m.stella.vy
            c.angolo = None
            self.presa = None
            return
        if self.fionda is None:
            return
        x0, y0 = self.fionda
        self.fionda = None
        self.tela.delete("fionda")
        self.lancia(x0, y0, e.x - x0, e.y - y0)

    def velocita_lancio(self, x, y, dx, dy):
        """Velocità nel mondo per un lancio da (x, y) mondo con trascinamento (dx, dy) in pixel dello schermo."""
        m = self.mondo
        if math.hypot(dx, dy) < 6:
            if self.strumento() == "nube":
                return m.stella.vx, m.stella.vy
            return m.velocita_circolare(x, y)
        return m.stella.vx + 2.0 * dx / self.z, m.stella.vy + 2.0 * dy / self.z

    def lancia(self, sx, sy, dx, dy, strumento=None):
        m = self.mondo
        x, y = self.mondo_da(sx, sy)
        vx, vy = self.velocita_lancio(x, y, dx, dy)
        strumento = strumento or self.strumento()
        if strumento == "pianeta":
            c = m.aggiungi_pianeta(x, y, vx, vy)
        elif strumento == "compagna":
            c = m.aggiungi_compagna(x, y, vx, vy, self.MASSE_COMPAGNA.get(self.prog.t_compagna.get(), 0.5))
        else:
            c = m.aggiungi_nube(x, y, vx, vy)
        self.f.stato(f"Lanciato: {c.nome[:60].lower()}" if c else "")
        return c

    def _destro(self, e):
        return self.lancia(e.x, e.y, 0, 0, "pianeta")

    def _disegna_fionda(self):
        t = self.tela
        t.delete("fionda")
        if self.fionda is None:
            return
        x0, y0 = self.fionda
        x1, y1 = self._fionda_ora
        x, y = self.mondo_da(x0, y0)
        vx, vy = self.velocita_lancio(x, y, x1 - x0, y1 - y0)
        punti = []
        for px, py in self.mondo.traiettoria(x, y, vx, vy):
            punti.extend(self.schermo(px, py))
        if len(punti) >= 4:
            t.create_line(*punti, fill="#93c5fd", dash=(3, 5), tags="fionda")
        if math.hypot(x1 - x0, y1 - y0) >= 6:
            t.create_line(x0, y0, x1, y1, fill="#fbbf24", width=3, arrow="last", tags="fionda")
        r = max(4, 6 * self.z)
        t.create_oval(x0 - r, y0 - r, x0 + r, y0 + r, outline="#fbbf24", width=2, tags="fionda")

    def _rotella(self, e):
        su = getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0
        self.zoom = min(3.0, max(0.25, self.zoom * (1.15 if su else 1 / 1.15)))
        self.f.stato(f"Zoom {ms.numero(self.zoom)}×")
        return "break"

    def _passa(self, e):
        self.mouse = (e.x, e.y)

    def _esci(self, _e=None):
        self.mouse = (None, None)
        self.tela.delete("suggerimento")

    def _suggerimento(self):
        t = self.tela
        t.delete("suggerimento")
        sx, sy = self.mouse
        x, y = self.mondo_da(sx, sy)
        m = self.mondo
        c = m.corpo_in(x, y, 8 / self.z)
        if c is None and m.fase != "vuoto" and math.hypot(x - m.stella.x, y - m.stella.y) < m.stella.r + 6 / self.z:
            c = m.stella
        if c is None:
            return
        riga = self.f.altezza_riga()
        w = self._misura[0]
        a = "nw" if sx < 0.6 * w else "ne"
        dx = 0.8 * riga if a == "nw" else -0.8 * riga
        i = t.create_text(sx + dx, sy + 0.8 * riga, text=m.descrizione(c), fill="#111827", anchor=a, font="FCPiccolo",
                          justify="left", width=max(200, int(0.4 * w)), tags="suggerimento")
        x0, y0, x1, y1 = t.bbox(i)
        q = int(0.25 * riga)
        r = t.create_rectangle(x0 - q, y0 - q, x1 + q, y1 + q, fill="#fef3c7", outline="#92400e", tags="suggerimento")
        t.tag_lower(r, i)

    # ------------------------------------------------------------------ comandi
    def nuova_partita(self):
        self.mondo.nuova_partita()
        self.cam = [0.0, 0.0]
        self.presa = None
        self.fionda = None
        self._ultimo_sync = None
        self.messaggi.append(("Nuova partita", "Una piccola nube di gas si contrae. Trascina le nubi rosa dentro di "
                                               "lei per farla crescere e accendere la fusione."))
        self.verso_cursori()

    def pioggia(self):
        for _ in range(5):
            self.mondo.aggiungi_nube()


class Programma:
    def __init__(self, autotest=False, scala=None):
        import finestra_comune as fc
        from tkinter import ttk
        import tkinter as tk
        self.fc, self.tk, self.ttk = fc, tk, ttk
        self.autotest = autotest
        f = self.f = fc.Finestra("FabbricaStelle", f"{NOME} {VERSIONE} – gioca con la massa e la gravità",
                                 programma="fabbrica_stelle", icona="fabbrica_stelle.png", versione=VERSIONE,
                                 impostazioni_base=BASE, autotest=autotest, scala=scala)
        self.imp = f.impostazioni
        self.stella = None
        self.disegni = 0
        self.errori = []
        f.stile.configure("Valore.TLabel", font="FCGrande", foreground="#1d4ed8")
        f.stile.configure("Nome.TLabel", font="FCTitolo")
        f.stile.configure("Grandezza.TLabel", font="FCGrande")
        f.al_cambio_scala(self._stile_cursori)
        self._stile_cursori(f.scala)
        self._costruisci()
        f.alla_chiusura(self._ricorda)
        f.radice.after(150, self.aggiorna)

    def _stile_cursori(self, _scala):
        r = self.f.altezza_riga()
        self.f.stile.configure("Horizontal.TScale", arrowsize=max(14, round(r * 0.8)),
                               sliderlength=max(20, round(r * 1.3)))

    # ------------------------------------------------------------------ finestra
    def _costruisci(self):
        fc, ttk, tk, f = self.fc, self.ttk, self.tk, self.f
        pannello = fc.PannelloDiviso(f.corpo)
        pannello.pack(fill="both", expand=True)
        col = self.colonna = fc.ColonnaScorrevole(pannello)
        destra = ttk.Frame(pannello)
        pannello.metti(col, destra)
        i = col.interno
        intro = fc.Etichetta(i, "Nel gioco nutri la stella con le nubi di gas e costruisci il suo sistema; con i "
                                "cursori cambi la massa, la forza della gravità e quanto la stella è gonfia o "
                                "schiacciata.", style="Piccolo.TLabel")
        col.aggiungi(intro)
        f.nascondi_da_scala(intro)
        # il gioco
        gioco = ttk.LabelFrame(i, text="Gioco", padding=(8, 4, 8, 8))
        gioco.columnconfigure(0, weight=1)
        strumento = self.imp.get("strumento") if self.imp.get("strumento") in Gioco.STRUMENTI else "Un pianeta"
        self.t_strumento = fc.RigaTendina(gioco, "Il clic nel vuoto lancia", list(Gioco.STRUMENTI),
                                          tk.StringVar(f.radice, value=strumento), larga=True)
        self.t_strumento.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        compagna = self.imp.get("compagna") if self.imp.get("compagna") in Gioco.MASSE_COMPAGNA else "0,5 masse solari"
        self.t_compagna = fc.RigaTendina(gioco, "Massa della stella compagna", list(Gioco.MASSE_COMPAGNA),
                                         tk.StringVar(f.radice, value=compagna), larga=True)
        self.t_compagna.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        fila_gioco = fc.RigaACapo(gioco)
        self.b_nuova = fila_gioco.pulsante("Nuova partita", lambda: self.gioco.nuova_partita(), grande=True)
        fila_gioco.pulsante("Pioggia di nubi", lambda: self.gioco.pioggia())
        fila_gioco.grid(row=2, column=0, sticky="ew")
        col.aggiungi(gioco)
        nomi = [n for n, _, _ in ms.ESEMPI] + [PERSONALIZZATA, STELLA_DEL_GIOCO]
        iniziale = self.imp.get("esempio") if self.imp.get("esempio") in nomi else PERSONALIZZATA
        self.t_esempio = col.aggiungi(fc.RigaTendina(i, "Stella d'esempio", nomi, tk.StringVar(f.radice, value=iniziale),
                                                     larga=True, comando=self.scegli_esempio))
        self.c_massa = RigaCursore(fc, ttk, tk, i, "Massa", ms.LOG_M[0], ms.LOG_M[1],
                                   float(self.imp.get("log_m", 0.0)), 0.05, lambda v: self._mosso())
        col.aggiungi(self.c_massa.cornice)
        self.c_g = RigaCursore(fc, ttk, tk, i, "Gravità dell'universo (costante G)", ms.LOG_G[0], ms.LOG_G[1],
                               float(self.imp.get("log_g", 0.0)), 0.05, lambda v: self._mosso())
        col.aggiungi(self.c_g.cornice)
        self.c_delta = RigaCursore(fc, ttk, tk, i, "Gravità in superficie: a sinistra la stella si gonfia, "
                                                   "a destra la schiacci", ms.DELTA[0], ms.DELTA[1],
                                   float(self.imp.get("delta", 0.0)), 0.25, lambda v: self._mosso())
        col.aggiungi(self.c_delta.cornice)
        col.aggiungi(fc.Etichetta(i, "Porta la stella in uno stato:"), pady=(4, 2))
        fila = self.fila_stati = fc.RigaACapo(i)
        self.b_stati = {}
        for chiave, testo in STATI:
            self.b_stati[chiave] = fila.pulsante(testo, lambda k=chiave: self.porta(k))
        col.aggiungi(fila)
        vel = self.imp.get("velocita") if self.imp.get("velocita") in VELOCITA else "Normale"
        self.t_velocita = col.aggiungi(fc.RigaTendina(i, "Velocità (animazione e gioco)", list(VELOCITA),
                                                      tk.StringVar(f.radice, value=vel),
                                                      comando=lambda v: self.animazione._programma()))
        # nella colonna e non nella barra in basso: al 200 % la barra più alta copriva i pulsanti del grafico
        aiuto = fc.Etichetta(i, "Nella scheda «Animazione», con il mouse sulla stella: trascina per farla girare e inclinarla (lanciala e "
                                "continua a girare), rotella per schiacciarla o gonfiarla (con Ctrl la massa, con "
                                "Maiusc la G), doppio clic per raddrizzarla; fermati sopra per leggere "
                                "temperatura e velocità di quel punto.", style="Piccolo.TLabel")
        col.aggiungi(aiuto)
        fila_anim = fc.RigaACapo(i)
        self.b_ferma = fila_anim.pulsante("Ferma", self.ferma_riparti)
        fila_anim.pulsante("Salva il fotogramma…", self.salva_fotogramma)
        col.aggiungi(fila_anim)
        col.aggiungi(ttk.Separator(i, orient="horizontal"), pady=(4, 8))
        self.l_nome = col.aggiungi(fc.Etichetta(i, "", style="Nome.TLabel"), pady=(0, 2))
        self.l_classe = col.aggiungi(fc.Etichetta(i, ""), pady=(0, 4))
        self.l_descr = col.aggiungi(fc.Etichetta(i, ""))
        self.avviso = col.aggiungi(fc.Suggerimento(i))
        col.aggiungi(f.tendina_scala(i), pady=(8, 8))
        # schede
        sc = self.schede = fc.Schede(destra)
        sc.pack(fill="both", expand=True)
        self.gioco = Gioco(self, sc.aggiungi("Gioco"))
        self.animazione = Animazione(self, sc.aggiungi("Animazione"))
        self.g_stella = fc.Grafico(sc.aggiungi("Scheda"), nome_file="stella")
        self.g_stella.pack(fill="both", expand=True)
        # numeri: griglia di etichette che vanno a capo (una Tabella con 3 colonne al 150 % non ci stava in larghezza)
        self.pagina_numeri = fc.ColonnaScorrevole(sc.aggiungi("Numeri"), caratteri=0)
        self.pagina_numeri.pack(fill="both", expand=True)
        dentro = self.pagina_numeri.interno
        dentro.columnconfigure(0, weight=2, uniform="numeri")
        dentro.columnconfigure(1, weight=3, uniform="numeri")
        self.righe_numeri = []
        Minima = etichetta_minima(fc)
        for k in range(len(ms.righe_numeri(ms.calcola(1.0)))):
            a = Minima(dentro, "", style="Grandezza.TLabel")
            b = Minima(dentro, "", )
            c = Minima(dentro, "", style="Piccolo.TLabel")
            a.grid(row=2 * k, column=0, rowspan=2, sticky="new", padx=(0, 12), pady=(6, 0))
            b.grid(row=2 * k, column=1, sticky="ew", pady=(6, 0))
            c.grid(row=2 * k + 1, column=1, sticky="ew")
            self.righe_numeri.append((a, b, c))
        # note in un tk.Text (va a capo da solo e non chiede altezze enormi quando la scheda è nascosta)
        pagina = sc.aggiungi("Come funziona", padding=8)
        pagina.columnconfigure(0, weight=1)
        pagina.rowconfigure(0, weight=1)
        sfondo = f.stile.lookup("TFrame", "background") or None
        self.testo_note = tk.Text(pagina, wrap="word", font="TkDefaultFont", width=1, height=1, relief="flat",
                                  borderwidth=0, highlightthickness=0, padx=10, pady=6, background=sfondo)
        barra = ttk.Scrollbar(pagina, orient="vertical", command=self.testo_note.yview)
        self.testo_note.configure(yscrollcommand=barra.set)
        self.testo_note.grid(row=0, column=0, sticky="nsew")
        barra.grid(row=0, column=1, sticky="ns")
        self.testo_note.tag_configure("titolo", font="FCTitolo", spacing1=12, spacing3=4)
        self.testo_note.tag_configure("testo", spacing3=6)
        for titolo, testo in ms.NOTE_IT:
            self.testo_note.insert("end", titolo + "\n", "titolo")
            self.testo_note.insert("end", testo + "\n", "testo")
        self.testo_note.configure(state="disabled")
        # barra in basso
        f.barra.pulsante("Torna al Sole", self.torna_al_sole, grande=True)
        f.barra.pulsante("Esci", f.chiudi)

    # ------------------------------------------------------------------ manopole
    def valori(self):
        return 10 ** self.c_massa.get(), 10 ** self.c_g.get(), self.c_delta.get()

    def _mosso(self):
        self.t_esempio.set(PERSONALIZZATA)
        self.aggiorna()
        if self.gioco.attivo():
            self.gioco.da_cursori()

    def imposta(self, m, g, delta):
        self.c_massa.set(math.log10(m))
        self.c_g.set(math.log10(g))
        self.c_delta.set(delta)
        self.aggiorna()

    def scegli_esempio(self, nome):
        if nome in (PERSONALIZZATA, STELLA_DEL_GIOCO):
            return
        g = 10 ** self.c_g.get()
        m, d = ms.esempio(nome, g)
        self.imposta(m, g, d)
        self.t_esempio.set(nome)
        if self.gioco.attivo():
            self.gioco.da_cursori()
        self.f.stato(f"{nome}" + ("" if abs(g - 1) < 1e-9 else f" in un universo con G = {ms.numero(g)} × G vera"))

    def porta(self, stato):
        m, g, _ = self.valori()
        self.c_delta.set(ms.delta_per(stato, m, g))
        self.t_esempio.set(PERSONALIZZATA)
        self.aggiorna()
        scelto = dict(STATI)[stato].lower()
        self.f.stato(f"Stato scelto: {scelto}" + ("" if self.stella["nome"].lower().startswith(scelto[:6])
                                                   else f" → diventa: {self.stella['nome'].lower()}"))

    def torna_al_sole(self):
        self.imposta(1.0, 1.0, 0.0)
        self.t_esempio.set("Sole")
        self.f.stato("Di nuovo il Sole, nel nostro universo")

    def ferma_riparti(self):
        a = self.animazione
        a.ferma = not a.ferma
        self.b_ferma.configure(text="Riparti" if a.ferma else "Ferma")

    def salva_fotogramma(self):
        if not self.animazione.pronta:
            self.f.messaggio("Fotogramma", "Apri la scheda «Animazione» per vedere la stella, poi salva.")
            return
        nome = "star_" + self.stella["nome"].lower().replace(" ", "_").replace("-", "_") + ".png"
        p = self.f.salva_file("Salva il fotogramma", nome, [("Immagine PNG", "*.png")])
        if not p:
            return
        try:
            self.animazione.immagine().save(p)
            self.f.stato(f"Fotogramma salvato: {Path(p).name}")
        except Exception as e:
            self.f.errore("Fotogramma non salvato", f"{type(e).__name__}: {e}")

    def _ricorda(self):
        self.imp.update(log_m=self.c_massa.get(), log_g=self.c_g.get(), delta=self.c_delta.get(),
                        esempio=self.t_esempio.get(), velocita=self.t_velocita.get(),
                        strumento=self.t_strumento.get(), compagna=self.t_compagna.get())
        self.imp.salva()

    # ------------------------------------------------------------------ calcolo e disegno
    def aggiorna(self):
        try:
            m, g, d = self.valori()
            s = self.stella = ms.calcola(m, g, d)
        except Exception:
            testo = traceback.format_exc()
            self.errori.append(testo)
            self.f.stato("Errore nel calcolo (dettagli nel terminale)")
            print(testo, file=sys.stderr)
            return
        self.c_massa.valore.configure(text=f"{ms.numero(m)} masse solari")
        self.c_g.valore.configure(text=("G vera" if abs(g - 1) < 1e-3 else f"{ms.numero(g)} × G vera")
                                  + f"  ({ms.numero(ms.G0 * g)} m³/kg s²)")
        stato = "stato naturale" if abs(d) < 0.01 else ("gonfiata" if d < 0 else "schiacciata")
        self.c_delta.valore.configure(text=f"log g = {ms.numero(s['log_g'])}  ·  raggio {ms.raggio_testo(s['r'])}"
                                           f"  ({stato})")
        self.l_nome.configure(text=s["nome"])
        self.l_classe.configure(text=f"Classe spettrale {s['classe']} · {ms.numero(s['t'])} K · "
                                     f"{ms.numero(s['l'])} volte la luce del Sole")
        self.l_descr.configure(text=s["descrizione"])
        self.avviso.mostra(s["avviso"])
        for (a, b, c), (grandezza, valore, confronto) in zip(self.righe_numeri, ms.righe_numeri(s)):
            a.configure(text=grandezza)
            b.configure(text=valore)
            c.configure(text=confronto)
        self.g_stella.nome_file = "star_" + s["nome"].lower().replace(" ", "_").replace("-", "_")

        def disegna(fig, s=s):
            self.disegni += 1
            ms.disegna_stella(fig, s)
        self.g_stella.disegna(disegna)
        self.animazione.imposta(s)

    def avvia(self):
        self.f.avvia()


# =========================================================================== autotest
def autotest(scala=None):
    print(f"=== AUTOTEST {NOME} {VERSIONE} – {time.strftime('%d/%m/%Y %H:%M:%S')}")
    import numpy as np
    import matplotlib
    print(f"Python {sys.version.split()[0]}, numpy {np.__version__}, matplotlib {matplotlib.__version__}")
    esiti = []
    print("--- 1. Calcoli")
    ok, n = ms.autotest_motore()
    esiti.append(("calcoli", ok == n, f"{ok}/{n}"))
    print("--- 1c. Gioco (senza finestra)")
    ok, n = gs.autotest_gioco()
    esiti.append(("logica del gioco", ok == n, f"{ok}/{n}"))
    print("--- 1b. Animazione (senza finestra)")
    ok, n = an.autotest_animazione()
    esiti.append(("animazione", ok == n, f"{ok}/{n}"))
    print("--- 2. Finestra")
    p = Programma(autotest=True, scala=scala)
    import finestra_comune as fc
    r = p.f.radice
    r.deiconify()
    fc.aspetta(r, 1.0)
    esiti.append(("prima stella pronta (quella del gioco)", p.stella is not None and p.stella["m"] > 0,
                  p.stella["nome"] if p.stella else "nessuna"))
    p.schede.select(p.schede.tabs()[1])
    fc.aspetta(r, 1.0)
    prima = p.animazione.fotogrammi
    fc.aspetta(r, 1.5)
    fatti = p.animazione.fotogrammi - prima
    esiti.append(("la stella gira (fotogrammi in 1,5 s)", fatti >= 10,
                  f"{fatti} fotogrammi, ultimo {p.animazione.ms_ultimo:.0f} ms"))
    tempi_anim = {}
    attesi = {"Sole": "Nana gialla", "Sirio B (nana bianca)": "Nana bianca", "Pulsar del Granchio": "Stella di neutroni",
              "Cygnus X-1 (buco nero)": "Buco nero", "Betelgeuse (supergiante rossa)": "Supergiante rossa",
              "Luhman 16 A (nana bruna)": "Nana bruna", "Proxima Centauri (nana rossa)": "Nana rossa"}
    for nome, _, _ in ms.ESEMPI:
        p.t_esempio.set(nome)
        p.scegli_esempio(nome)
        prima = p.disegni
        fc.aspetta(r, 0.35)
        prima_a = p.animazione.fotogrammi
        fc.aspetta(r, 0.5)
        tempi_anim[nome] = p.animazione.ms_ultimo
        buono = p.animazione.fotogrammi > prima_a and p.stella is not None
        if nome in attesi:
            buono = buono and p.stella["nome"] == attesi[nome]
        esiti.append((f"esempio «{nome}»", buono, f"{p.stella['nome']}, {p.stella['classe']}"))
    lento = max(tempi_anim, key=tempi_anim.get)
    print("  ms per fotogramma: " + ", ".join(f"{k.split(' (')[0]} {v:.0f}" for k, v in tempi_anim.items()))
    esiti.append(("fotogramma più lento < 80 ms", tempi_anim[lento] < 80, f"{lento}: {tempi_anim[lento]:.0f} ms"))
    # la scheda statica si disegna quando si apre
    p.schede.select(p.schede.tabs()[2])
    prima = p.disegni
    fc.aspetta(r, 0.8)
    esiti.append(("scheda statica disegnata", p.disegni > prima, ""))
    p.schede.select(p.schede.tabs()[1])
    # pausa e ripartenza
    p.ferma_riparti()
    fc.aspetta(r, 0.3)
    prima = p.animazione.fotogrammi
    fc.aspetta(r, 0.6)
    fermi = p.animazione.fotogrammi == prima
    p.ferma_riparti()
    fc.aspetta(r, 0.6)
    esiti.append(("pulsanti Ferma e Riparti", fermi and p.animazione.fotogrammi > prima, ""))
    # mouse: trascinare, lanciare, inclinare, rotella, passare sopra, doppio clic
    a = p.animazione
    tela = a.tela
    cx, cy = a.scena.centro()
    cy += a.y0
    R = a.scena.raggio()
    fase0, incl0 = a.fase, a.inclinazione
    tela.event_generate("<ButtonPress-1>", x=int(cx), y=int(cy))
    for k in range(1, 9):
        tela.event_generate("<B1-Motion>", x=int(cx + k * 0.08 * R), y=int(cy + k * 0.04 * R))
        r.update()
    tela.event_generate("<ButtonRelease-1>", x=int(cx + 0.64 * R), y=int(cy + 0.32 * R))
    fc.aspetta(r, 0.3)
    esiti.append(("trascinare fa girare e inclina la stella",
                  abs(((a.fase - fase0 + 0.5) % 1) - 0.5) > 0.01 and a.inclinazione > incl0 + 0.1,
                  f"inclinazione {math.degrees(a.inclinazione):.0f}°, spinta {a.spinta:+.2f} giri/s"))
    tela.event_generate("<Motion>", x=int(cx), y=int(cy))
    r.update()
    testi = [str(tela.itemcget(i, "text")) for i in tela.find_withtag("suggerimento") if tela.type(i) == "text"]
    esiti.append(("passando sopra si legge temperatura e velocità", any("K" in x for x in testi),
                  testi[0].replace("\n", " / ") if testi else "niente"))
    a._raddrizza()                     # (event_generate non accetta «Double»)
    r.update()
    esiti.append(("doppio clic raddrizza l'asse", abs(a.inclinazione - an.INCLINAZIONE_ASSE) < 1e-9, ""))
    d0 = p.c_delta.get()
    tela.event_generate("<Button-4>", x=int(cx), y=int(cy))
    r.update()
    d1 = p.c_delta.get()
    tela.event_generate("<Button-5>", x=int(cx), y=int(cy))
    tela.event_generate("<Button-5>", x=int(cx), y=int(cy))
    r.update()
    esiti.append(("rotella: schiaccia e gonfia", d1 > d0 and p.c_delta.get() < d0, f"{d0:+.2f} → {d1:+.2f} → {p.c_delta.get():+.2f}"))
    m0 = p.c_massa.get()
    tela.event_generate("<Button-4>", x=int(cx), y=int(cy), state=0x0004)
    r.update()
    esiti.append(("Ctrl + rotella cambia la massa", p.c_massa.get() > m0, ms.numero(10 ** p.c_massa.get())))
    tela.event_generate("<Leave>")
    for nome in ("Cygnus X-1 (buco nero)", "Pulsar del Granchio"):
        p.t_esempio.set(nome)
        p.scegli_esempio(nome)
        fc.aspetta(r, 0.6)
        cx, cy = a.scena.centro()
        cy += a.y0
        dx = 2.4 * a.scena.raggio() if "buco" in nome else 0
        tela.event_generate("<ButtonPress-1>", x=int(cx + dx), y=int(cy))
        tela.event_generate("<B1-Motion>", x=int(cx + dx), y=int(cy - 0.5 * a.scena.raggio()))
        tela.event_generate("<ButtonRelease-1>", x=int(cx + dx), y=int(cy))
        tela.event_generate("<Motion>", x=int(cx + dx), y=int(cy))
        r.update()
        testi = [str(tela.itemcget(i, "text")) for i in tela.find_withtag("suggerimento") if tela.type(i) == "text"]
        esiti.append((f"mouse su «{nome}»", not p.errori and bool(testi),
                      testi[0].replace("\n", " / ")[:90] if testi else "niente"))
        a._raddrizza()
        tela.event_generate("<Leave>")
    p.torna_al_sole()
    fc.aspetta(r, 0.4)
    for v in VELOCITA:
        p.t_velocita.set(v)
        p.animazione._programma()
        fc.aspetta(r, 0.2)
    p.t_velocita.set("Normale")
    import tempfile
    cartella = Path(tempfile.mkdtemp(prefix="fabbrica_stelle_autotest_"))
    p.animazione.immagine().save(cartella / "fotogramma.png")
    esiti.append(("fotogramma salvato (PNG)", (cartella / "fotogramma.png").stat().st_size > 10000,
                  f"{(cartella / 'fotogramma.png').stat().st_size // 1024} kB"))
    p.torna_al_sole()
    for chiave, testo in STATI:
        p.b_stati[chiave].invoke()
        fc.aspetta(r, 0.3)
        atteso = {"naturale": "Nana gialla", "gigante": "Gigante", "nana_bianca": "Nana bianca",
                  "neutroni": "Stella di neutroni", "buco_nero": "Buco nero"}[chiave]
        esiti.append((f"pulsante «{testo}»", p.stella["nome"].startswith(atteso), p.stella["nome"]))
    p.torna_al_sole()
    # G più forte: il Sole diventa più caldo e consuma l'idrogeno 16 volte più in fretta
    p.c_g.set(math.log10(2.0), avvisa=True)
    fc.aspetta(r, 0.3)
    esiti.append(("G doppia: vita 16 volte più corta", abs(p.stella["vita_anni"] - 1e10 / 16) < 1e4,
                  ms.durata(p.stella["vita_anni"])))
    esiti.append(("cursore → «Stella fatta da te»", p.t_esempio.get() == PERSONALIZZATA, p.t_esempio.get()))
    # i bottoni − e + e i cursori agli estremi
    for c in (p.c_massa, p.c_g, p.c_delta):
        for v in (c.minimo, c.massimo):
            c.set(v, avvisa=True)
            fc.aspetta(r, 0.05)
        c.piu.invoke()
        c.meno.invoke()
    fc.aspetta(r, 0.4)
    esiti.append(("cursori agli estremi senza errori", not p.errori, f"{len(p.errori)} errori"))
    # tutti gli stati per una griglia di masse e G (nessuna eccezione)
    for lm in np.linspace(ms.LOG_M[0], ms.LOG_M[1], 6):
        for lg in (ms.LOG_G[0], 0.0, ms.LOG_G[1]):
            p.c_massa.set(lm)
            p.c_g.set(lg)
            for chiave, _ in STATI:
                p.porta(chiave)
    fc.aspetta(r, 0.4)
    esiti.append(("6 masse × 3 G × 5 stati senza errori", not p.errori, f"{len(p.errori)} errori"))
    pieni = sum(1 for a, b, c in p.righe_numeri if str(a.cget("text")) and str(b.cget("text")))
    esiti.append(("pagina dei numeri piena", pieni == len(ms.righe_numeri(p.stella)), f"{pieni} righe"))
    p.torna_al_sole()
    fc.aspetta(r, 0.4)
    print("--- 2b. Gioco")
    esiti.extend(autotest_finestra_gioco(p, r, fc))
    print("--- 3. Controllo della finestra (libreria comune)")
    controlli, problemi = fc.controlla_finestra(p.f)
    esiti.append(("finestra", not problemi, f"{controlli} controlli, {len(problemi)} problemi"))
    esiti.append(("nessun errore nella finestra", not p.errori, "; ".join(p.errori)[:300]))
    print("--- RIASSUNTO")
    for nome, ok, nota in esiti:
        print(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {nota}" if nota else ""))
    tutti_ok = all(e[1] for e in esiti)
    print(f"{sum(e[1] for e in esiti)}/{len(esiti)} – " + ("AUTOTEST SUPERATO" if tutti_ok else "AUTOTEST NON SUPERATO"))
    try:
        p.f.chiudi()
    except Exception:
        pass
    return 0 if tutti_ok else 1


def autotest_finestra_gioco(p, r, fc):
    """Il gioco giocato dal mouse: nube trascinata nella stella, pianeti lanciati, zoom, vita fino ai resti."""
    esiti = []
    p.schede.select(p.schede.tabs()[0])
    g = p.gioco
    t = g.tela
    g.nuova_partita()
    fc.aspetta(r, 1.0)
    m = g.mondo
    prima = g.fotogrammi
    fc.aspetta(r, 1.0)
    esiti.append(("il gioco gira (fotogrammi in 1 s)", g.fotogrammi - prima >= 8,
                  f"{g.fotogrammi - prima} fotogrammi, ultimo {g.ms_ultimo:.0f} ms"))
    # una nube trascinata con il mouse dentro la stella
    m.prossima_nube = 1e9
    nube = m.aggiungi_nube(m.stella.x + 250, m.stella.y - 150, 0, 0, 0.2)
    fc.aspetta(r, 0.2)
    massa0 = m.stella.m
    sx, sy = g.schermo(nube.x, nube.y)
    tx, ty = g.schermo(m.stella.x, m.stella.y)
    t.event_generate("<ButtonPress-1>", x=int(sx), y=int(sy))
    for k in range(1, 9):
        t.event_generate("<B1-Motion>", x=int(sx + (tx - sx) * k / 8), y=int(sy + (ty - sy) * k / 8))
        fc.aspetta(r, 0.03)
    t.event_generate("<ButtonRelease-1>", x=int(tx), y=int(ty))
    fc.aspetta(r, 0.6)
    esiti.append(("nube trascinata nella stella: la stella cresce e si accende",
                  m.stella.m > massa0 + 0.15 and m.fase == "sequenza", f"{ms.numero(massa0)} → {ms.numero(m.stella.m)}"))
    # i cursori seguono la stella del gioco
    fc.aspetta(r, 0.5)
    esiti.append(("i cursori seguono la stella del gioco", abs(10 ** p.c_massa.get() - m.stella.m) / m.stella.m < 0.02
                  and p.t_esempio.get() == STELLA_DEL_GIOCO, ms.numero(10 ** p.c_massa.get())))
    # clic nel vuoto: pianeta in orbita circolare; trascinamento: lancio; tasto destro
    m.nutri(0.75)
    n0 = sum(1 for c in m.corpi if c.tipo == "pianeta")
    for d in (120, 200):
        x, y = g.schermo(m.stella.x + d, m.stella.y)
        t.event_generate("<ButtonPress-1>", x=int(x), y=int(y))
        t.event_generate("<ButtonRelease-1>", x=int(x), y=int(y))
    x, y = g.schermo(m.stella.x - 250, m.stella.y)
    t.event_generate("<ButtonPress-1>", x=int(x), y=int(y))
    t.event_generate("<B1-Motion>", x=int(x), y=int(y + 60))
    fc.aspetta(r, 0.2)
    fionda = bool(t.find_withtag("fionda"))
    t.event_generate("<ButtonRelease-1>", x=int(x), y=int(y + 60))
    x, y = g.schermo(m.stella.x, m.stella.y - 160)
    t.event_generate("<ButtonPress-3>", x=int(x), y=int(y))
    fc.aspetta(r, 0.3)
    n1 = sum(1 for c in m.corpi if c.tipo == "pianeta" and c.vivo)
    esiti.append(("clic, fionda (con orbita prevista) e tasto destro lanciano 4 pianeti", n1 - n0 == 4 and fionda,
                  f"{n1 - n0} pianeti"))
    p.t_strumento.set("Una stella compagna")
    x, y = g.schermo(m.stella.x + 560, m.stella.y)
    t.event_generate("<ButtonPress-1>", x=int(x), y=int(y))
    t.event_generate("<ButtonRelease-1>", x=int(x), y=int(y))
    p.t_strumento.set("Un pianeta")
    fc.aspetta(r, 0.3)
    esiti.append(("stella compagna lanciata", any(c.tipo == "compagna" for c in m.corpi), ""))
    # il passaggio del mouse descrive i corpi
    p.animazione.ferma = True                   # gioco fermo: il pianeta resta sotto il mouse
    fc.aspetta(r, 0.2)
    pianeta = next(c for c in m.corpi if c.tipo == "pianeta" and c.vivo)
    x, y = g.schermo(pianeta.x, pianeta.y)
    t.event_generate("<Motion>", x=int(x), y=int(y))
    fc.aspetta(r, 0.4)
    p.animazione.ferma = False
    testi = [str(t.itemcget(i, "text")) for i in t.find_withtag("suggerimento") if t.type(i) == "text"]
    esiti.append(("il mouse sopra un pianeta lo descrive", any("giri" in x for x in testi),
                  testi[0].replace("\n", " / ") if testi else "niente"))
    t.event_generate("<Leave>")
    # rotella: zoom
    z0 = g.zoom
    t.event_generate("<Button-5>", x=10, y=10)
    t.event_generate("<Button-5>", x=10, y=10)
    esiti.append(("rotella: zoom", g.zoom < z0, f"{z0:.2f} → {g.zoom:.2f}"))
    # i pianeti girano: 3 giri in tempo veloce
    p.t_velocita.set("Veloce")
    giri = 0.0
    for _ in range(20):                       # i pianeti possono anche scontrarsi: conta il migliore visto
        fc.aspetta(r, 0.25)
        giri = max([giri] + [c.giri for c in m.corpi if c.tipo == "pianeta" and c.vivo])
    esiti.append(("i pianeti girano attorno alla stella", giri >= 1.0, f"fino a {giri:.1f} giri"))
    # fine della vita: gigante e nana bianca, poi supernova Ia nutrendola
    m.frazione = 0.999
    tempi = []
    for _ in range(200):
        fc.aspetta(r, 0.05)
        tempi.append(g.ms_ultimo)
        if m.fase == "nana_bianca":
            break
    esiti.append(("gigante → nebulosa → nana bianca (disegnata)", m.fase == "nana_bianca" and not p.errori,
                  f"fotogramma più lento {max(tempi):.0f} ms"))
    fc.aspetta(r, 0.5)
    esiti.append(("cursori: la nana bianca anche nei numeri", p.stella["tipo"] == "nana_bianca", p.stella["nome"]))
    m.nutri(1.0)
    fc.aspetta(r, 0.6)
    esiti.append(("nana bianca nutrita → supernova Ia", m.fatti["ia"] and m.fase == "vuoto", ""))
    # massa dal cursore: 15 masse solari, supernova, stella di neutroni, buco nero
    fc.aspetta(r, 2.5)
    m.attesa_rinascita = 0
    fc.aspetta(r, 0.3)
    p.c_massa.set(math.log10(15.0), avvisa=True)
    fc.aspetta(r, 0.4)
    esiti.append(("cursore della massa → stella del gioco", abs(m.stella.m - 15) < 0.1 and m.fase == "sequenza",
                  f"{ms.numero(m.stella.m)}, {m.fase}"))
    m.frazione = 0.999
    for _ in range(200):
        fc.aspetta(r, 0.05)
        if m.fase == "neutroni":
            break
    fc.aspetta(r, 0.5)
    esiti.append(("supernova → stella di neutroni (disegnata)", m.fase == "neutroni" and not p.errori, ""))
    m.nutri(1.5)
    fc.aspetta(r, 0.8)
    esiti.append(("stella di neutroni nutrita → buco nero (disegnato)", m.fase == "buco_nero" and not p.errori,
                  f"{len(m.particelle)} particelle, {g.ms_ultimo:.0f} ms"))
    p.t_velocita.set("Normale")
    g.nuova_partita()
    fc.aspetta(r, 0.5)
    esiti.append(("nuova partita", m.fase == "protostella" and m.punti > 0, f"{m.punti} punti, "
                  f"{sum(m.fatti.values())} traguardi"))
    for nome, ok, nota in esiti:
        print(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {nota}" if nota else ""))
    return esiti


def main():
    ap = argparse.ArgumentParser(description=f"{NOME} {VERSIONE} – © 2026 Edoardo Battistel")
    ap.add_argument("--autotest", action="store_true")
    ap.add_argument("--scala", type=int, choices=(100, 125, 150, 175, 200))
    args = ap.parse_args()
    scala = args.scala / 100 if args.scala else None
    if args.autotest:
        try:
            return autotest(scala)
        except Exception:
            traceback.print_exc()
            print("AUTOTEST NON SUPERATO (eccezione)")
            return 1
    Programma(scala=scala).avvia()
    return 0


if __name__ == "__main__":
    sys.exit(main())
