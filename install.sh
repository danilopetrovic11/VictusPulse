#!/usr/bin/bash
set -eu
cd "$(dirname "$0")"
if ! /usr/bin/python -c 'import psutil,PyQt6.QtWidgets,PyQt6.QtNetwork,PyQt6.QtSvg' 2>/dev/null; then
    echo 'Missing dependencies. On CachyOS, install python-pyqt6 and python-psutil.' >&2
    exit 1
fi
if ! /usr/bin/python -c 'import dbus.mainloop.glib' 2>/dev/null; then
    echo 'Install python-dbus for precise KDE tray positioning.' >&2
fi
if ! /usr/bin/python -c 'import requests' 2>/dev/null; then echo 'Install python-requests for online collections.' >&2; fi
dest="$HOME/.local/share/victus-pulse"
apps="$HOME/.local/share/applications"
mkdir -p "$dest" "$apps"
install -m 755 pulse.py "$dest/pulse.py"
install -m 755 configure-hp "$dest/configure-hp"
install -m 644 plasmatray.py "$dest/plasmatray.py"
install -m 644 wallhaven.py "$dest/wallhaven.py"
install -m 644 ReadHPCurves.ps1 "$dest/ReadHPCurves.ps1"
install -m 644 pulse.svg "$dest/pulse.svg"
cat > "$apps/it.victuspulse.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Victus Pulse
Comment=Performance, fans and system resources for HP Victus and OMEN
Exec=/usr/bin/python "$dest/pulse.py"
Icon=$dest/pulse.svg
Categories=System;Monitor;
Terminal=false
StartupNotify=true
DESK
if command -v desktop-file-validate >/dev/null; then desktop-file-validate "$apps/it.victuspulse.desktop"; fi
if command -v kbuildsycoca6 >/dev/null; then kbuildsycoca6 --noincremental; fi
