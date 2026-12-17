#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fabbrica di stelle 1.2 – gioca con la massa e la gravità e guarda (e tocca) la stella che nasce e gira
© 2026 Edoardo Battistel · licenza BSD-3

Finestra costruita con la libreria comune finestra_comune.py 1.1; la fisica è in motore_stelle.py,
l'animazione (stella che ruota, pulsar, disco del buco nero) in animazione_stelle.py.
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

VERSIONE = ms.VERSIONE
NOME = "Fabbrica di stelle"
PERSONALIZZATA = "Stella fatta da te"
BASE = dict(log_m=0.0, log_g=0.0, delta=0.0, esempio="Sole", velocita="Normale")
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
        intro = fc.Etichetta(i, "Muovi i cursori e guarda che stella nasce: la massa, la forza della gravità in "
                                "tutto l'universo e quanto la stella è gonfia o schiacciata.", style="Piccolo.TLabel")
        col.aggiungi(intro)
        f.nascondi_da_scala(intro)
        nomi = [n for n, _, _ in ms.ESEMPI] + [PERSONALIZZATA]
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
        self.t_velocita = col.aggiungi(fc.RigaTendina(i, "Velocità dell'animazione", list(VELOCITA),
                                                      tk.StringVar(f.radice, value=vel),
                                                      comando=lambda v: self.animazione._programma()))
        # nella colonna e non nella barra in basso: al 200 % la barra più alta copriva i pulsanti del grafico
        aiuto = fc.Etichetta(i, "Con il mouse sulla stella: trascina per farla girare e inclinarla (lanciala e "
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

    def imposta(self, m, g, delta):
        self.c_massa.set(math.log10(m))
        self.c_g.set(math.log10(g))
        self.c_delta.set(delta)
        self.aggiorna()

    def scegli_esempio(self, nome):
        if nome == PERSONALIZZATA:
            return
        g = 10 ** self.c_g.get()
        m, d = ms.esempio(nome, g)
        self.imposta(m, g, d)
        self.t_esempio.set(nome)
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
                        esempio=self.t_esempio.get(), velocita=self.t_velocita.get())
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
    print("--- 1b. Animazione (senza finestra)")
    ok, n = an.autotest_animazione()
    esiti.append(("animazione", ok == n, f"{ok}/{n}"))
    print("--- 2. Finestra")
    p = Programma(autotest=True, scala=scala)
    import finestra_comune as fc
    r = p.f.radice
    r.deiconify()
    fc.aspetta(r, 1.0)
    esiti.append(("prima stella animata", p.animazione.pronta and p.stella["nome"] == "Nana gialla",
                  p.stella["nome"] if p.stella else "nessuna"))
    p.schede.select(p.schede.tabs()[0])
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
    p.schede.select(p.schede.tabs()[1])
    prima = p.disegni
    fc.aspetta(r, 0.8)
    esiti.append(("scheda statica disegnata", p.disegni > prima, ""))
    p.schede.select(p.schede.tabs()[0])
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
