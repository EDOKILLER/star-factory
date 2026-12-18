# Star Factory (Fabbrica di stelle)

> ## ⚠️ Abandoned – no longer developed
> This project was **abandoned on 18 December 2026** and **will not be developed any further**.
> No new versions, fixes or answers to issues are planned. The code is published as it was left,
> with **all four versions** (1.0, 1.1, 1.2 and 2.0) in the [`versions/`](versions/) folder, for anyone
> who wants to read it, run it or reuse parts of it under the BSD 3-Clause licence.

![The game of version 2.0: a blue star with planets and orbit trails, then the black hole left by the supernova](docs/img/game.png)

**Star Factory** is a small Tkinter program (interface in Italian) to play with stellar physics:
change the **mass** of a star, the **strength of gravity in the whole universe** (the constant *G*) and
how much the star is **puffed up or squeezed** (its surface gravity), and see what kind of star comes out:
red, yellow or blue dwarf, brown dwarf, giant, supergiant, white dwarf, neutron star or black hole.
Version 2.0 turns it into a game: you feed the star with gas clouds, watch it live and die, and build its
planetary system with the mouse.

It is a **toy model built from scaling relations**, not a stellar-evolution code: numbers are within a few
tens of per cent for real stars with the real *G*, and the formulas are explained in the program
(«Come funziona» tab).

## Versions

| Version | Date | What it added | Folder |
|---|---|---|---|
| 1.0 | 2026-12-17 | Three sliders (mass 0.01–500 M☉, *G* from 0.1× to 10×, surface gravity), 12 example stars, star type and spectral class, true black-body colour, star drawing with a logarithmic size ruler, 23 physical quantities, notes | [`versions/1.0`](versions/1.0) |
| 1.1 | 2026-12-17 | «Animazione» tab: the star **rotates** (granulation, spots, giant convection cells, brown-dwarf bands), flattening near break-up, pulsar beams, black-hole accretion disk with Doppler beaming and lensed far side; rotation period from angular-momentum conservation (*P* ∝ *R*²) | [`versions/1.1`](versions/1.1) |
| 1.2 | 2026-12-17 | **Mouse**: drag to spin the star and tilt its axis, fling it, mouse wheel to squeeze or inflate (Ctrl: mass, Shift: *G*), hover to read the local temperature and rotation speed | [`versions/1.2`](versions/1.2) |
| 2.0 | 2026-12-18 | **The game** («Gioco» tab): feed the star with gas clouds, ignition, life bar, giant phase, planetary nebula + white dwarf, supernova + neutron star or black hole, type Ia supernova; launch planets and companion stars with real gravity, orbit preview, mergers, 14 achievements and points | [`versions/2.0`](versions/2.0) |

Each folder is complete and independent (it contains its own copy of `finestra_comune.py` 1.1, the shared
window library of [tk-common-widgets](https://github.com/EDOKILLER/tk-common-widgets)). The history of this repository
has one commit per version, in order, with its original date. Version 1.2 was never compiled into an executable;
1.0, 1.1 and 2.0 were compiled and passed their self-test on Ubuntu (2.0: 55/55, 1903 window checks at
100/150/200 % text size, 0 problems).

## What the last version (2.0) does

**Feed the star.** Pink hydrogen clouds drift in from the edges: drag them (or throw them) into the star.
Above 0.08 M☉ hydrogen fusion ignites and a life bar starts (the Sun lives about 2 minutes of game time,
a 10 M☉ star about 20 seconds). When the core hydrogen runs out the star swells into a giant and swallows
the nearest planets, then ends — depending on its mass — as a planetary nebula and white dwarf, as a
supernova leaving a neutron star, or as a black hole. Feeding the remnants: a white dwarf above the
Chandrasekhar limit explodes as a type Ia supernova, a neutron star above ~2.2 M☉ collapses into a black hole.

**Build the system.** A click in empty space puts a planet, a companion star or a cloud on a circular orbit;
dragging launches it like a slingshot with a dashed orbit preview; the right button always adds a planet.
Stars attract each other and can merge; a supernova unbinds the planets because the star suddenly loses mass.
Changing *G* changes everything: orbits become tighter and all the mass limits (∝ *G*^−3/2) drop.

The game star is the star of the whole window: sliders, numbers and the rotating animation follow it.

![Rotating stars: Sun, Betelgeuse, a brown dwarf, a pulsar, a black hole and Spica](docs/img/rotating_stars.png)

![Interacting with the mouse: tilted axis and local information](docs/img/mouse.png)

## Physics in short

- Main sequence: *L* = *L*₀(*M*)·*g*⁴ and *R* = *R*₀(*M*)·*g* with *g* = *G*/*G*₀ (homology with electron-scattering
  opacity, central temperature fixed by fusion); *T*eff from Stefan–Boltzmann.
- Mass limits from quantum mechanics, all ∝ (ħ*c*/*G*)^3/2/*m*p²: hydrogen burning 0.08, Chandrasekhar 1.44,
  neutron stars ~2.2, most massive star ~300 M☉ (Eddington).
- White dwarf radius (Nauenberg 1972), neutron star 12 km / *g*, Schwarzschild radius 2*GM*/*c*².
- Giants: *L* = *L*nat (*R*/*R*nat)^*k*, *k* from 1.5 (≤ 2 M☉) to 0.25 (≥ 15 M☉), capped at the Eddington luminosity.
- Colour: black body seen through the CIE 1931 colour-matching functions (Wyman, Sloan & Shirley 2013) → sRGB.
- Rotation: equatorial velocity ~2 km/s up to 1.2 M☉ and ~150 km/s above 2.5 M☉, *P* ∝ *R*² when the star is
  squeezed or inflated, never faster than break-up (Roche flattening up to 1/3); young pulsar 33.4 ms (Crab).
- Game: Newtonian gravity in game units (a planet 200 px from a 1 M☉ star orbits in ~6 s), softening 30 px.

## Running it

```bash
sudo apt install python3-tk
pip install -r requirements.txt
cd versions/2.0
python3 fabbrica_stelle.py              # window (Italian)
python3 fabbrica_stelle.py --scala 200  # 200 % text size
python3 fabbrica_stelle.py --autotest   # self-test (calculations + window)
bash crea_eseguibile_ubuntu.sh          # PyInstaller executable + menu entry (expects ~/Claude/Astropy/venv_compila)
```

The same commands work in the other version folders. Tested only on Ubuntu with Python 3.12–3.14.

## Licence

BSD 3-Clause, © 2026 Edoardo Battistel. See [LICENSE](LICENSE).
