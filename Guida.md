# Victus Pulse per CachyOS

Per installare, aggiornare o rimuovere Pulse segui il [README](README.md).

## Uso

- **Panoramica** aggiorna i sensori ogni due secondi. Il grafico rappresenta l'utilizzo percentuale. Il trattino indica un dato assente. Se la RTX è sospesa l'app evita di interrogarla. La rete somma le interfacce Ethernet e Wi-Fi. Le velocità disco sono aggregate.
- Scegli prima l'energia Linux e poi, se necessario, il profilo termico HP. Il demone energetico, KDE o Victus Control possono cambiare il profilo in seguito. I pulsanti evidenziano lo stato letto dal sistema. Le impostazioni non vengono annullate alla chiusura. Per tornare alla gestione del firmware scegli **Automatiche**. Evita modifiche simultanee da più app.
- **Processi** mostra i primi 60 processi dell'utente per CPU o memoria. Lascia passare due letture per la percentuale CPU. La priorità agisce sul thread principale, con conferma, aumentando nice di 5 fino a 19. Per ripristinarla può servire riavviare il programma.
- **Giochi** avvia i giochi della libreria Steam principale. Per usare le opzioni generate, copiale nelle proprietà del titolo su Steam prima di avviarlo. Conserva le opzioni precedenti. Il pulsante di avvio usa quelle già salvate da Steam. Verifica la compatibilità dell'overlay con il singolo gioco.
- **Sistema** mostra i picchi e il rapporto fra capacità a piena carica e capacità di progetto. Esporta CSV prima della chiusura per conservare fino a 1.800 letture. Nel CSV fan 0 indica Massime, 2 indica Automatiche. Rete 1 indica alimentatore collegato.

## Confronto con OMEN Gaming Hub

Riferimenti HP per Windows: [note della build 1101.2311.2.0 del 16 novembre 2023](https://gaminghub.omen.com/documents/static/ReleaseNotes/index.html?theme=white), [guida alle funzioni](https://support.hp.com/ee-en/document/ish_3912817-3737596-16) e [controlli termici](https://support.hp.com/my-en/document/ish_4052969-4031879-16). La build è un riferimento storico. Il confronto è documentale e non certifica la parità con la versione attuale dello Store. La disponibilità delle funzioni HP varia per modello.

| Funzione HP | Copertura su questo Victus |
|---|---|
| System Vitals | CPU, RTX, RAM, VRAM, ventole, temperature e rete. In più CSV, picchi e dati NVMe. |
| Performance Control | Profili HP Silenzioso, Fresco, Bilanciato e Prestazioni. Anche tre profili energetici Linux. Nessuna equivalenza garantita fra i limiti di potenza di Windows e Linux. |
| Fan Control | Auto e Max, due tachimetri. Il driver hp-wmi non espone fan1_target o fan2_target. Non ci sono curve RPM manuali. |
| Optimizer | Priorità manuale e opzioni GameMode. Nessuna sospensione automatica dei servizi o pulizia dei file. |
| Network Booster | Solo traffico aggregato, senza priorità di rete per applicazione. |
| Graphics Switcher | Offload per gioco con prime-run. Nessun cambio MUX globale. |
| Libreria e overlay | Steam principale e configurazione MangoHud. |
| Illuminazione e tuning | Nessun comando RGB, overclock, undervolt o limite di ricarica. Il cursore regola lo schermo interno. |

## Ambiente e verifiche

HP 15-fa1xxx, scheda 8BB1, BIOS F.20, i5-13500H, RTX 4050, CachyOS KDE Wayland. Usa Python di sistema, PyQt6, psutil, busctl, power-profiles-daemon, KDE PowerDevil e nvidia-smi. Il servizio victusd è facoltativo. Per i giochi usa Steam, prime-run, GameMode e MangoHud installati.

## Wallpaper e aspetto

**Wallpaper** carica sei immagini promozionali dai server www.hp.com, sezione OMEN, al primo accesso (richiede python-requests). Le conserva in ~/.local/share/victus-pulse/sfondi per l'uso offline. Passa il puntatore su una miniatura per vedere la fonte. La selezione è fissa. Aggiorna rilegge i file e ritenta i download mancanti. Non è il feed della Galleria Windows, per il quale non è stata trovata un'interfaccia pubblica verificabile.

**Collega cartella Hub** legge i file JPG, PNG e WebP nella cartella scelta, senza modificarli. Seleziona quella con le immagini già salvate da Gaming Hub. **I miei wallpaper** usa la sottocartella Wallpapers di Immagini. I preferiti memorizzano percorsi, quindi i file devono rimanere accessibili.

Doppio clic per ingrandire. Seleziona Riempi, Adatta o Estendi e premi **Applica al desktop** per inviare il file a Plasma con plasma-apply-wallpaperimage. L'app non conserva una copia dello sfondo precedente. Il comando è stato provato su un bus isolato, senza modificare la sessione KDE reale.

**Aspetto** permette di scegliere il colore e di visualizzare nei grafici CPU e GPU la temperatura con scala da 0 a 100 °C (indicatore ↗). La modalità in primo piano vale per la sessione corrente e dipende dal comportamento di KWin. Colore, grafici, cartella e preferiti sono salvati in ~/.config/VictusPulse/Desktop.conf.

## Pannello rapido KDE

Fai clic sinistro sulla V rossa di **Victus Pulse** nel vassoio di sistema. Se Plasma la nasconde, apri le icone aggiuntive. Il pannello aggiorna ogni due secondi CPU, GPU, RAM, temperatura SSD, batteria e giri delle ventole. I pulsanti evidenziati mostrano le modalità attive. I comandi per le ventole e il profilo HP hanno effetto sul computer. I quattro comandi Stile modificano solo il colore di Pulse.

Chiudi il pannello con Esc o facendo clic fuori. Usa **Apri app** per la finestra principale. Con il tray disponibile, la X della finestra principale lascia attivi campionamento e cronologia. Per terminare, clic destro sull'icona e **Esci**. Salva il CSV prima di uscire se vuoi conservare lo storico.

Per partire direttamente nel vassoio esegui `./pulse.py --tray`. Non viene configurato l'avvio automatico. Se la nuova versione è già attiva, il lancio successivo riapre la finestra esistente. Su KDE Wayland viene preferito XWayland per posizionare il pannello accanto al puntatore.

## Uso su altri HP Victus e OMEN

Estrai tutto lo ZIP, apri un terminale nella cartella che contiene installa.sh ed esegui `bash installa.sh` come utente normale. Il programma di installazione controlla le dipendenze principali. Per un altro PC CachyOS servono Python, python-pyqt6 e python-psutil. Per il tray KDE con coordinate usa python-dbus, per i contenuti HP python-requests e per il nome della GPU pciutils. L'installazione non cambia permessi di sistema, driver o impostazioni del BIOS.

All'avvio Pulse rileva modello, scheda, BIOS, processore, GPU, batteria e display interno. **Sistema** elenca i controlli disponibili. Vengono ricontrollati i servizi ogni 30 secondi. I pulsanti disabilitati indicano funzioni che non risultano utilizzabili. Le letture dipendono dai driver e i trattini indicano dati mancanti. La GPU mostrata è una sola, con preferenza per NVIDIA, poi AMD e Intel. I dati NVIDIA richiedono nvidia-smi, gli altri dipendono dalle interfacce DRM e hwmon del kernel. I dati della CPU vengono cercati in coretemp, k10temp, zenpower o cpu_thermal.

Pulse usa il servizio dev.radhey.VictusControl1 quando presente. Se manca, usa le interfacce del kernel e, dove necessario, chiede autorizzazione tramite Polkit. Su un desktop o su un portatile non supportato alcune funzioni possono restare in sola lettura. I profili energetici Linux richiedono powerprofilesctl e un servizio compatibile.

Nella sezione **Aspetto**, sui portatili, puoi scegliere un profilo Linux per quando colleghi l'alimentatore e uno per quando passi a batteria. Entrambi partono da “Nessuna modifica”. La regola viene eseguita solo al cambio di alimentazione rilevato con l'app attiva, anche nel vassoio. Non cambia profilo all'avvio. KDE o il servizio energetico possono modificare successivamente il profilo.

Finestra e tray condividono un processo. **Esci** dal menu del vassoio chiude entrambi. La X nasconde solo la finestra se il tray è attivo. Su KDE con python-dbus e XWayland il pannello usa il punto di attivazione inviato da Plasma, con apertura dal bordo inferiore della barra in alto. Resta entro lo schermo se l'icona è vicina a un angolo. Se la barra è in basso, si apre verso l'alto. Con il tray Qt di riserva viene usata la posizione del puntatore.

Prove fisiche eseguite su Victus 15-fa1xxx. Rilevamento AMD e desktop senza batteria verificati con dati simulati. La compatibilità di ogni singolo modello OMEN dipende dall'hardware.

## Curve HP

Le modalità **Automatiche** e **Ripristina Auto HP** affidano le ventole al firmware secondo il profilo attivo. Nella pagina Curve HP, le misure di CachyOS raggruppano i campioni in Auto per temperatura CPU e profilo. Le medie degli RPM delle due ventole non determinano le soglie originali. Il firmware può tener conto di altri sensori e del tempo trascorso. Su 8BB1 con BIOS F.20 il driver installato espone Auto e Max senza target RPM individuali.

### Lettura facoltativa da Windows

1. Copia LeggiCurveHP.ps1 dal pacchetto in una cartella scrivibile sullo stesso PC con Windows avviato direttamente sull'hardware. Una VM Windows non ha normalmente accesso al firmware HP dell'host.
2. In OMEN Gaming Hub seleziona Bilanciato con ventole Auto. Da PowerShell nella cartella dello script esegui `.\LeggiCurveHP.ps1 -Profilo Bilanciato`. Ripeti con Prestazioni e `.\LeggiCurveHP.ps1 -Profilo Prestazioni` se disponibile. Il parametro etichetta la lettura, non cambia il profilo.
3. Porta i CSV generati su CachyOS e scegli **Curve HP → Importa tabella Windows**. L'app verifica identificativo scheda e versione BIOS e conserva le copie per le sessioni successive.

Lo script usa la richiesta di lettura HP WMI 0x2F con risposta di 128 byte e due ventole. Richiede che il BIOS e Windows la espongano. Non è stato eseguito su Windows. Alcuni firmware possono restituire la stessa tabella per più profili o non restituirla affatto. Il file riporta valori BIOS grezzi, senza presupporre che rappresentino RPM, percentuali o l'intera logica di OMEN Gaming Hub. L'importazione serve alla consultazione e non programma le ventole. Nessuna tabella viene scritta nel BIOS.

Riferimenti tecnici: [OmenMon FanTable](https://omenmon.github.io/cli.html) e [HP Performance Control](https://support.hp.com/au-en/document/ish_4052969-4031879-16).


## Accesso rapido alle ventole e ai profili HP

In **Sistema → Autorizza ventole e profili HP** conferma una volta l'installazione in KDE. Il gruppo locale victus deve esistere e includere l'utente. Da quel momento i processi degli utenti del gruppo nella sessione locale attiva possono chiedere al programma dedicato di scegliere Automatiche o Massime, oppure Silenzioso, Fresco, Bilanciato e Prestazioni se disponibili. Vale per la finestra principale e il tray. Le ventole manuali a RPM individuali non sono previste.

Il programma installato in /usr/local/lib/victus-pulse/hp-control è di proprietà di root. La regola /etc/polkit-1/rules.d/49-victus-pulse.rules autorizza solo quel programma tramite pkexec. I permessi dei file in sysfs restano invariati. Non vengono memorizzate password. Il comando **Sistema → Revoca accesso rapido HP** rimuove programma e regola dopo autenticazione. Usalo prima di disinstallare Pulse.

Senza accesso rapido e senza victusd, il servizio energetico Linux permette di cambiare Bilanciato e Prestazioni e, sulla scheda 8BB1 verificata, Silenzioso tramite Risparmio. In questo caso cambia anche il profilo energetico Linux. Gli altri comandi protetti richiedono una conferma di KDE per tee. Se il servizio victusd è presente, resta prioritario.

Riferimento per l'autorizzazione: [manuale Polkit di pkexec](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html).

## Wallhaven

Apri **Wallpaper → Wallhaven** per sfogliare le immagini SFW tramite l'[API pubblica](https://wallhaven.cc/help/api). Scrivi una ricerca, scegli l'ordinamento e premi Invio o **Cerca**. Le frecce cambiano pagina. **wallhaven.cc ↗** apre il sito, **Fonte ↗** apre la pagina dell'immagine selezionata.

Le ricerche vengono inviate a Wallhaven senza chiave personale. Per ogni pagina sono caricate fino a 24 miniature. **Scarica**, **Anteprima**, **Preferito** e **Applica al desktop** salvano l'originale in Immagini/Wallpapers se manca. Lo ritrovi anche in **I miei wallpaper**. Togliere una stella lascia il file sul disco. Per cambiare lo sfondo scegli **Applica al desktop**. Il limite per un singolo download è 50 MiB. La disponibilità dipende dal servizio e dal formato dell'immagine.
