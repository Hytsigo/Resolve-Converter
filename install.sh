#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if (( EUID == 0 )); then
    echo 'Ejecuta este instalador con tu usuario, sin sudo.' >&2
    exit 1
fi
app="$HOME/.local/share/resolve-converter"
desktop="$HOME/.local/share/applications"
units="$HOME/.config/systemd/user"
services=(resolve-converter.service resolve-entrada.service)
for tool in ffmpeg ffprobe taskset notify-send lsof gio systemctl desktop-file-validate update-desktop-database; do
    command -v "$tool" >/dev/null || { echo "Falta $tool. Consulta README.md" >&2; exit 1; }
done
/usr/bin/python3 - <<'PY'
import sqlite3, subprocess
from pathlib import Path
try:
    import gi
    gi.require_version('Gtk','4.0')
    gi.require_version('Adw','1')
    from gi.repository import Gtk, Adw
except (ImportError, ValueError):
    raise SystemExit('Instala python3-gobject, gtk4 y libadwaita. Consulta README.md.')
if Gtk.get_minor_version()<12 or Adw.get_minor_version()<5:
    raise SystemExit('Se requiere GTK 4.12+ y libadwaita 1.5+')
encoders=subprocess.check_output(['ffmpeg','-hide_banner','-encoders'],text=True)
for codec in ['libx264','libx265','dnxhd','aac','pcm_s16le']:
    if ' '+codec+' ' not in encoders:
        raise SystemExit('Falta el codificador '+codec+'. Consulta README.md.')
db=Path.home()/'.local/state/resolve-converter/jobs.sqlite'
if db.exists():
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as conn:
        if conn.execute("SELECT 1 FROM jobs WHERE status IN ('Convirtiendo','Verificando','Pausado','En cola','Cancelar') LIMIT 1").fetchone():
            raise SystemExit('Finaliza o cancela la cola antes de actualizar.')
PY
install -d "$app" "$desktop" "$units"
install -m 644 app.py engine.py check.py "$app/"
install -m 644 "${services[@]}" "$units/"
cat > "$desktop/org.resolveconverter.App.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Resolve Converter
Comment=Preparar vídeos para DaVinci Resolve y exportar MP4
Exec=/usr/bin/python3 "$app/app.py"
Icon=video-x-generic
Terminal=false
Categories=AudioVideo;Video;
Keywords=DaVinci;DNxHR;MP4;iPhone;convertir;vídeos;
EOF
desktop-file-validate "$desktop/org.resolveconverter.App.desktop"
update-desktop-database "$desktop"
systemctl --user daemon-reload
systemctl --user enable "${services[@]}"
systemctl --user restart "${services[@]}"
systemctl --user is-active "${services[@]}"
echo 'Busca Resolve Converter en el menú de aplicaciones o ejecuta:'
echo '/usr/bin/python3 "$HOME/.local/share/resolve-converter/app.py"'
