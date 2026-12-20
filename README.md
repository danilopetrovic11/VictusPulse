# Victus Pulse

An English-language control panel for HP Victus and OMEN computers running **CachyOS with KDE Plasma 6**. Monitor temperatures, CPU and GPU load, memory, battery health and fan speeds. Use the system tray to switch thermal profiles or select Auto and Max fan modes on supported hardware.

[User guide](Guide.md) · [Installation](#installation) · [Optional quick access](#optional-quick-access) · [Troubleshooting](#troubleshooting)

Victus Pulse is independent of HP. It has been tested on a Victus 15-fa1xxx with board 8BB1 and BIOS F.20. AMD and desktop detection were tested with simulated data. Available controls depend on your firmware and drivers.

## Installation

### 1. Install dependencies

Open Konsole on CachyOS. This command uses your distribution's repositories and may upgrade other system packages. Review the proposed changes before confirming.

```bash
sudo pacman -Syu --needed git python python-pyqt6 qt6-svg python-psutil python-requests python-dbus pciutils
```

KDE integration uses Plasma, PowerDevil and an active Polkit agent. Linux power profiles require `powerprofilesctl` and a compatible service. NVIDIA readings require `nvidia-smi`. Steam, GameMode and MangoHud are optional.

### 2. Download and install

```bash
git clone https://github.com/danilopetrovic11/VictusPulse.git
cd VictusPulse
bash install.sh
```

You can also select **Code → Download ZIP** on GitHub, extract the archive and run `bash install.sh` in the folder containing the script.

Run the installer as your regular user. It copies Pulse to `~/.local/share/victus-pulse` and adds a KDE application menu entry. The basic installation leaves hardware permissions unchanged.

### 3. Start Pulse

Search for **Victus Pulse** in the KDE application menu or launch it from a terminal.

```bash
/usr/bin/python "$HOME/.local/share/victus-pulse/pulse.py"
```

Open **System** to check available controls. **Overview** updates every two seconds. A dash indicates a missing reading. Add `--tray` to the launch command to start in the system tray.

## Optional quick access

If KDE asks for a password every time you change the fan mode, you can authorize a dedicated helper. Review [configure-hp](configure-hp) first. Any process running as a member of the local `victus` group in an active local session can then request Auto or Max fan mode and any of the four supported HP profiles without another password prompt.

1. Run `getent group victus`. If the group exists, check its members and any other permissions it grants. If it is missing, create it with `sudo groupadd --system victus`.
2. Run `id -nG`. If the output does not include `victus`, run `sudo usermod -aG victus "$USER"`, sign out of KDE and sign back in.
3. In **System → Authorize HP fans and profiles**, approve the KDE prompt. Pulse installs a root-owned helper and a dedicated Polkit rule. See [permissions and limits](Guide.md#hp-quick-access) for details.

To restore the usual authentication prompts, choose **System → Revoke HP quick access**. If you already use `victusd`, Pulse gives that service priority.

## Troubleshooting

| Symptom | What to check |
|---|---|
| HP controls are disabled | Check **System**. The driver must expose the controls and the firmware must support them. |
| The profile changes when you unplug the charger | Check the rules in **Appearance** and KDE power settings. |
| Pulse keeps running when you close the window | Right-click the tray icon and choose **Quit**. |
| You want the firmware to manage cooling again | Select **Auto** before quitting. Hardware settings may stay active after Pulse closes. |

## Updating

Export any sensor history you want to keep, then select **Quit** in the tray. Run these commands in the cloned repository and reopen Pulse.

```bash
git pull --ff-only
bash install.sh
```

If the helper changes, revoke and re-enable quick access to update the system copy. Existing settings and fan tables from the Italian version remain compatible. The English version uses English column names for new sensor CSV exports.

## Uninstalling

Revoke quick access first if you enabled it. Quit Pulse from the tray, then remove the application files. The following commands also remove cached HP images inside the app folder. Downloaded wallpapers in your Pictures folder and CSV files exported elsewhere remain in place.

```bash
rm -f -- "$HOME/.local/share/applications/it.victuspulse.desktop"
rm -rf -- "$HOME/.local/share/victus-pulse"
```

Preferences remain in `~/.config/VictusPulse/Desktop.conf`. If you joined the group solely for Pulse, you can remove your membership with `sudo gpasswd -d "$USER" victus`.
