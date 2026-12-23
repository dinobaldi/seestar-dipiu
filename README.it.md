# Seestar dipiù – nelle foto c'è di più

**[English](README.md)**

Hai una striscia di satellite nelle foto del tuo Seestar o di un altro telescopio intelligente? Questo programma guarda le singole pose e ti dice **chi era**: satelliti, stadi di razzi, rottami, e in più gli asteroidi e le comete note nel campo.

La storia, con i ritrovamenti più belli: **[Nelle foto c'è di più](https://dinobaldi.github.io/nottola/dipiu/#it)**.

## Cosa serve
- Le **singole pose FITS** del tuo telescopio (grezze o calibrate, non la somma finale): vedi [quali](#quali-telescopi). Con un Seestar, attiva nell'app il salvataggio delle singole pose. Vanno bene anche i file del Seestar ripresi con N.I.N.A.
- **Python 3.10 o successivo** su Windows, macOS o Linux: [python.org/downloads](https://www.python.org/downloads/).
- Internet, per i cataloghi. Non servono account né scheda video.

## Quali telescopi
Focale, dimensione dei pixel, sensore e schema dei colori sono letti da ogni file, e la scala vera è misurata sulle stelle.

| Telescopio | Che cosa abbiamo provato |
|---|---|
| Seestar S50 | il nostro archivio, 14.828 pose |
| Seestar S30 | 39 pose vere: 38 risolte, strisce trovate. Il luogo nei file era alterato per riservatezza, quindi non si è potuto provare a dare un nome ai satelliti |
| Seestar S30 Pro | 60 pose vere, tutte risolte: riconosciuti OneWeb-0136 e Cosmos 2532 |
| Celestron Origin | 19 pose vere, tutte risolte, trovata una striscia debole. Nei file manca il luogo: usa `--lat` e `--lon` |
| Seestar S50 Pro | solo pose simulate |
| Dwarf, Vespera e altri | mai provati. Possono funzionare se le pose sono FITS di un sensore a colori (Bayer) e contengono data e coordinate del cielo |

Se mancano focale o dimensione dei pixel, indicale tu: `--focale 150 --pixel 2.9`. Se l'ora nei file non è UTC e non è segnalato, aggiungi per esempio `--fuso +0100`.

## Cerchiamo le tue pose
**Hai un S50 Pro, un Dwarf, un Vespera o un altro telescopio smart?** Con una ventina di pose vere e consecutive possiamo farci funzionare il programma. Meglio ancora se in una c'è una striscia.

1. Scarica il programma (vedi sotto) e fai doppio clic su `condividi.bat` in Windows, oppure scrivi `bash avvia.sh condividi` su macOS e Linux. Trascina nella finestra la cartella delle pose.
2. Nella cartella `risultati` nasce `pose_da_condividere.zip`: 20 pose **senza il luogo, i numeri di serie e i nomi dei file**. Gli originali non vengono modificati. Restano data, ora e coordinate del cielo, perché servono.
3. Carica lo zip su un servizio che ti piace (Google Drive, Dropbox, WeTransfer...), poi [apri una segnalazione](../../issues/new/choose) con il link e il modello del telescopio.

Le segnalazioni sono pubbliche: chiunque può aprire il link, e il servizio può mostrare il tuo nome. Usiamo le pose solo per le prove e non le ripubblichiamo senza chiedertelo. Non mandare i file originali: di solito contengono la tua posizione esatta.

Se hai solo provato il programma, racconta com'è andata: aiuta anche quello.

## Come si usa
1. Scarica: pulsante verde **Code** → **Download ZIP**, poi scompatta.
2. Avvia. La prima volta installa ciò che gli serve, nella sua cartella.
   - **Windows**: doppio clic su `avvia.bat`.
   - **macOS e Linux**: apri un terminale nella cartella e scrivi `bash avvia.sh` (su Debian/Ubuntu può servire prima `sudo apt install python3-venv`).
3. Trascina nella finestra la cartella delle pose e premi Invio. Alla fine il rapporto si apre nel browser.

Una notte di circa 700 pose ha richiesto da 1 a 4 minuti sui nostri computer, più lo scaricamento delle orbite dei satelliti di quella data, che può richiedere diversi minuti. Se lo interrompi, riparte dalla prima notte non finita. Le foto vengono solo lette, mai modificate.

Da riga di comando:

```
bash avvia.sh elenco   CARTELLA                    # solo l'elenco delle notti
bash avvia.sh analizza CARTELLA --solo "M 31"      # solo le cartelle con M 31 nel nome
bash avvia.sh analizza CARTELLA --lat 45.0 --lon 9.0
```

Su Windows usa `avvia.bat` al posto di `bash avvia.sh`. `--lat` e `--lon` servono solo se nei file manca il luogo di osservazione (`SITELAT`, `SITELONG`).

## Cosa ottieni
Nella cartella `risultati`, `rapporto.html`: una pagina con **una scheda per ogni oggetto**. Foto a colori con la striscia, che cos'è, data di lancio, quota e distanza al momento del passaggio, orbita, e i link per cercarne la storia. Per gli asteroidi c'è l'animazione del movimento fra le stelle. Per condividerla, tieni accanto la cartella `img`.

Ci sono anche `strisce.csv` (la tabella) e un file JSON per ogni notte. Quanto è sicuro il riconoscimento:

- **identificato**: posizione, direzione e orario corrispondono a un solo satellite.
- **probabile**: corrisponde, ma con qualche dubbio.
- **ignoto**: nessuna corrispondenza. Spesso sono aerei, riflessi, stelle mosse; ogni tanto un vero mistero. Guarda l'immagine prima di crederci.

Come controllo, ogni striscia è confrontata anche con il cielo di mezz'ora prima e mezz'ora dopo: lì le corrispondenze devono essere quasi zero. Sul nostro archivio (14.828 pose, 67 strisce vere) sono state 0 su 414.

## Limiti
- Trova solo asteroidi già in catalogo. Per cercarne di sconosciuti c'è [SpacePixels](https://github.com/ppissias/SpacePixels), gratuito e molto più completo.
- I satelliti riservati non sono nei cataloghi pubblici.
- Per alcune date il catalogo delle orbite può non rispondere: rilancialo più tardi, rifà solo le notti incomplete.

## Riservatezza
In rete vanno solo coordinate del cielo, date e numeri di catalogo dei satelliti trovati, mai il luogo di osservazione, che non è scritto nemmeno nel rapporto. Il rapporto riporta però la tua distanza da ogni satellite. Attenzione però a condividere i tuoi file FITS: di solito lo contengono.

## Fonti dei dati
Orbite dei satelliti: [SatChecker](https://satchecker.cps.iau.org/) (IAU CPS). Asteroidi e comete: [SkyBoT](https://ssp.imcce.fr/webservices/skybot/) (IMCCE). Stelle: [Gaia](https://www.cosmos.esa.int/gaia) (ESA). Calcoli: [Skyfield](https://rhodesmill.org/skyfield/), [sgp4](https://pypi.org/project/sgp4/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/). Sono servizi gratuiti: non tempestarli di richieste.

Pose vere usate per le prove, tutte CC BY 4.0 su Zenodo: [Seestar S30](https://zenodo.org/records/17843622), [Seestar S30 Pro](https://zenodo.org/records/22970298), [Celestron Origin](https://zenodo.org/records/23896478). Grazie agli autori per averle condivise.

## Prova
`.venv/bin/python prova.py` (Windows: `.venv\Scripts\python prova.py`) disegna pose finte di cinque telescopi con un satellite inventato e controlla che venga riconosciuto, senza rete.

di Dino Baldi – [licenza MIT](LICENSE). Non affiliato a ZWO, Celestron, DwarfLab o Vaonis.
