#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fabbrica di stelle 1.0 – gioca con la massa e la gravità e guarda che stella nasce
© 2026 Edoardo Battistel · licenza BSD-3

Finestra costruita con la libreria comune finestra_comune.py 1.1; la fisica è in motore_stelle.py.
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

import motore_stelle as ms

VERSIONE = ms.VERSIONE
NOME = "Fabbrica di stelle"
PERSONALIZZATA = "Stella fatta da te"
BASE = dict(log_m=0.0, log_g=0.0, delta=0.0, esempio="Sole")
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
        col.aggiungi(ttk.Separator(i, orient="horizontal"), pady=(4, 8))
        self.l_nome = col.aggiungi(fc.Etichetta(i, "", style="Nome.TLabel"), pady=(0, 2))
        self.l_classe = col.aggiungi(fc.Etichetta(i, ""), pady=(0, 4))
        self.l_descr = col.aggiungi(fc.Etichetta(i, ""))
        self.avviso = col.aggiungi(fc.Suggerimento(i))
        col.aggiungi(f.tendina_scala(i), pady=(8, 8))
        # schede
        sc = self.schede = fc.Schede(destra)
        sc.pack(fill="both", expand=True)
        self.g_stella = fc.Grafico(sc.aggiungi("Stella"), nome_file="stella")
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

    def _ricorda(self):
        self.imp.update(log_m=self.c_massa.get(), log_g=self.c_g.get(), delta=self.c_delta.get(),
                        esempio=self.t_esempio.get())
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
    print("--- 2. Finestra")
    p = Programma(autotest=True, scala=scala)
    import finestra_comune as fc
    r = p.f.radice
    r.deiconify()
    fc.aspetta(r, 1.0)
    esiti.append(("prima stella disegnata", p.g_stella.disegnato_a is not None and p.stella["nome"] == "Nana gialla",
                  p.stella["nome"] if p.stella else "nessuna"))
    attesi = {"Sole": "Nana gialla", "Sirio B (nana bianca)": "Nana bianca", "Pulsar del Granchio": "Stella di neutroni",
              "Cygnus X-1 (buco nero)": "Buco nero", "Betelgeuse (supergiante rossa)": "Supergiante rossa",
              "Luhman 16 A (nana bruna)": "Nana bruna", "Proxima Centauri (nana rossa)": "Nana rossa"}
    for nome, _, _ in ms.ESEMPI:
        p.t_esempio.set(nome)
        p.scegli_esempio(nome)
        prima = p.disegni
        fc.aspetta(r, 0.35)
        buono = p.disegni > prima and p.stella is not None
        if nome in attesi:
            buono = buono and p.stella["nome"] == attesi[nome]
        esiti.append((f"esempio «{nome}»", buono, f"{p.stella['nome']}, {p.stella['classe']}"))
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
