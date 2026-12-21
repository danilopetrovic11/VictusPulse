#!/usr/bin/bash
set -eu
cd "$(dirname "$0")"
if ! /usr/bin/python -c 'import psutil,PyQt6.QtWidgets,PyQt6.QtNetwork,PyQt6.QtSvg' 2>/dev/null; then
    echo 'Pulse needs Python, PyQt6, Qt SVG and psutil. See the CachyOS package list in the README.' >&2
    exit 1
fi
if ! /usr/bin/python -c 'import dbus.mainloop.glib' 2>/dev/null; then
    echo 'Install python-dbus for precise KDE tray positioning.' >&2
fi
if ! /usr/bin/python -c 'import requests' 2>/dev/null; then echo 'Install python-requests to browse HP and Wallhaven wallpapers.' >&2; fi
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
Comment=Check temperatures and adjust fan speeds on HP Victus and OMEN PCs
Exec=/usr/bin/python "$dest/pulse.py"
Icon=$dest/pulse.svg
Categories=System;Monitor;
Terminal=false
StartupNotify=true
DESK
# HP WMI reports the OMEN button as KEY_PROG2 (Qt Launch2).
launch2=16777380
accel=(busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel)
action=(4 it.victuspulse.desktop _launch 'Victus Pulse' 'Victus Pulse')
omen_key_free() {
    [[ "$("${accel[@]}" globalShortcutAvailable '(ai)s' 1 "$launch2" '' 2>/dev/null)" == 'b true' ]]
}

use_omen_key() {
    grep -Eiq 'victus|omen' /sys/class/dmi/id/product_name 2>/dev/null || return 1
    command -v kreadconfig6 >/dev/null || return 1
    local saved
    saved=$(kreadconfig6 --file kglobalshortcutsrc --group services --group it.victuspulse.desktop --key _launch --default unset) || return 1
    # Keep custom shortcuts, including an explicitly disabled binding.
    [[ "$saved" == 'Launch (2)' ]] && return 0
    [[ "$saved" == unset ]] || return 1
    omen_key_free || [[ "$("${accel[@]}" shortcutKeys as "${action[@]}" 2>/dev/null)" == "a(ai) 1 4 $launch2 0 0 0" ]]
}

omen_key=false
if use_omen_key; then
    echo 'X-KDE-Shortcuts=Launch (2)' >> "$apps/it.victuspulse.desktop"
    omen_key=true
fi
if command -v desktop-file-validate >/dev/null; then desktop-file-validate "$apps/it.victuspulse.desktop"; fi
if command -v kbuildsycoca6 >/dev/null; then kbuildsycoca6 --noincremental; fi

# Plasma may only discover the new default at login. Activate it now if still free.
if $omen_key && omen_key_free; then
    # KGlobalAccel flags 6 = SetPresent | NoAutoloading.
    if ! { "${accel[@]}" doRegister as "${action[@]}" &&
           "${accel[@]}" setShortcutKeys 'asa(ai)u' "${action[@]}" 1 1 "$launch2" 6 >/dev/null; }; then
        echo 'Sign out and back in to activate the OMEN key.' >&2
    fi
fi
