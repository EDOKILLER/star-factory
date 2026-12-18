#!/usr/bin/env bash
# =============================================================================
# Fabbrica di stelle 2.0 – crea l'eseguibile per Ubuntu, lo prova e lo installa (menu + Scrivania)
# © 2026 Edoardo Battistel
#
# Uso:  cd ~/Claude/Astropy/programma_fabbrica_stelle/versione_2.0
#       bash crea_eseguibile_ubuntu.sh 2>&1 | tee ~/Claude/Astropy/fabbrica_stelle_compila.txt
# Usa il venv ~/Claude/Astropy/venv_compila (PyInstaller), che vede numpy, matplotlib e Pillow
# di sistema. Se il venv manca: bash ~/Claude/Astropy/ricrea_venv_compila.sh (fermarlo dopo il venv).
# =============================================================================
set -e
cd "$(dirname "$(readlink -f "$0")")"
PY="$HOME/Claude/Astropy/venv_compila/bin/python"

for f in fabbrica_stelle.py motore_stelle.py animazione_stelle.py gioco_stelle.py finestra_comune.py fabbrica_stelle.png; do
    [ -f "$f" ] || { echo "ERRORE: manca $f in questa cartella ($(pwd))."; exit 1; }
done
[ -x "$PY" ] || { echo "ERRORE: non trovo $PY"; exit 1; }
grep -q 'VERSIONE_FINESTRA = "1.1"' finestra_comune.py || { echo "ERRORE: finestra_comune.py non è la 1.1"; exit 1; }

echo "=== 1/4  Autotest dallo script (apre la finestra; circa mezzo minuto) ==="
if ! "$PY" fabbrica_stelle.py --autotest; then
    echo "L'autotest dello script è FALLITO: mandami il testo qui sopra."
    exit 1
fi

META=""
for m in numpy pillow matplotlib packaging; do
    if "$PY" -c "import importlib.metadata as im, sys; im.version(sys.argv[1])" "$m" 2>/dev/null; then
        META="$META --copy-metadata $m"
    fi
done

echo "=== 2/4  Creazione dell'eseguibile (qualche minuto) ==="
"$PY" -m PyInstaller --noconfirm --clean --onefile --windowed \
    --name FabbricaStelle \
    --add-data "fabbrica_stelle.png:." \
    $META \
    --hidden-import motore_stelle \
    --hidden-import animazione_stelle \
    --hidden-import gioco_stelle \
    --hidden-import PIL.ImageTk \
    --hidden-import finestra_comune \
    --hidden-import matplotlib.backends.backend_tkagg \
    --hidden-import matplotlib.backends.backend_pdf \
    --hidden-import matplotlib.backends.backend_agg \
    --hidden-import PIL._tkinter_finder \
    --exclude-module astropy --exclude-module sklearn --exclude-module IPython --exclude-module pandas \
    --exclude-module healpy --exclude-module h5py --exclude-module lal --exclude-module scipy \
    fabbrica_stelle.py

echo "=== 3/4  Verifica dell'eseguibile (autotest) ==="
if ! ./dist/FabbricaStelle --autotest > autotest.txt 2>&1; then
    cat autotest.txt
    echo
    echo "L'autotest dell'eseguibile è FALLITO: i dettagli sono in $(pwd)/autotest.txt"
    echo "L'eseguibile non è stato installato."
    rm -rf build FabbricaStelle.spec
    exit 1
fi
cat autotest.txt

echo "=== 4/4  Installazione nella home e icona nel menu ==="
DEST="$HOME/.local/bin"
ICONE="$HOME/.local/share/icons/hicolor/512x512/apps"
mkdir -p "$DEST" "$HOME/.local/share/applications" "$ICONE"
cp fabbrica_stelle.png "$ICONE/fabbrica_stelle.png"
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
cp dist/FabbricaStelle "$DEST/FabbricaStelle"
chmod +x "$DEST/FabbricaStelle"

# tk.Tk(className="FabbricaStelle") -> classe della finestra "Fabbricastelle" (solo l'iniziale maiuscola)
SCRIVANIA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Scrivania")"
cat > "$HOME/.local/share/applications/fabbrica_stelle.desktop" <<FINE
[Desktop Entry]
Type=Application
Name=Fabbrica di stelle
Comment=Nutri la stella, costruisci il suo sistema e guardala vivere – © 2026 Edoardo Battistel
Exec=$DEST/FabbricaStelle
Icon=$ICONE/fabbrica_stelle.png
StartupWMClass=Fabbricastelle
Terminal=false
Categories=Science;Astronomy;Education;
FINE
chmod +x "$HOME/.local/share/applications/fabbrica_stelle.desktop"
update-desktop-database -q "$HOME/.local/share/applications" 2>/dev/null || true
if [ -d "$SCRIVANIA" ]; then
    cp "$HOME/.local/share/applications/fabbrica_stelle.desktop" "$SCRIVANIA/"
    chmod +x "$SCRIVANIA/fabbrica_stelle.desktop"
    gio set "$SCRIVANIA/fabbrica_stelle.desktop" metadata::trusted true 2>/dev/null || true
fi

rm -rf build FabbricaStelle.spec
echo
echo "FATTO."
echo "  Eseguibile:  $DEST/FabbricaStelle   (copia anche in $(pwd)/dist/)"
echo "  Avvio:       'Fabbrica di stelle' nel menu o doppio clic sull'icona sulla Scrivania"
echo "               (la prima volta: tasto destro -> 'Consenti avvio')."
echo "  Controllo dell'icona nella barra: xwininfo -root -tree | grep -i fabbricastelle"
