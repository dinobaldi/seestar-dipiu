# Seestar dipiù – there's more in the pictures

**[Italiano](README.it.md)**

Have a satellite trail in the pictures of your Seestar or another smart telescope? This program goes through the single sub-frames and tells you **who it was**: satellites, rocket stages, debris, plus the known asteroids and comets in the field.

The story behind it, with the best finds: **[There's more in the pictures](https://dinobaldi.github.io/nottola/dipiu/#en)**.

## What you need
- The **single FITS sub-frames** of your telescope (raw or calibrated, not the final stack): see [which ones](#which-telescopes). On a Seestar, turn on saving of individual frames in the app. Seestar files taken with N.I.N.A. work too.
- **Python 3.10 or later** on Windows, macOS or Linux: [python.org/downloads](https://www.python.org/downloads/).
- An internet connection for the catalogues. No account and no graphics card needed.

## Which telescopes
Focal length, pixel size, sensor and colour pattern are read from each file, and the true scale is measured on the stars.

| Telescope | What we tested |
|---|---|
| Seestar S50 | our own archive, 14,828 frames |
| Seestar S30 | 39 real frames: 38 solved, trails found. Their observing site was altered for privacy, so naming satellites could not be tested |
| Seestar S30 Pro | 60 real frames, all solved: OneWeb-0136 and Cosmos 2532 recognised |
| Celestron Origin | 19 real frames, all solved, one faint trail found. No observing site in the files: use `--lat` and `--lon` |
| Seestar S50 Pro | simulated frames only |
| Dwarf, Vespera and others | never tested. They may work if the frames are FITS with a colour (Bayer) sensor, and contain date and sky coordinates |

If focal length or pixel size are missing, give them yourself: `--focale 150 --pixel 2.9`. If the time in your files is not UTC and they do not say so, add for instance `--fuso +0100`.

## Help wanted: your frames
**Do you have an S50 Pro, a Dwarf, a Vespera or any other smart telescope?** With about twenty real consecutive frames we can make the program work on it. Even better if one of them has a trail.

1. Download the program (see below) and double-click `condividi.bat` on Windows, or type `bash avvia.sh condividi` on macOS and Linux. Drag the folder with your frames into the window.
2. It creates `pose_da_condividere.zip` in the `risultati` folder: 20 frames **without your location, serial numbers or file names**. Your originals are not changed. Date, time and sky coordinates stay, because they are needed.
3. Upload the zip to a service you like (Google Drive, Dropbox, WeTransfer...), then [open an issue](../../issues/new/choose) with the link and the telescope model.

Issues are public, so anyone can follow the link, and the service may show your name. We use the frames only for testing and never republish them without asking you. Please do not send the original files: they usually contain your exact position.

If you just tried the program, tell us how it went: that helps too.

## How to use it
1. Download: green **Code** button → **Download ZIP**, then unzip it.
2. Start it. The first time it installs what it needs, in its own folder.
   - **Windows**: double-click `avvia.bat`.
   - **macOS and Linux**: open a terminal in the folder and type `bash avvia.sh` (on Debian/Ubuntu you may need `sudo apt install python3-venv` first).
3. Drag the folder with your frames into the window and press Enter. At the end the report opens in your browser.

A night of about 700 frames took from 1 to 4 minutes on our computers, plus the download of the satellite orbits for that date, which can take several minutes. If interrupted, it carries on from the first unfinished night. Your pictures are only read, never changed.

From the command line:

```
bash avvia.sh elenco   FOLDER                    # just list the nights
bash avvia.sh analizza FOLDER --solo "M 31"      # only folders whose name contains M 31
bash avvia.sh analizza FOLDER --lat 45.0 --lon 9.0 --lingua en
```

On Windows use `avvia.bat` in place of `bash avvia.sh`. `--lat` and `--lon` are only needed if your files do not contain the observing site (`SITELAT`, `SITELONG`).

## What you get
In the `risultati` folder, `rapporto.html`: a page with **a card for every object**. Colour picture with the trail, what it is, launch date, altitude and distance when it passed, orbit, and links to look up its story. Asteroids come with an animation of their movement against the stars. To share it, keep the `img` folder next to it.

There are also `strisce.csv` (table) and one JSON file per night. How sure it is:

- **identified**: position, direction and timing match one satellite only.
- **likely**: a match, but with some doubt.
- **unknown**: no match. Often planes, reflections, moved stars; now and then a real mystery. Look at the picture before believing it.

As a check, every streak is also compared with the sky of half an hour earlier and later: those matches must be close to zero. On our archive (14,828 frames, 67 real streaks) they were 0 out of 414.

## Limits
- It finds only asteroids that are already catalogued. To look for unknown ones use [SpacePixels](https://github.com/ppissias/SpacePixels), free and far more complete.
- Classified satellites are not in the public catalogues.
- For some dates the orbit catalogue may not answer: run it again later, only the incomplete nights are redone.

## Privacy
Only sky coordinates, dates and the catalogue numbers of the satellites found go online, never your observing site, which the report does not write either. It does show your distance from each satellite, though. Be careful if you share your FITS files, though: they usually contain it.

## Data sources
Satellite orbits: [SatChecker](https://satchecker.cps.iau.org/) (IAU CPS). Asteroids and comets: [SkyBoT](https://ssp.imcce.fr/webservices/skybot/) (IMCCE). Stars: [Gaia](https://www.cosmos.esa.int/gaia) (ESA). Calculations: [Skyfield](https://rhodesmill.org/skyfield/), [sgp4](https://pypi.org/project/sgp4/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/). They are free services: please don't hammer them.

Real frames used for testing, all CC BY 4.0 on Zenodo: [Seestar S30](https://zenodo.org/records/17843622), [Seestar S30 Pro](https://zenodo.org/records/22970298), [Celestron Origin](https://zenodo.org/records/23896478). Thanks to their authors for sharing them.

## Self-test
`.venv/bin/python prova.py` (Windows: `.venv\Scripts\python prova.py`) draws fake frames of five telescopes with an invented satellite and checks that it is recognised, without network.

By Dino Baldi – [MIT licence](LICENSE). Not affiliated with ZWO, Celestron, DwarfLab or Vaonis.
