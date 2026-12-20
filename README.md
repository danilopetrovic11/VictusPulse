# Victus Pulse

Pannello di controllo in italiano per portatili HP Victus e OMEN con **CachyOS e KDE Plasma 6**. Mostra temperature, carico, memoria, batteria e giri delle ventole. Dal vassoio di sistema puoi cambiare profilo termico e selezionare ventole automatiche o massime sui modelli compatibili.

Progetto indipendente da HP. Provato su un Victus 15-fa1xxx con scheda 8BB1 e BIOS F.20. Le funzioni disponibili dipendono dal firmware e dai driver. Il rilevamento su AMD e desktop è stato provato con dati simulati.

[Guida alle funzioni](Guida.md) · [Accesso rapido](#accesso-rapido-facoltativo) · [Risoluzione dei problemi](#risoluzione-dei-problemi)

## Installazione su CachyOS

### 1. Installa le dipendenze

Apri Konsole. Il comando usa i repository della distribuzione e può aggiornare anche il resto del sistema. Controlla l'elenco delle modifiche prima di confermare.

```bash
sudo pacman -Syu --needed git python python-pyqt6 qt6-svg python-psutil python-requests python-dbus pciutils
```

Per le funzioni di KDE servono Plasma, PowerDevil e un agente Polkit attivo. I profili energetici Linux richiedono `powerprofilesctl` e un servizio compatibile. Le letture NVIDIA richiedono `nvidia-smi`. Steam, GameMode e MangoHud sono facoltativi.

### 2. Scarica e installa Pulse

```bash
git clone https://github.com/danilopetrovic11/VictusPulse.git
cd VictusPulse
bash installa.sh
```

In alternativa, usa **Code → Download ZIP**, estrai l'archivio e lancia `bash installa.sh` dalla cartella che contiene lo script.

Esegui l'installer come utente normale. Copia l'app in `~/.local/share/victus-pulse` e crea la voce del menu KDE. L'installazione di base non modifica le autorizzazioni hardware.

### 3. Avvia e verifica

Cerca **Victus Pulse** nel menu di KDE oppure avvia da terminale.

```bash
/usr/bin/python "$HOME/.local/share/victus-pulse/pulse.py"
```

Apri **Sistema** e verifica i controlli disponibili. In **Panoramica** le letture si aggiornano ogni due secondi. Un trattino indica un dato non disponibile. Per partire nel vassoio aggiungi `--tray` al comando.

## Accesso rapido facoltativo

Se KDE chiede la password a ogni cambio di ventole, puoi autorizzare il controllo rapido. Prima leggi [configura-hp](configura-hp). L'autorizzazione riguarda tutti i processi degli utenti del gruppo locale `victus` con una sessione locale attiva. Consente di scegliere Auto o Massime e i profili HP supportati tra Silenzioso, Fresco, Bilanciato e Prestazioni.

1. Controlla il gruppo con `getent group victus`. Se esiste già, verifica chi ne fa parte e per quali altri permessi è usato. Se manca, crealo con `sudo groupadd --system victus`.
2. Se `id -nG` non mostra il gruppo, esegui `sudo usermod -aG victus "$USER"`, termina la sessione KDE e accedi di nuovo.
3. In **Sistema → Autorizza ventole e profili HP** conferma la richiesta di KDE. L'app installa un programma di controllo di proprietà di root e una regola Polkit dedicata. Percorsi e limiti sono nella [guida](Guida.md#accesso-rapido-alle-ventole-e-ai-profili-hp).

Per tornare alle autorizzazioni standard scegli **Sistema → Revoca accesso rapido HP**. Se usi già `victusd`, Pulse dà la precedenza a quel servizio.

## Risoluzione dei problemi

| Sintomo | Verifica |
|---|---|
| Pulsanti HP disabilitati | Controlla **Sistema**. Il driver HP deve esporre i comandi e il firmware deve supportarli. |
| Profilo cambiato dopo aver scollegato il cavo | Controlla le regole in **Aspetto** e la gestione energetica di KDE. |
| L'app resta attiva alla chiusura | Clic destro sull'icona nel vassoio e scegli **Esci**. |
| Preferisci il controllo del firmware | Seleziona **Automatiche** prima di uscire. Le impostazioni hardware possono restare attive dopo la chiusura. |

## Aggiornamento

Esporta l'eventuale cronologia CSV e scegli **Esci** nel tray. Dal clone Git esegui i comandi seguenti e riapri Pulse.

```bash
git pull --ff-only
bash installa.sh
```

Se è cambiato `configura-hp`, revoca e riattiva l'accesso rapido per aggiornare anche il programma di sistema.

## Disinstallazione

Prima revoca l'accesso rapido se lo avevi attivato. Poi esci dal tray e rimuovi i file dell'app. Questi comandi eliminano anche la cache delle immagini HP nella cartella dell'app. Le immagini salvate in Immagini/Wallpapers e i CSV esportati restano al loro posto.

```bash
rm -f -- "$HOME/.local/share/applications/it.victuspulse.desktop"
rm -rf -- "$HOME/.local/share/victus-pulse"
```

Le preferenze restano in `~/.config/VictusPulse/Desktop.conf`. Se hai aggiunto il tuo utente al gruppo solo per Pulse, puoi rimuovere l'appartenenza con `sudo gpasswd -d "$USER" victus`.
