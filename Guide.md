# Victus Pulse user guide

See the [README](README.md) for installation, updates and removal.

## Overview

Press the **OMEN key** to open Pulse. If the window is already open, the same key brings it to the front. To change or remove the shortcut, open **System Settings → Keyboard → Shortcuts** and search for **Victus Pulse**. KDE calls the key `Launch (2)`. If another app already uses it, the installer leaves that shortcut alone.

Pulse reads the sensors every two seconds. The charts show the last two minutes of CPU, GPU and memory use. A dash indicates missing data. Pulse skips polling a suspended GPU. Network speeds combine Ethernet and Wi-Fi, and disk activity is aggregated across drives.

If you use both sets of controls, choose **Linux power mode** first. Changing it can also switch the **HP thermal profile**. Check the highlighted buttons to see which settings are active.

If a profile keeps changing on its own, check the rules in **Appearance**, then check KDE’s power settings. If you also run Victus Control, use just one app to manage the fans.

Under **Cooling**, select **Auto** to let the HP firmware control both fans or **Max** to request maximum cooling. Settings may persist after Pulse closes. The two RPM readings show actual fan speeds.

## System tray

Left-click the red V in the Plasma tray. If the icon is hidden, expand the tray. The popup shows CPU, GPU, memory, SSD temperature, battery status and both fan speeds. Fan and thermal profile controls affect the computer. The four style buttons change only the Pulse accent color.

Press Esc or click outside to dismiss the popup. **Open app** returns to the main window. With the tray active, closing the window keeps monitoring running. To stop monitoring, right-click the icon and choose **Quit Victus Pulse**. Save your readings with **Export CSV** before you quit.

To start directly in the tray, run `./pulse.py --tray` from the source directory. Pulse does not enable automatic startup. Launching it again reopens the existing window. On KDE Wayland, Pulse prefers XWayland for popup positioning. With python-dbus, Plasma supplies the activation point. The popup opens below a top panel or above a bottom panel and stays within the screen near corners. The Qt fallback uses the pointer position.

## System and sensor history

**System** shows hardware details, temperature peaks and the ratio of full battery capacity to design capacity. **Export CSV** saves up to 1,800 samples from the current session using semicolon separators. In the exported data, `fan` values 0 and 2 mean Max and Auto respectively. An `ac_power` value of 1 indicates that external power is connected. Disk read and write rates use MiB/s.

Pulse detects the device model, board, BIOS, processor, GPU, battery and internal display at startup. It checks control services every 30 seconds. Disabled buttons indicate unavailable commands. Pulse displays one GPU, preferring NVIDIA, then AMD, then Intel. NVIDIA metrics use nvidia-smi. Other GPUs use DRM and hwmon where available. CPU temperature sources include coretemp, k10temp, zenpower and cpu_thermal.

## Appearance and automatic power profiles

Choose **Red**, **Purple**, **Ice** or **Mint** as the accent color. You can keep the window on top for the current session if the window manager allows it. Switch the CPU and GPU charts to temperature to use a 0–100 °C scale. The arrow beside a temperature indicates this mode. Instantaneous readings remain visible.

On laptops, select a Linux power profile for **When plugged in** and **When on battery**. Both default to **No change**. A rule runs only when Pulse detects a power source change while running, including in the tray. Starting the app does not trigger a rule. KDE and other power services can subsequently change the profile.

Pulse stores the accent color, chart mode, linked folder, favorites and power rules in `~/.config/VictusPulse/Desktop.conf`.

## Processes and games

**Processes** lists up to 60 processes owned by your account. Sort by CPU or memory and allow two readings for CPU usage. Lowering priority increases the main thread’s nice value by 5, up to 19, after confirmation. Restoring priority may require restarting the program.

**Games** lists titles from the main Steam library. To use the generated options, open the game’s **Properties → General → Launch Options** in Steam. Save any existing options before pasting. **Launch with Steam** uses the options already saved in Steam. Check overlay compatibility for each game. NVIDIA offloading uses prime-run where available.

## Wallpaper

The HP collection downloads six promotional images from the OMEN website on first use and caches them under `~/.local/share/victus-pulse/sfondi`. Hover over a thumbnail for its source. **Refresh** rereads the fixed selection and retries missing downloads. The Windows Gaming Hub gallery is separate.

**Link Hub folder** reads JPG, PNG and WebP files from a folder of originals you saved in Gaming Hub. **My wallpapers** reads the Wallpapers subfolder in your system Pictures directory. Favorites store file paths, so keep the files accessible.

Double-click an image to preview it. Choose **Fill**, **Fit** or **Stretch**, then **Set wallpaper** to apply it through `plasma-apply-wallpaperimage`. Pulse does not back up the previous wallpaper.

### Wallhaven

Select **Wallpaper → Wallhaven** to browse SFW results from the [public API](https://wallhaven.cc/help/api). Enter a search term, choose a sort order and press Enter or **Search**. Use the arrows to change pages. **wallhaven.cc ↗** opens the site and **Source ↗** opens the selected image page.

Search queries go to Wallhaven without a personal API key. Pulse loads up to 24 thumbnails per page. **Download**, **Preview**, **Favorite** and **Set wallpaper** save the original in Pictures/Wallpapers if it is missing. Removing a favorite leaves the file on disk. Downloads are limited to 50 MiB per file.

## HP fan curves

**Auto** and **Restore HP Auto** let the firmware regulate cooling for the active profile. The CachyOS view groups automatic fan readings by CPU temperature for that profile. GPU load and firmware delays can affect the averages, so they cannot identify the original activation thresholds. On the tested 8BB1 board with BIOS F.20, the driver exposed Auto and Max without individual fan speed targets.

### Optional Windows export

1. Copy `ReadHPCurves.ps1` to a writable folder on the same physical computer running Windows. A virtual machine usually cannot access the host’s HP firmware.
2. Select Balanced and automatic fans in OMEN Gaming Hub. In PowerShell, from the script folder, run `.\ReadHPCurves.ps1 -ThermalProfile Balanced`. If available, select Performance and repeat with `.\ReadHPCurves.ps1 -ThermalProfile Performance`. The parameter labels the reading and does not change the active profile.
3. Transfer the CSV files to CachyOS. Select **HP fan curves → Import Windows table**. Pulse checks the board ID and BIOS version and keeps a copy for later sessions. It also accepts tables exported by the earlier Italian script.

The script uses HP WMI read request 0x2F and expects a 128-byte response for two fans. It has not been tested on Windows. Some firmware versions may return identical tables for multiple profiles or no table at all. The values are raw BIOS levels. Importing a table displays it for reference and does not program the fans or write to the BIOS.

Technical references include [OmenMon FanTable](https://omenmon.github.io/cli.html) and [HP Performance Control](https://support.hp.com/au-en/document/ish_4052969-4031879-16).

## HP quick access

Follow [the setup instructions](README.md#optional-quick-access) to enable this optional feature. All processes belonging to members of the local `victus` group in an active local session can request Auto or Max fan mode and the Quiet, Cool, Balanced and Performance profiles where supported. This applies to the main window and tray. Individual RPM settings are unavailable.

The root-owned helper is installed at `/usr/local/lib/victus-pulse/hp-control`. The Polkit rule at `/etc/polkit-1/rules.d/49-victus-pulse.rules` authorizes that program through [pkexec](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html). Pulse leaves sysfs permissions unchanged and stores no passwords. **System → Revoke HP quick access** removes the helper and rule after authentication. Use this before uninstalling Pulse.

Pulse prioritizes the dev.radhey.VictusControl1 service when available. Without quick access or victusd, Linux power profiles can select Balanced and Performance on compatible hardware. On the tested 8BB1 board, Power saver also selects Quiet. This changes Linux power settings too. Other protected commands require a KDE authorization prompt for tee.

## Comparison with OMEN Gaming Hub

The comparison uses HP's [Windows release notes for build 1101.2311.2.0](https://gaminghub.omen.com/documents/static/ReleaseNotes/index.html?theme=white), [feature guide](https://support.hp.com/ee-en/document/ish_3912817-3737596-16) and [thermal control guide](https://support.hp.com/my-en/document/ish_4052969-4031879-16). The reference build dates from November 2023. Features vary by model and may differ in newer Windows releases.

| HP feature | Victus Pulse on the tested laptop |
|---|---|
| System Vitals | CPU, RTX GPU, RAM, VRAM, fans, temperatures, network, NVMe, peaks and CSV export |
| Performance Control | Four HP thermal profiles and three Linux power modes. Windows and Linux power limits may differ. |
| Fan Control | Auto, Max and two RPM readings. The driver lacks fan1_target and fan2_target. |
| Optimizer | Manual process priority and GameMode options. No automatic service suspension or file cleanup. |
| Network Booster | Aggregate traffic only, without per-app network prioritization |
| Graphics Switcher | Per-game GPU offload with prime-run. No global MUX switching. |
| Library and overlay | Primary Steam library and MangoHud launch options |
| Lighting and tuning | Internal display brightness only. No RGB controls, overclocking, undervolting or charge limit. |

Physical tests used a Victus 15-fa1xxx with board 8BB1, BIOS F.20, Core i5-13500H and RTX 4050 on CachyOS KDE Wayland. Detection on AMD and battery-free desktop systems was tested with simulated data. Other OMEN models depend on their drivers and firmware.
