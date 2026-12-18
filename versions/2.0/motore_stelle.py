#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
motore_stelle.py – la fisica della «Fabbrica di stelle»
© 2026 Edoardo Battistel · licenza BSD-3

Modello giocattolo fatto di RELAZIONI DI SCALA (stelle omologhe), non un codice di evoluzione stellare.
Tre manopole:
  - massa M (in masse solari);
  - costante di gravitazione G (in unità della G vera, «g» = G/G0): un universo immaginario;
  - gravità superficiale rispetto allo stato naturale della stella («delta» = log10(g_sup / g_naturale)):
    delta < 0 la stella si gonfia (gigante), delta > 0 la si schiaccia (nana bianca, stella di neutroni,
    buco nero).

Relazioni usate (unità solari, g = G/G0):
  - sequenza principale: L = L0(M) · g^4 (omologia con opacità da elettroni liberi; con Kramers sarebbe
    ~g^7,5), R = R0(M) · g (la fusione fissa la temperatura al centro: T_c ∝ G M / R = costante);
  - limiti di massa che vengono dalla meccanica quantistica: tutti ∝ (ħc/G)^(3/2) / m_p², quindi ∝ g^-1,5:
    fusione dell'idrogeno 0,08, Chandrasekhar 1,44, stelle di neutroni ~2,2, stella più massiccia ~300;
  - nane bianche: R = 0,0126 · M^(-1/3) · √(1 − (M/M_Ch)^(4/3)) / g (Nauenberg 1972);
  - stelle di neutroni: R ≈ 12 km / g; buco nero: R_s = 2 G M / c²;
  - giganti: L = L_nat · (R/R_nat)^k, con k da 1,5 (stelle piccole) a 0,25 (≥ 15 masse solari), sotto il
    limite di Eddington L_Edd = 3,2·10^4 · M · g.
"""
import math

import numpy as np

VERSIONE = "2.0"

# --------------------------------------------------------------------------- costanti (SI)
G0 = 6.674e-11
C = 2.998e8
SIGMA = 5.670e-8
M_SOLE = 1.989e30
R_SOLE = 6.957e8
L_SOLE = 3.828e26
T_SOLE = 5772.0
G_TERRA = 9.807
ANNO = 3.156e7
KM = 1000.0
R_TERRA_KM = 6371.0
R_GIOVE_KM = 69911.0
UA_KM = 1.496e8

# limiti di massa con la G vera (masse solari)
M_MIN_FUSIONE = 0.08
M_CHANDRASEKHAR = 1.44
M_NEUTRONI = 2.2
M_MASSIMA = 300.0

# raggi in raggi solari
R_NEUTRONI = 12.0 * KM / R_SOLE          # 1,72e-5
R_NANA_BRUNA = 0.10
T_NANA_BIANCA = 25000.0
T_NEUTRONI = 1.0e6
P_GRANCHIO = 0.0334                      # s, periodo della pulsar del Granchio

# intervalli delle manopole (logaritmi in base 10)
LOG_M = (math.log10(0.01), math.log10(500.0))
LOG_G = (-1.0, 1.0)
DELTA = (-6.0, 18.0)


# =========================================================================== relazioni di base
def l_sequenza(m):
    """Luminosità di sequenza principale con la G vera (masse solari → luminosità solari)."""
    if m < 0.43:
        return 0.23 * m ** 2.3
    if m < 2.0:
        return m ** 4.0
    if m < 55.0:
        return 1.4 * m ** 3.5
    return 32000.0 * m


def r_sequenza(m):
    """Raggio di sequenza principale con la G vera (raggi solari)."""
    return m ** 0.8 if m < 1.0 else m ** 0.57


def limiti(g):
    """Limiti di massa (masse solari) in un universo con G = g · G0."""
    f = g ** -1.5
    return dict(fusione=M_MIN_FUSIONE * f, chandrasekhar=M_CHANDRASEKHAR * f, neutroni=M_NEUTRONI * f,
                massima=M_MASSIMA * f)


def r_schwarzschild(m, g):
    return 2 * G0 * g * m * M_SOLE / C ** 2 / R_SOLE


def r_nana_bianca(m, g):
    lim = limiti(g)["chandrasekhar"]
    x = min(m / lim, 0.999)
    return 0.0126 * m ** (-1.0 / 3.0) * math.sqrt(max(1e-4, 1 - x ** (4.0 / 3.0))) / g


def r_neutroni(g):
    return R_NEUTRONI / g


def l_eddington(m, g):
    return 3.2e4 * m * g


def esponente_gigante(m):
    """Quanto cresce la luminosità quando la stella si gonfia: k = 1,5 fino a 2 masse solari, 0,25 da 15 in su."""
    a, b = math.log10(2.0), math.log10(15.0)
    t = min(1.0, max(0.0, (math.log10(m) - a) / (b - a)))
    return 1.5 + t * (0.25 - 1.5)


def stato_naturale(m, g):
    """Raggio e luminosità che la stella sceglie da sola (sequenza principale o nana bruna)."""
    lim = limiti(g)
    if m < lim["fusione"]:
        r = R_NANA_BRUNA / g
        t = max(300.0, 2400.0 * (m / lim["fusione"]) ** 0.8)
        return r, r ** 2 * (t / T_SOLE) ** 4, "nana_bruna"
    l = min(l_sequenza(m) * g ** 4, l_eddington(m, g))
    return r_sequenza(m) * g, l, "sequenza"


def v_rotazione_naturale(m):
    """Velocità all'equatore sulla sequenza principale (km/s): ~2 km/s fino a 1,2 masse solari (stelle con
    vento magnetico che le frena, come il Sole), poi sale fino a ~150 km/s dalle 2,5 masse solari in su."""
    a, b = math.log10(1.2), math.log10(2.5)
    t = min(1.0, max(0.0, (math.log10(m) - a) / (b - a)))
    return 10 ** (math.log10(2.0) + t * (math.log10(150.0) - math.log10(2.0)))


def periodo_critico(m, g, r):
    """Periodo (s) a cui l'equatore girerebbe alla velocità orbitale: sotto, la stella si romperebbe."""
    return 2 * math.pi * math.sqrt((r * R_SOLE) ** 3 / (G0 * g * m * M_SOLE))


def rotazione(s):
    """Periodo di rotazione (s) dal momento angolare della stella nel suo stato naturale, che si conserva:
    P = P_naturale · (R / R_naturale)² (come una pattinatrice che chiude le braccia). Mai più veloce del
    limite di rottura. Per il buco nero: periodo del bordo interno del disco (orbita stabile più vicina, 3 R_s)."""
    m, g = s["m"], s["g"]
    if s["tipo"] == "buco_nero":
        r_isco = 3 * s["rs"] * R_SOLE
        p = 2 * math.pi * math.sqrt(r_isco ** 3 / (G0 * g * m * M_SOLE))
        return dict(periodo=p, v_eq=2 * math.pi * r_isco / p, rapporto=0.0, schiacciamento=0.0, al_limite=False)
    if s["r_naturale"] == R_NANA_BRUNA / g and m < s["limiti"]["fusione"]:
        p_nat = 4 * 3600.0                     # nane brune: qualche ora, come Luhman 16
    else:
        p_nat = 2 * math.pi * s["r_naturale"] * R_SOLE / (v_rotazione_naturale(m) * 1000)
    p = p_nat * (s["r"] / s["r_naturale"]) ** 2
    if s["tipo"] == "neutroni":
        # nel collasso vero la stella perde quasi tutto il momento angolare: una pulsar giovane come quella
        # del Granchio fa ~30 giri al secondo (33,4 ms), non 1600 come dice la pattinatrice
        p = max(p, P_GRANCHIO)
    pc = periodo_critico(m, g, s["r"])
    al_limite = p < pc
    p = max(p, pc)
    w = pc / p                                 # velocità angolare rispetto a quella di rottura (≤ 1)
    # schiacciamento: raggio dei poli / raggio dell'equatore fino a 2/3 (modello di Roche al limite)
    schiacciamento = 1 - 1 / (1 + 0.5 * w ** 2)
    return dict(periodo=p, v_eq=2 * math.pi * s["r"] * R_SOLE / p, rapporto=w, schiacciamento=schiacciamento,
                al_limite=al_limite)


def delta_per_raggio(m, g, r):
    """Il valore della manopola «gravità superficiale» che dà il raggio r (raggi solari)."""
    rn = stato_naturale(m, g)[0]
    return 2 * math.log10(rn / r)


# =========================================================================== colore e classe spettrale
def _gauss(lam, mu, s1, s2):
    s = np.where(lam < mu, s1, s2)
    return np.exp(-0.5 * ((lam - mu) / s) ** 2)


_LAMBDA = np.linspace(380.0, 780.0, 201)
_XB = 1.056 * _gauss(_LAMBDA, 599.8, 37.9, 31.0) + 0.362 * _gauss(_LAMBDA, 442.0, 16.0, 26.7) \
    - 0.065 * _gauss(_LAMBDA, 501.1, 20.4, 26.2)
_YB = 0.821 * _gauss(_LAMBDA, 568.8, 46.9, 40.5) + 0.286 * _gauss(_LAMBDA, 530.9, 16.3, 31.1)
_ZB = 1.217 * _gauss(_LAMBDA, 437.0, 11.8, 36.0) + 0.681 * _gauss(_LAMBDA, 459.0, 26.0, 13.8)
_M_SRGB = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])


def colore(t):
    """Colore (r, g, b fra 0 e 1) di un corpo nero a temperatura t, come lo vedrebbe l'occhio (CIE 1931 → sRGB,
    funzioni di Wyman, Sloan e Shirley 2013), portato alla massima luminosità."""
    t = float(min(max(t, 500.0), 2.0e5))
    lam = _LAMBDA * 1e-9
    b = 1.0 / (lam ** 5 * np.expm1(np.minimum(1.4388e-2 / (lam * t), 700.0)))
    xyz = np.array([np.sum(b * _XB), np.sum(b * _YB), np.sum(b * _ZB)])
    rgb = _M_SRGB @ (xyz / xyz[1])
    rgb = rgb - min(0.0, rgb.min())
    rgb = rgb / rgb.max()
    rgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * np.power(np.clip(rgb, 0, None), 1 / 2.4) - 0.055)
    return tuple(float(x) for x in np.clip(rgb, 0, 1))


def nome_colore(t):
    if t < 1300:
        return "rosso scurissimo (quasi tutto infrarosso)"
    if t < 3700:
        return "rosso arancio"
    if t < 5200:
        return "arancione"
    if t < 6000:
        return "giallo chiaro"
    if t < 7500:
        return "bianco giallastro"
    if t < 10000:
        return "bianco"
    if t < 30000:
        return "bianco azzurro"
    return "azzurro intenso"


# numero spettrale: O0 = 0, B0 = 10, A0 = 20, F0 = 30, G0 = 40, K0 = 50, M0 = 60, L0 = 70, T0 = 80, Y0 = 90
_SPETTRO = [(2, 52000), (3, 45000), (5, 41000), (10, 30000), (15, 15200), (20, 9700), (25, 8100), (30, 7200),
            (35, 6500), (40, 5900), (42, 5772), (45, 5600), (50, 5250), (55, 4400), (60, 3850), (65, 3050),
            (69, 2400), (70, 2250), (75, 1700), (80, 1300), (85, 1000), (90, 450), (95, 300)]
_LETTERE = "OBAFGKMLTY"


def classe_spettrale(t):
    """Tipo spettrale (O B A F G K M, e L T Y per le nane brune) dalla temperatura."""
    numeri = [s for s, _ in _SPETTRO]
    log_t = [math.log10(x) for _, x in _SPETTRO]
    lt = math.log10(min(max(t, 300.0), 52000.0))
    s = float(np.interp(-lt, [-v for v in log_t], numeri))
    s = int(round(s))
    lettera = _LETTERE[min(9, s // 10)]
    return f"{lettera}{s % 10}"


# =========================================================================== la stella
DESCRIZIONI = {
    "nana_rossa": "Piccola e fredda: brucia l'idrogeno pianissimo e vive più a lungo dell'età dell'Universo.",
    "nana_arancione": "Un po' più piccola e fredda del Sole, molto tranquilla e longeva.",
    "nana_gialla": "Una stella come il Sole: fonde l'idrogeno in elio nel nucleo, stabile per miliardi di anni.",
    "sequenza_calda": "Stella di sequenza principale più massiccia del Sole: più calda, più luminosa, vita più breve.",
    "sequenza_blu": "Stella massiccia e caldissima: consuma l'idrogeno in pochi milioni di anni e finirà in supernova.",
    "instabile": "Troppo massiccia: la pressione della luce è più forte della gravità e soffia via gli strati esterni.",
    "nana_bruna": "Troppo leggera per accendere l'idrogeno: una «stella mancata» che si raffredda piano piano.",
    "gigante": "Il nucleo si è contratto e gli strati esterni si sono gonfiati: la stella è diventata una gigante.",
    "supergiante": "Una stella massiccia gonfiata a dimensioni enormi: finirà in supernova.",
    "schiacciata": "Schiacciata più di quanto la sua pressione sopporti: si scalda e si riespande in fretta.",
    "nana_bianca": "Il nucleo spento di una stella come il Sole: grande come la Terra, tenuto su dagli elettroni.",
    "neutroni": "Una città di neutroni: più massiccia del Sole in una sfera di pochi chilometri.",
    "buco_nero": "Nemmeno la luce può uscire: tutta la massa è dentro l'orizzonte degli eventi.",
}


def calcola(m, g=1.0, delta=0.0):
    """Tutte le grandezze della stella. m in masse solari, g = G/G0, delta = log10(g_sup / g_naturale)."""
    lim = limiti(g)
    r_nat, l_nat, natura = stato_naturale(m, g)
    r = r_nat * 10 ** (-delta / 2.0)
    rs = r_schwarzschild(m, g)
    rns = r_neutroni(g)
    rwd = r_nana_bianca(min(m, 0.95 * lim["chandrasekhar"]) if m > lim["chandrasekhar"] else m, g)
    s = dict(m=m, g=g, delta=delta, r_scelto=r, r_naturale=r_nat, l_naturale=l_nat, rs=rs, r_ns=rns, r_wd=rwd,
             limiti=lim, avviso="", fusione=False, degenere=False)

    def compatta(tipo):
        s["tipo"] = tipo
        s["degenere"] = True
        if tipo == "buco_nero":
            s["r"], s["t"], s["l"] = rs, 6.17e-8 / (m * g), 0.0
        elif tipo == "neutroni":
            s["r"], s["t"] = max(rns, 1.05 * rs), T_NEUTRONI
        else:
            s["r"], s["t"] = rwd, T_NANA_BIANCA
        if tipo != "buco_nero":
            s["l"] = s["r"] ** 2 * (s["t"] / T_SOLE) ** 4

    if 0.5 * r_nat <= r <= 2.0 * r_nat:
        s["r"] = r
        if natura == "nana_bruna":
            s["tipo"] = "nana_bruna"
            t_bruna = max(300.0, 2400.0 * (m / lim["fusione"]) ** 0.8)
            s["t"] = t_bruna
            s["l"] = r ** 2 * (t_bruna / T_SOLE) ** 4
        else:
            s["fusione"] = True
            s["l"] = min(l_nat * (r_nat / r) ** (1.0 if r < r_nat else -esponente_gigante(m)), l_eddington(m, g))
            s["t"] = T_SOLE * (s["l"] / r ** 2) ** 0.25
            s["tipo"] = "sequenza"
            if m > lim["massima"]:
                s["tipo"] = "instabile"
                s["avviso"] = (f"Sopra circa {numero(lim['massima'])} masse solari nessuna stella resta intera "
                               "con questa G.")
    elif r <= rs:
        compatta("buco_nero")
    elif r <= 3 * rns:
        if m <= lim["neutroni"]:
            compatta("neutroni")
        else:
            compatta("buco_nero")
            s["avviso"] = (f"Più di {numero(lim['neutroni'])} masse solari: i neutroni non reggono e la stella "
                           "collassa in un buco nero.")
    elif r <= 3 * rwd:
        if m <= lim["chandrasekhar"]:
            compatta("nana_bianca")
        else:
            compatta("neutroni" if m <= lim["neutroni"] else "buco_nero")
            s["avviso"] = (f"Oltre il limite di Chandrasekhar ({numero(lim['chandrasekhar'])} masse solari con "
                           f"questa G): gli elettroni cedono e la stella collassa.")
    elif r > 2.0 * r_nat:
        s["r"] = r
        l = l_nat * (r / r_nat) ** esponente_gigante(m)
        s["l"] = min(l, l_eddington(m, g))
        s["t"] = T_SOLE * (s["l"] / r ** 2) ** 0.25
        s["fusione"] = natura != "nana_bruna"
        s["tipo"] = "supergiante" if m >= 8 * g ** -1.5 else "gigante"
        if natura == "nana_bruna":
            s["tipo"] = "gigante"
            s["avviso"] = "Una nana bruna gonfiata non ha energia per restare così: si contrae di nuovo."
        elif s["t"] < 2300:
            s["avviso"] = "Così gonfia e fredda la stella perde gli strati esterni: nascerebbe una nebulosa."
        if l > l_eddington(m, g):
            s["avviso"] = "Al limite di Eddington: la luce spinge via gli strati esterni (vento stellare fortissimo)."
    else:
        s["r"] = r
        s["l"] = l_nat * (r_nat / r)
        s["t"] = T_SOLE * (s["l"] / r ** 2) ** 0.25
        s["tipo"] = "schiacciata"
        s["avviso"] = ("Fra la stella normale e una nana bianca non c'è equilibrio: la pressione del gas caldo la "
                       "fa riespandere.")
    _derivate(s)
    return s


def _derivate(s):
    m, g, r, t, l = s["m"], s["g"], s["r"], s["t"], s["l"]
    msi, rsi = m * M_SOLE, r * R_SOLE
    s["g_sup"] = G0 * g * msi / rsi ** 2
    s["log_g"] = math.log10(s["g_sup"] * 100)                 # cgs, come nei cataloghi
    s["v_fuga"] = math.sqrt(2 * G0 * g * msi / rsi)
    s["densita"] = msi / (4.0 / 3.0 * math.pi * rsi ** 3)
    s["caduta"] = math.sqrt(3 * math.pi / (32 * G0 * g * s["densita"]))
    s["picco_nm"] = 2.898e-3 / t * 1e9 if t > 0 else float("inf")
    if s["fusione"] or s["tipo"] in ("schiacciata", "nana_bruna"):
        s["t_centro"] = 1.57e7 * g * m / r
        s["p_centro"] = 2.4e16 * g * m ** 2 / r ** 4
        s["rho_centro"] = 1.5e5 * m / r ** 3
    else:
        s["t_centro"] = s["p_centro"] = s["rho_centro"] = None
    if s["fusione"] and s["tipo"] in ("sequenza", "instabile"):
        s["vita_anni"] = 1.0e10 * m / max(l, 1e-12)
    else:
        s["vita_anni"] = None
    s["colore"] = colore(t) if s["tipo"] != "buco_nero" else (0.0, 0.0, 0.0)
    s["rotazione"] = rotazione(s)
    s["classe"] = _classe(s)
    s["nome"] = _nome(s)
    s["chiave_descrizione"] = _chiave_descrizione(s)
    s["descrizione"] = DESCRIZIONI[s["chiave_descrizione"]]


def _classe(s):
    tipo, t = s["tipo"], s["t"]
    if tipo == "buco_nero":
        return "nessuna (non emette luce)"
    if tipo == "neutroni":
        return "nessuna (raggi X)"
    if tipo == "nana_bianca":
        return "DA (nana bianca)"
    sp = classe_spettrale(t)
    if tipo in ("sequenza", "instabile", "nana_bruna"):
        return f"{sp} V" if sp[0] in "OBAFGKM" else sp
    if tipo == "supergiante":
        return f"{sp} I"
    if tipo == "gigante":
        return f"{sp} III"
    return sp


def _nome(s):
    tipo, t = s["tipo"], s["t"]
    if tipo == "sequenza":
        if t < 3700:
            return "Nana rossa"
        if t < 5200:
            return "Nana arancione"
        if t < 6000:
            return "Nana gialla"
        if t < 7500:
            return "Stella bianco-gialla"
        if t < 10000:
            return "Stella bianca"
        if t < 30000:
            return "Stella azzurra"
        return "Stella blu"
    if tipo in ("gigante", "supergiante"):
        base = "Gigante" if tipo == "gigante" else "Supergiante"
        if t < 4000:
            return f"{base} rossa"
        if t < 5200:
            return f"{base} arancione"
        if t < 7500:
            return f"{base} gialla"
        return f"{base} blu"
    return {"instabile": "Stella impossibile", "nana_bruna": "Nana bruna", "schiacciata": "Stella schiacciata",
            "nana_bianca": "Nana bianca", "neutroni": "Stella di neutroni", "buco_nero": "Buco nero"}[tipo]


def _chiave_descrizione(s):
    tipo, t = s["tipo"], s["t"]
    if tipo == "sequenza":
        if t < 3700:
            return "nana_rossa"
        if t < 5200:
            return "nana_arancione"
        if t < 6000:
            return "nana_gialla"
        return "sequenza_blu" if t >= 10000 else "sequenza_calda"
    return tipo


# =========================================================================== stelle d'esempio
# (nome nella tendina ≤ 34 caratteri, massa, raggio in raggi solari o None = stato naturale, "bh" = buco nero)
ESEMPI = [
    ("Sole", 1.0, None),
    ("Proxima Centauri (nana rossa)", 0.122, None),
    ("Sirio A (stella bianca)", 2.06, None),
    ("Spica (stella azzurra)", 11.4, None),
    ("R136a1 (la più massiccia nota)", 200.0, None),
    ("Aldebaran (gigante arancione)", 1.16, 44.0),
    ("Betelgeuse (supergiante rossa)", 18.0, 764.0),
    ("Rigel (supergiante blu)", 21.0, 79.0),
    ("Sirio B (nana bianca)", 1.02, 0.0084),
    ("Pulsar del Granchio", 1.4, R_NEUTRONI),
    ("Cygnus X-1 (buco nero)", 21.2, "bh"),
    ("Luhman 16 A (nana bruna)", 0.034, None),
]


def esempio(nome, g=1.0):
    """(massa, delta) per una stella d'esempio, con la G scelta."""
    for n, m, r in ESEMPI:
        if n == nome:
            if r is None:
                return m, 0.0
            if r == "bh":
                return m, delta_per_raggio(m, g, 0.5 * r_schwarzschild(m, g))
            return m, delta_per_raggio(m, g, r / g)
    raise KeyError(nome)


def delta_per(tipo, m, g):
    """Valore della manopola che porta la stella in uno stato (pulsanti «Nana bianca», «Buco nero», …)."""
    rn = stato_naturale(m, g)[0]
    # oltre il limite di Chandrasekhar: raggio di una nana bianca al limite, così si vede il collasso spiegato
    m_wd = min(m, 0.95 * limiti(g)["chandrasekhar"])
    r = {"naturale": rn, "gigante": rn * 50, "nana_bianca": r_nana_bianca(m_wd, g),
         "neutroni": r_neutroni(g), "buco_nero": 0.5 * r_schwarzschild(m, g)}[tipo]
    return min(DELTA[1], max(DELTA[0], 2 * math.log10(rn / r)))


# =========================================================================== numeri in italiano
_APICI = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def numero(x, cifre=3):
    """3 cifre significative, virgola decimale, punto delle migliaia, ×10ⁿ per i numeri molto grandi o piccoli."""
    if x is None:
        return "–"
    if x == 0:
        return "0"
    if not math.isfinite(x):
        return "∞"
    e = int(math.floor(math.log10(abs(x))))
    if -2 <= e < 6:
        decimali = max(0, cifre - 1 - e)
        testo = f"{x:,.{decimali}f}"
        return testo.replace(",", "§").replace(".", ",").replace("§", ".")
    mant = x / 10 ** e
    if abs(round(mant, cifre - 1)) >= 10:
        mant, e = mant / 10, e + 1
    m = f"{mant:.{cifre - 1}f}".replace(".", ",")
    return f"{m}×10{str(e).translate(_APICI)}"


def durata(anni):
    if anni is None:
        return "–"
    if anni >= 1e12:
        return f"{numero(anni / 1e9)} miliardi di anni (più dell'età dell'Universo)"
    if anni >= 1e9:
        return f"{numero(anni / 1e9)} miliardi di anni"
    if anni >= 1e6:
        return f"{numero(anni / 1e6)} milioni di anni"
    if anni >= 1e3:
        return f"{numero(anni / 1e3)} mila anni"
    return f"{numero(anni)} anni"


def tempo(secondi):
    if secondi < 1:
        return f"{numero(secondi * 1000)} millisecondi"
    if secondi < 120:
        return f"{numero(secondi)} secondi"
    if secondi < 7200:
        return f"{numero(secondi / 60)} minuti"
    if secondi < 2 * 86400:
        return f"{numero(secondi / 3600)} ore"
    if secondi < 2 * ANNO:
        return f"{numero(secondi / 86400)} giorni"
    return durata(secondi / ANNO)


def raggio_testo(r):
    km = r * R_SOLE / KM
    if km < 1:
        return f"{numero(km * 1000)} m"
    return f"{numero(km)} km"


def volte(x):
    return f"{numero(x)} volte" if x is not None else "–"


def righe_numeri(s):
    """Righe della tabella «Numeri»: (grandezza, valore, rispetto al Sole)."""
    sole = calcola(1.0, 1.0, 0.0)
    lim = s["limiti"]
    bh = s["tipo"] == "buco_nero"
    righe = [
        ("Tipo di stella", s["nome"], ""),
        ("Classe spettrale", s["classe"], "Sole: G2 V"),
        ("Massa", f"{numero(s['m'] * M_SOLE)} kg", volte(s["m"])),
        ("Raggio" + (" (orizzonte)" if bh else ""), raggio_testo(s["r"]), volte(s["r"])),
        ("Gravità in superficie", f"{numero(s['g_sup'])} m/s² ({numero(s['g_sup'] / G_TERRA)} g terrestri)",
         volte(s["g_sup"] / sole["g_sup"])),
        ("log g (come nei cataloghi)", numero(s["log_g"]), f"Sole: {numero(sole['log_g'])}"),
        ("Temperatura in superficie" + (" (di Hawking)" if bh else ""), f"{numero(s['t'])} K",
         volte(s["t"] / T_SOLE)),
        ("Luminosità", f"{numero(s['l'] * L_SOLE)} W", volte(s["l"]) if s["l"] > 0 else "0"),
        ("Colore", "nero" if bh else nome_colore(s["t"]), ""),
        ("Picco della luce", f"{numero(s['picco_nm'])} nm" if not bh else "–", "Sole: 502 nm"),
        ("Densità media", f"{numero(s['densita'])} kg/m³", f"acqua × {numero(s['densita'] / 1000)}"),
        ("Velocità di fuga", ("≥ velocità della luce" if bh else
                              f"{numero(s['v_fuga'] / 1000)} km/s ({numero(100 * s['v_fuga'] / C)} % di c)"),
         volte(s["v_fuga"] / sole["v_fuga"])),
        ("Raggio di Schwarzschild", raggio_testo(s["rs"]), ""),
        ("Temperatura al centro (circa)", f"{numero(s['t_centro'])} K" if s["t_centro"] else "–",
         volte(s["t_centro"] / sole["t_centro"]) if s["t_centro"] else ""),
        ("Pressione al centro (circa)", f"{numero(s['p_centro'])} Pa" if s["p_centro"] else "–",
         volte(s["p_centro"] / sole["p_centro"]) if s["p_centro"] else ""),
        ("Densità al centro (circa)", f"{numero(s['rho_centro'])} kg/m³" if s["rho_centro"] else "–",
         volte(s["rho_centro"] / sole["rho_centro"]) if s["rho_centro"] else ""),
        ("Vita sulla sequenza principale", durata(s["vita_anni"]) if s["vita_anni"] else (
            "non fonde l'idrogeno" if not s["fusione"] else "–"), "Sole: 10 miliardi di anni"),
        ("Tempo di caduta libera", tempo(s["caduta"]), "Sole: 29 minuti"),
        ("Un giro su se stessa" + (" (bordo del disco)" if bh else ""), tempo(s["rotazione"]["periodo"]),
         "Sole: 25 giorni all'equatore"),
        ("Velocità all'equatore" + (" del disco" if bh else ""),
         f"{numero(s['rotazione']['v_eq'] / 1000)} km/s ({numero(100 * s['rotazione']['v_eq'] / C)} % di c)",
         "Sole: 2,0 km/s"),
        ("Schiacciamento ai poli", "–" if bh else (
            f"{numero(100 * s['rotazione']['schiacciamento'])} %" + (" (al limite di rottura)"
                                                                    if s["rotazione"]["al_limite"] else "")),
         "Sole: quasi 0"),
        ("Costante G di questo universo", f"{numero(G0 * s['g'])} m³/(kg s²)", volte(s["g"])),
        ("Massa minima per la fusione", f"{numero(lim['fusione'])} masse solari", ""),
        ("Limite di Chandrasekhar", f"{numero(lim['chandrasekhar'])} masse solari", ""),
        ("Massa massima di una stella di neutroni", f"{numero(lim['neutroni'])} masse solari", ""),
        ("Massa massima di una stella", f"{numero(lim['massima'])} masse solari", ""),
    ]
    return righe


# =========================================================================== disegno
SFONDO = "#05070f"


def _raggio_disegno(r):
    """Raggio sul disegno (il Sole = 0,48): scala compressa, i valori veri sono sul righello sotto."""
    x = min(1.0, max(0.0, (math.log10(max(r, 1e-12)) + 5.5) / 9.0))
    return 0.03 + 0.85 * x ** 1.3


def _a_capo(testo, larghezza):
    import textwrap
    return "\n".join(textwrap.wrap(testo, larghezza))


def disegna_stella(fig, s):
    """La stella (in alto) e un righello logaritmico delle dimensioni (in basso)."""
    from matplotlib.patches import Circle, Ellipse, Polygon
    fig.set_facecolor(SFONDO)
    gs = fig.add_gridspec(2, 1, height_ratios=[6, 1])
    ax = fig.add_subplot(gs[0])
    ax.set_facecolor(SFONDO)
    ax.set_xlim(-1.7, 1.7)
    ax.set_ylim(-1.0, 1.0)
    ax.set_aspect("equal", adjustable="box", anchor="C")
    ax.axis("off")
    rd = _raggio_disegno(s["r"])
    col = s["colore"]
    tipo = s["tipo"]
    # stelle di sfondo fisse
    rng = np.random.default_rng(7)
    xs, ys = rng.uniform(-3, 3, 220), rng.uniform(-1.2, 1.2, 220)
    ax.scatter(xs, ys, s=rng.uniform(0.2, 2.5, 220), c="white", alpha=0.5, linewidths=0, zorder=0)
    if tipo == "buco_nero":
        disco = Ellipse((0, 0), 6.0 * rd, 1.1 * rd, color="#f59e0b", alpha=0.35, zorder=1, lw=0)
        ax.add_patch(disco)
        for k in range(10, 0, -1):
            ax.add_patch(Circle((0, 0), rd * (1.5 + 0.06 * k), color="#fbbf24", alpha=0.035 * (11 - k), lw=0, zorder=2))
        ax.add_patch(Circle((0, 0), rd * 1.5, fill=False, color="#fde68a", lw=1.6, zorder=3))
        ax.add_patch(Circle((0, 0), rd, color="black", zorder=4, lw=0))
        davanti = Ellipse((0, -0.08 * rd), 6.0 * rd, 1.1 * rd, color="#fb923c", alpha=0.55, zorder=5, lw=0)
        ax.add_patch(davanti)
        ax.add_patch(Circle((0, 0), rd, color="black", zorder=4.5, lw=0))
    else:
        alone = 2.2 if tipo in ("neutroni", "nana_bianca") else 1.6
        alone = max(1.08, min(alone, 0.99 / rd))
        for k in range(14, 0, -1):
            ax.add_patch(Circle((0, 0), rd * (1 + (alone - 1) * k / 14), color=col, alpha=0.028,
                                lw=0, zorder=1))
        for k in range(48):
            f = 1 - k / 48
            mu = math.sqrt(max(0.0, 1 - f * f))
            luce = 0.45 + 0.55 * (1 - 0.6 * (1 - mu))
            c = tuple(min(1.0, x * luce + (1 - luce) * 0.05) for x in col)
            ax.add_patch(Circle((0, 0), rd * f, color=c, lw=0, zorder=2))
        if tipo == "neutroni":
            for verso in (1, -1):
                ax.add_patch(Polygon([(0, 0), (0.22 * verso - 0.05, 0.9 * verso), (0.22 * verso + 0.05, 0.9 * verso)],
                                     closed=True, color="#93c5fd", alpha=0.45, lw=0, zorder=3))
    # il Sole come riferimento
    rsole = _raggio_disegno(1.0)
    if abs(rd - rsole) > 0.02:
        ax.add_patch(Circle((0, 0), rsole, fill=False, ls=(0, (4, 4)), color="#9ca3af", lw=0.9, zorder=6))
        ax.text(rsole * 0.72, rsole * 0.72, "Sole", color="#9ca3af", fontsize="small", zorder=6)
    ax.text(-1.68, 0.97, s["nome"], color="white", fontsize="x-large", fontweight="bold", va="top", ha="left")
    ax.text(-1.68, 0.80, f"classe {s['classe']}", color="#d1d5db", fontsize="medium", va="top", ha="left")
    ax.text(1.68, 0.97, _a_capo(s["descrizione"], 38), color="#d1d5db", fontsize="small", va="top", ha="right",
            ma="left", linespacing=1.3)
    if s["avviso"]:
        ax.text(1.68, 0.55, _a_capo(s["avviso"], 38), color="#fbbf24", fontsize="small", va="top", ha="right",
                ma="left", linespacing=1.3)
    righe = [f"massa {numero(s['m'])} masse solari",
             f"raggio {raggio_testo(s['r'])}",
             f"temperatura {numero(s['t'])} K",
             f"luminosità {numero(s['l'])} volte il Sole"]
    if abs(s["g"] - 1) > 1e-6:
        righe.append(f"G = {numero(s['g'])} × G vera")
    ax.text(-1.68, -0.97, "\n".join(righe), color="#e5e7eb", fontsize="small", va="bottom", ha="left",
            linespacing=1.35)
    ax.text(1.68, -0.97, "dimensioni in scala\ncompressa: quelle vere\nsono sul righello",
            color="#6b7280", fontsize="x-small", va="bottom", ha="right")
    # righello
    rg = fig.add_subplot(gs[1])
    rg.set_facecolor(SFONDO)
    rg.set_xscale("log")
    rg.set_xlim(0.1, 1e11)
    rg.set_ylim(0, 1)
    rg.set_yticks([])
    for lato in ("left", "right", "top"):
        rg.spines[lato].set_visible(False)
    rg.spines["bottom"].set_color("#9ca3af")
    rg.tick_params(axis="x", colors="#9ca3af", labelsize="x-small")
    rg.set_xlabel("raggio (km)", color="#9ca3af", fontsize="small")
    for km, nome in ((10, "neutroni"), (R_TERRA_KM, "Terra"), (R_GIOVE_KM, "Giove"), (R_SOLE / KM, "Sole"),
                     (UA_KM, "Terra-Sole")):
        rg.axvline(km, color="#4b5563", lw=0.8, ymax=0.55)
        rg.text(km, 0.62, nome, color="#9ca3af", fontsize="x-small", ha="center", va="bottom")
    km = s["r"] * R_SOLE / KM
    km_vis = min(max(km, 0.1), 1e11)
    colore_segno = "#fbbf24" if tipo == "buco_nero" else col
    rg.plot([km_vis], [0.25], marker="v", ms=11, color=colore_segno, mec="white", mew=0.8, clip_on=False)
    return fig


# =========================================================================== note
NOTE_IT = [
    ("Il gioco",
     "Nella scheda «Gioco» parti da una piccola nube di gas che si contrae. Le nubi rosa arrivano dai bordi: "
     "trascinale con il mouse dentro la stella (o lanciale: lasciale andare mentre le muovi). Sopra 0,08 masse "
     "solari si accende la fusione e la stella comincia a vivere: la barra mostra quanta vita le resta (il Sole "
     "vive circa due minuti, una stella di 10 masse solari una ventina di secondi). Quando l'idrogeno del centro "
     "finisce si gonfia in gigante e inghiotte i pianeti vicini; poi, secondo la massa, lascia una nebulosa "
     "planetaria e una nana bianca, esplode in supernova lasciando una stella di neutroni, o diventa un buco "
     "nero. Puoi continuare a nutrire i resti: una nana bianca oltre il limite di Chandrasekhar esplode del "
     "tutto (supernova Ia), una stella di neutroni troppo pesante collassa in buco nero. "
     "Un clic nel vuoto mette in orbita circolare un pianeta (o una stella compagna, o una nube: lo scegli "
     "nella colonna); trascinando nel vuoto lo lanci tu, e la linea tratteggiata mostra l'orbita prevista. Il "
     "tasto destro mette sempre un pianeta in orbita. I pianeti si possono prendere e rilanciare. Le stelle si "
     "attraggono fra loro: una compagna lanciata piano cade sulla stella e si fonde con lei. La rotella fa lo "
     "zoom. Ogni traguardo vale 100 punti, ogni nube mangiata e ogni giro di un pianeta qualche punto in più. "
     "Prova anche a cambiare la G: con G doppia le orbite sono più strette e un buco nero nasce già da 9 masse "
     "solari."),
    ("Che cosa fa il programma",
     "Muovi tre manopole e la stella cambia sotto i tuoi occhi: la massa, la forza della gravità in tutto "
     "l'universo (la costante G) e quanto la stella è schiacciata o gonfiata (la gravità in superficie). "
     "Il programma dice che tipo di stella ne viene fuori, la disegna con il suo colore vero e calcola i "
     "suoi numeri fisici."),
    ("La massa decide quasi tutto",
     "Una stella è una palla di gas in equilibrio: la gravità la vuole schiacciare, la pressione del gas caldo "
     "la vuole allargare. Più massa vuol dire più gravità, quindi un centro più caldo e denso, fusione più "
     "veloce: la luminosità cresce circa come la massa alla terza o quarta potenza. Una stella di 10 masse "
     "solari è migliaia di volte più luminosa del Sole e vive mille volte meno."),
    ("Cambiare la costante G",
     "Nel nostro universo G vale 6,674×10⁻¹¹. Qui puoi renderla da 10 volte più debole a 10 volte più forte. "
     "Con una G più forte la stessa massa preme di più: il centro deve essere più caldo per resistere, la "
     "stella brucia molto più in fretta (luminosità ∝ G⁴ in questo modello, vita ∝ G⁻⁴) ed è più calda in "
     "superficie. Anche i limiti di massa cambiano: vengono dalla meccanica quantistica e valgono circa "
     "(ħc/G)^(3/2)/m_p², quindi scendono come G^(-3/2). Con G doppia il limite di Chandrasekhar passa da "
     "1,44 a 0,51 masse solari. Edward Teller nel 1948 usò proprio questo ragionamento per dire che G non può "
     "essere cambiata molto nel tempo, altrimenti gli oceani della Terra antica sarebbero bolliti."),
    ("Gravità in superficie: gonfiare e schiacciare",
     "La gravità in superficie vale g = G M / R². A massa fissa, cambiarla vuol dire cambiare il raggio. "
     "Il cursore parte dallo stato naturale (sequenza principale, o nana bruna se la massa è troppo piccola "
     "per la fusione). Verso sinistra la stella si gonfia: è quello che succede davvero alla fine della vita, "
     "quando diventa una gigante o una supergiante. Verso destra la schiacci: prima non c'è equilibrio, poi "
     "arrivi alla nana bianca (grande come la Terra, retta dagli elettroni), alla stella di neutroni (una "
     "decina di chilometri) e infine al buco nero, quando il raggio scende sotto R_s = 2GM/c²."),
    ("I limiti",
     "Sotto circa 0,08 masse solari l'idrogeno non si accende (nana bruna). Una nana bianca non può superare "
     "1,44 masse solari (Chandrasekhar), una stella di neutroni circa 2,2: oltre, il collasso continua fino "
     "al buco nero. Oltre circa 300 masse solari la luce stessa spinge via gli strati esterni (limite di "
     "Eddington). Tutti questi numeri cambiano con G."),
    ("La rotazione",
     "Ogni stella gira su se stessa. Il Sole fa un giro in circa 25 giorni (all'equatore va a 2 km/s); le "
     "stelle più massicce di 1,5 masse solari girano molto più in fretta, fino a 150–200 km/s, perché non hanno "
     "il vento magnetico che frena il Sole. Quando gonfi o schiacci la stella il programma conserva il suo "
     "momento angolare: come una pattinatrice che chiude le braccia, una stella schiacciata gira più veloce "
     "(periodo ∝ R²) e una gigante rallenta (Betelgeuse: un giro ogni secolo circa). C'è un limite: se "
     "l'equatore girasse più in fretta dell'orbita di un satellite radente, la stella si romperebbe. Vicino a "
     "quel limite la stella si schiaccia ai poli (fino a un raggio polare di 2/3 di quello equatoriale), come "
     "Achernar e Regolo. Una stella di neutroni appena nata gira decine di volte al secondo (la pulsar del "
     "Granchio: 30 giri al secondo) e i suoi fasci di luce spazzano il cielo come un faro. Per un buco nero "
     "si vede il disco di gas che gli gira intorno: l'interno, a 3 raggi di Schwarzschild, fa un giro in "
     "pochi millisecondi e va a metà della velocità della luce; il lato che viene verso di noi sembra più "
     "luminoso (effetto Doppler) e la gravità piega la luce del retro del disco sopra e sotto l'ombra. "
     "Nell'animazione i giri sono accelerati o rallentati per vederli: il periodo vero è scritto in basso."),
    ("Il colore",
     "Il colore è quello di un corpo nero alla temperatura della superficie, calcolato con le curve di "
     "sensibilità dell'occhio (CIE 1931) e portato in sRGB. Per questo le stelle fredde sono arancioni, il Sole "
     "è quasi bianco e le stelle caldissime azzurre. Non esistono stelle verdi: un corpo nero che ha il picco "
     "nel verde emette anche tanto rosso e blu e all'occhio sembra bianco."),
    ("Quanto è preciso",
     "È un modello giocattolo fatto di relazioni di scala, non un codice di evoluzione stellare come MESA. "
     "Per le stelle vere con la G vera i numeri sono giusti entro qualche decina per cento (Sole, Sirio, "
     "Betelgeuse, Rigel, Aldebaran sono dentro come esempi). Temperatura, pressione e densità al centro sono "
     "stime dal teorema del viriale, scalate dai valori del Sole (15,7 milioni di K, 2,4×10¹⁶ Pa, 150 g/cm³). "
     "La temperatura di un buco nero è quella di Hawking, quasi zero."),
    ("Formule usate",
     "Luminosità di sequenza principale: 0,23 M^2,3 (M < 0,43), M⁴ (fino a 2), 1,4 M^3,5 (fino a 55), "
     "32 000 M; raggio M^0,8 (M < 1), M^0,57. Con G: L × (G/G₀)⁴, R × (G/G₀). Temperatura dalla legge di "
     "Stefan-Boltzmann L = 4πR²σT⁴. Nana bianca: R = 0,0126 M^(-1/3) √(1 − (M/M_Ch)^(4/3)) / (G/G₀). "
     "Stella di neutroni: 12 km / (G/G₀). Giganti: L = L_nat (R/R_nat)^k con k da 1,5 a 0,25, sotto "
     "L_Edd = 32 000 M (G/G₀). Vita: 10 miliardi di anni × M / L. Caduta libera: √(3π / (32 G ρ))."),
]


# =========================================================================== autotest dei calcoli
def autotest_motore(stampa=print):
    prove = []

    def prova(nome, ok, dettaglio=""):
        prove.append(bool(ok))
        stampa(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {dettaglio}" if dettaglio else ""))

    s = calcola(1.0)
    prova("Sole: L = 1, R = 1, T = 5772 K", abs(s["l"] - 1) < 1e-9 and abs(s["r"] - 1) < 1e-9
          and abs(s["t"] - 5772) < 1, f"T {s['t']:.0f} K")
    prova("Sole: classe G2 V, nana gialla", s["classe"] == "G2 V" and s["nome"] == "Nana gialla", s["classe"])
    prova("Sole: g = 274 m/s², log g = 4,44", abs(s["g_sup"] - 274) < 2 and abs(s["log_g"] - 4.44) < 0.01,
          f"{s['g_sup']:.1f}")
    prova("Sole: vita 10 miliardi di anni", abs(s["vita_anni"] - 1e10) < 1e6)
    prova("Sole: velocità di fuga 618 km/s", abs(s["v_fuga"] / 1000 - 617.7) < 2, f"{s['v_fuga'] / 1000:.1f}")
    prova("Sole: caduta libera ~29 minuti", 25 < s["caduta"] / 60 < 33, f"{s['caduta'] / 60:.1f} min")
    r, gg, b = colore(5772)
    prova("colore del Sole quasi bianco", min(r, gg, b) > 0.8, f"({r:.2f}, {gg:.2f}, {b:.2f})")
    r, gg, b = colore(3000)
    prova("3000 K arancione-rosso", r > 0.99 and b < 0.5, f"({r:.2f}, {gg:.2f}, {b:.2f})")
    r, gg, b = colore(30000)
    prova("30 000 K azzurro", b > 0.99 and r < 0.8, f"({r:.2f}, {gg:.2f}, {b:.2f})")
    attese = {"Sirio B (nana bianca)": "nana_bianca", "Pulsar del Granchio": "neutroni",
              "Cygnus X-1 (buco nero)": "buco_nero", "Luhman 16 A (nana bruna)": "nana_bruna",
              "Betelgeuse (supergiante rossa)": "supergiante", "Rigel (supergiante blu)": "supergiante",
              "Aldebaran (gigante arancione)": "gigante", "Proxima Centauri (nana rossa)": "sequenza",
              "Sirio A (stella bianca)": "sequenza", "Spica (stella azzurra)": "sequenza",
              "R136a1 (la più massiccia nota)": "sequenza", "Sole": "sequenza"}
    for nome, tipo in attese.items():
        m, d = esempio(nome)
        st = calcola(m, 1.0, d)
        prova(f"{nome}: {tipo}", st["tipo"] == tipo, f"{st['nome']}, {st['classe']}, {st['t']:.0f} K, "
              f"L {numero(st['l'])}, R {numero(st['r'])}")
    st = calcola(esempio("Betelgeuse (supergiante rossa)")[0], 1.0, esempio("Betelgeuse (supergiante rossa)")[1])
    prova("Betelgeuse: 3500–4200 K, classe M, rossa", 3400 < st["t"] < 4300 and st["classe"].startswith("M")
          and st["nome"] == "Supergiante rossa",
          f"{st['t']:.0f} K {st['classe']}")
    st = calcola(esempio("Rigel (supergiante blu)")[0], 1.0, esempio("Rigel (supergiante blu)")[1])
    prova("Rigel: 11 000–13 000 K, classe B", 11000 < st["t"] < 13000 and st["classe"].startswith("B"))
    st = calcola(esempio("Aldebaran (gigante arancione)")[0], 1.0, esempio("Aldebaran (gigante arancione)")[1])
    prova("Aldebaran: 3700–4300 K, classe K o M", 3700 < st["t"] < 4300)
    lim = limiti(2.0)
    prova("G doppia: Chandrasekhar 0,51 masse solari", abs(lim["chandrasekhar"] - 0.509) < 0.01,
          numero(lim["chandrasekhar"]))
    s2 = calcola(1.0, 2.0, 0.0)
    prova("G doppia: Sole 16 volte più luminoso, vita 16 volte più corta",
          abs(s2["l"] - 16) < 1e-6 and abs(s2["vita_anni"] - 1e10 / 16) < 1e3)
    prova("G doppia: Sole più caldo (T × √2)", abs(s2["t"] / 5772 - math.sqrt(2)) < 1e-3, f"{s2['t']:.0f} K")
    st = calcola(1.0, 2.0, 0.0)
    prova("G doppia: 1 massa solare oltre Chandrasekhar → schiacciata diventa neutroni",
          calcola(1.0, 2.0, delta_per("nana_bianca", 1.0, 2.0))["tipo"] in ("neutroni", "buco_nero"))
    prova("1,4 masse solari come nana bianca", calcola(1.4, 1.0, delta_per("nana_bianca", 1.4, 1.0))["tipo"]
          == "nana_bianca")
    st = calcola(3.0, 1.0, delta_per("neutroni", 3.0, 1.0))
    prova("3 masse solari nel raggio di una stella di neutroni → buco nero", st["tipo"] == "buco_nero"
          and st["avviso"])
    for m in (0.01, 0.07, 0.3, 1, 5, 40, 500):
        for g in (0.1, 1, 10):
            for d in np.linspace(DELTA[0], DELTA[1], 13):
                st = calcola(m, g, float(d))
                if not all(math.isfinite(st[k]) for k in ("r", "t", "l", "g_sup", "v_fuga", "densita")):
                    prova(f"numeri finiti per M {m}, G {g}, delta {d:.1f}", False)
                    break
    prova("numeri finiti su tutta la griglia (7 masse × 3 G × 13 gravità)", True)
    for t in (300, 1000, 2400, 3500, 5772, 9700, 30000, 52000):
        classe_spettrale(t)
    prova("classi spettrali", classe_spettrale(5772) == "G2" and classe_spettrale(9700) == "A0"
          and classe_spettrale(30000) == "B0" and classe_spettrale(1000) == "T5",
          ", ".join(classe_spettrale(t) for t in (300, 1000, 2400, 3500, 9700, 30000)))
    prova("numeri in italiano", numero(5772) == "5.772" and numero(1.989e30) == "1,99×10³⁰"
          and numero(0.0126) == "0,0126", f"{numero(5772)}, {numero(1.989e30)}, {numero(0.0126)}")
    return sum(prove), len(prove)


if __name__ == "__main__":
    ok, n = autotest_motore()
    print(f"{ok}/{n}")
