"""Nelle foto c'è di più: cerca satelliti e asteroidi nelle singole pose FITS dei telescopi intelligenti (Seestar e altri).

Uso:  python dipiu.py                           chiede la cartella e fa tutto
      python dipiu.py elenco  CARTELLA...      solo intestazioni: quali notti ci sono
      python dipiu.py analizza CARTELLA... [--uscita DIR] [--solo TESTO] [--processi N] [--max N] [--lat G --lon G] [--lingua it|en]
      python dipiu.py condividi CARTELLA [--max 20]   prepara uno zip di pose senza luogo né numeri di serie, da mandare a chi sviluppa
                                               [--focale MM --pixel MICRON --fuso +0100] se mancano nei file
Gli originali vengono solo letti. Interrotto, riparte dalla prima notte non finita. Per fermarlo con calma: creare il file STOP in --uscita.
In rete vanno solo coordinate del cielo, date e numeri di catalogo dei satelliti trovati, mai il luogo di osservazione (che serve ai calcoli, in locale).

English: finds satellites and asteroids in single FITS sub-frames of smart telescopes (Seestar and others). Commands: elenco = list the nights, analizza = analyse,
rapporto = rebuild the report,
condividi = make a zip of frames without location or serial numbers, to send to the developer. Originals are only read. Create a file named STOP in the output folder to stop after the current night."""
import argparse, collections, locale, multiprocessing, shlex, webbrowser, concurrent.futures as cf, csv, datetime as dt, http.client, io, json, math, os, sys, time, urllib.parse, urllib.request, warnings, zipfile
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.append(os.path.join(QUI, "..", "nina"))      # pose.py: qui accanto o in ../nina
from pose import allinea, posizioni, stelle as forma
import pagina_rapporto
try:        # certificati del sistema operativo: servono dietro il firewall dell'ufficio
    import truststore; truststore.inject_into_ssl()
except ImportError: pass
MAG_MAX, SOGLIA, MOSSE = 18.0, 9.0, 2.0
SCALA, SEMI, PASSO, BLOCCO = 2 * 206.265 * 2.9 / 251.97, .7264, 2, 24      # quelli del Seestar S50; ottica() li cambia per gli altri telescopi
def ottica(scala, w, a):
    """Telescopio in uso: scala = secondi d'arco per pixel a metà risoluzione (piano verde); w, a = lati del piano verde.
    SEMI = mezza diagonale del campo in gradi; PASSO = riduzione usata per cercare le strisce (stessa finezza per tutti); BLOCCO = pose per processo."""
    global SCALA, SEMI, PASSO, BLOCCO
    d = math.hypot(w, a); SCALA = scala; SEMI = d / 2 * scala / 3600; PASSO = max(2, round(d / 550)); BLOCCO = 24 if d < 1500 else 12
UTC = dt.timezone.utc
warnings.filterwarnings("ignore", category=RuntimeWarning)      # zone senza dati: attese
# ---------- lingua di messaggi e rapporto (nei file JSON e CSV gli esiti restano in italiano) ----------
LINGUA = "it"; EN = dict(r.split(" = ") for r in """Cartella con le pose (puoi trascinarla qui) =  Folder with the sub-frames (you can drag it here)
Cartella non trovata = Folder not found
Nessuna posa FITS trovata = No FITS frames found
Pacchetto pronto = Package ready
Luogo, numeri di serie e nomi dei file sono stati tolti. Le istruzioni per inviarlo sono qui = Location, serial numbers and file names have been removed. How to send it
Rapporto = Report
scarico le orbite dei satelliti di quella notte: può richiedere alcuni minuti = downloading the satellite orbits for that night: it can take a few minutes
notti = nights
pose = frames
Scartati = Skipped
nessuno = none
non è una posa singola = not a single sub-frame
dark o altro = dark or other
mancano focale o dimensione dei pixel (--focale, --pixel) = focal length or pixel size missing (--focale, --pixel)
campo troppo largo = field too wide
illeggibile = unreadable
doppione = duplicate
Trovato STOP: mi fermo = STOP file found: stopping
già fatta = already done
meno di 4 pose, salto = fewer than 4 frames, skipped
fatta in = done in
ERRORE = ERROR
puntamenti sparsi su = pointings spread over
gradi = degrees
asteroidi non controllati = asteroids not checked
satelliti non riconosciuti: catalogo non scaricato = satellites not identified: catalogue not downloaded
scala non trovata: controllare --focale e --pixel = scale not found: check --focale and --pixel
luogo di osservazione mancante: satelliti non riconosciuti = observing site missing: satellites not identified (use --lat and --lon)""".split("\n"))
def tr(t): return t if LINGUA == "it" else EN.get(t, t).strip()
def avviso(t):      # avvisi salvati nei risultati: frase nota più dettagli
    for k in sorted(EN, key=len, reverse=True):
        if t.startswith(k): return tr(k) + (" " + tr("gradi")).join(t[len(k):].rsplit(" gradi", 1))
    return t

# ---------- FITS e notti ----------
def intesta(p):
    h = {}
    with open(p, "rb") as f:
        while True:
            b = f.read(2880)
            if len(b) < 2880: raise ValueError("intestazione troncata")
            for i in range(0, 2880, 80):
                k = b[i:i+8].decode("latin1").strip()
                if k == "END": h["_dati"] = f.tell(); return h
                if b[i+8:i+9] == b"=":
                    v = b[i+10:i+80].decode("latin1").strip(); h[k] = v[1:].split("'")[0].strip() if v.startswith("'") else v.split("/")[0].strip()
def verde(p, h):
    w, a = int(h["NAXIS1"]), int(h["NAXIS2"])
    d = np.fromfile(p, ">i2", w * a, offset=h["_dati"]).reshape(a, w).astype(np.float32) + float(h.get("BZERO", 0))
    a, w = a // 2 * 2, w // 2 * 2; return (d[:a:2, :w:2] + d[1:a:2, 1:w:2]) / 2 if h["BAYERPAT"].strip().upper()[0] == "G" else (d[:a:2, 1:w:2] + d[1:a:2, :w:2]) / 2     # i due verdi: sulla diagonale o sull'altra
def numero(v):
    """Numero, oppure gradi o ore minuti secondi ('45 07 30', '-7:12:00')."""
    try: return float(v)
    except ValueError: p = v.replace(":", " ").split(); g = sum(abs(float(x)) / 60 ** i for i, x in enumerate(p)); return -g if v.strip().startswith("-") else g
def inizio(h):
    """Inizio della posa in UTC. Il Celestron Origin scrive l'ora locale, con il fuso in TIMEZONE."""
    t = dt.datetime.fromisoformat((h["DATE-OBS"].rstrip("Z").split(".")[0] + "." + (h["DATE-OBS"].rstrip("Z").split(".") + ["0"])[1][:6].ljust(6, "0"))); z = h.get("TIMEZONE", FUSO).strip()
    if z: z = z.replace(":", ""); g = -1 if z[0] == "-" else 1; z = z.lstrip("+-"); t -= g * dt.timedelta(hours=int(z[:2]), minutes=int(z[2:4] or 0))
    return t.replace(tzinfo=UTC)
FUSO, FOCALE, PIXEL = "", None, None      # da riga di comando, se mancano nei file
def telescopio(h):
    """Scala dichiarata (secondi d'arco per pixel a metà risoluzione) e se è già tarata; None se i dati mancano."""
    f, p = float(FOCALE or h.get("FOCALLEN") or 0), float(PIXEL or h.get("XPIXSZ") or 0)
    if not f or not p: return None
    if h["NAXIS1"] == "1080" and abs(f - 250) < 5 and abs(p - 2.9) < .05: return 2 * 206.265 * 2.9 / 251.97, True      # Seestar S50: focale misurata sulle stelle
    return 2 * 206.265 * p / f, False
def jd(t): return t.timestamp() / 86400 + 2440587.5
def trova(cartelle, solo=""):
    """Pose utilizzabili, raggruppate per oggetto e notte; la stessa posa in due cartelle conta una volta (vince la ripulita, ' cal')."""
    pose, scarti = {}, collections.Counter()
    for c in cartelle:
        for d, _, ff in os.walk(c):
            if solo and solo.lower() not in d.lower(): continue
            for f in ff:
                if not f.lower().endswith((".fit", ".fits")) or f.startswith("."): continue
                p = os.path.join(d, f)
                try:
                    h = intesta(p)
                    if h.get("NAXIS") != "2" or h.get("BITPIX") != "16" or "BAYERPAT" not in h: scarti["non è una posa singola"] += 1; continue
                    if "LIGHT" not in h.get("IMAGETYP", "LIGHT").upper(): scarti["dark o altro"] += 1; continue
                    o = telescopio(h)
                    if not o: scarti["mancano focale o dimensione dei pixel (--focale, --pixel)"] += 1; continue
                    if math.hypot(int(h["NAXIS1"]), int(h["NAXIS2"])) / 4 * o[0] / 3600 > 5: scarti["campo troppo largo"] += 1; continue
                    ra = float(h["RA"]) if ":" not in h.get("RA", "") and " " not in h.get("RA", "0 ") else numero(h.get("RA") or h["OBJCTRA"]) * 15; dec = numero(h.get("DEC") or h["OBJCTDEC"])
                    x = dict(p=p, h=h, t=inizio(h), exp=float(h.get("EXPTIME") or h["EXPOSURE"]), ra=ra, dec=dec, ogg=h.get("OBJECT") or f"RA {ra / 15:.1f}h DEC {dec:+.0f}", ott=(*o, int(h["NAXIS1"]) // 2, int(h["NAXIS2"]) // 2))
                except (KeyError, ValueError, OSError) as e: scarti["illeggibile"] += 1; continue
                k = (h["DATE-OBS"][:22], x["exp"], h["NAXIS1"], h.get("FOCALLEN"))
                if k in pose: scarti["doppione"] += 1
                if k not in pose or " cal" in d: pose[k] = x
    notti = collections.defaultdict(list); usati = collections.defaultdict(set); base = lambda x: (x["t"] - dt.timedelta(hours=12)).strftime("%Y-%m-%d") + " " + x["ogg"]
    for x in pose.values(): usati[base(x)].add(x["ott"])
    for x in pose.values(): notti[base(x) + (f" ({float(FOCALE or x['h']['FOCALLEN']):.0f} mm)" if len(usati[base(x)]) > 1 else "")].append(x)      # due telescopi sullo stesso oggetto: due gruppi
    return {k: sorted(v, key=lambda x: x["t"]) for k, v in sorted(notti.items())}, scarti

# ---------- pose da condividere ----------
TENUTE = set("SIMPLE BITPIX NAXIS NAXIS1 NAXIS2 BZERO BSCALE BAYERPAT IMAGETYP EXPTIME EXPOSURE FOCALLEN XPIXSZ YPIXSZ XBINNING YBINNING RA DEC OBJCTRA OBJCTDEC DATE-OBS TIMEZONE INSTRUME GAIN FILTER".split())
def condividi(cartelle, uscita, quante):
    """Copia alcune pose consecutive in uno zip tenendo solo i dati elencati in TENUTE: luogo, numeri di serie, nomi dei file e ogni altra voce restano fuori."""
    gruppi = collections.defaultdict(list); tolte = set()
    for c in cartelle:
        for d, _, ff in os.walk(c):
            for f in ff:
                if not f.lower().endswith((".fit", ".fits")) or f.startswith("."): continue
                p = os.path.join(d, f)
                try: h = intesta(p)
                except (ValueError, OSError): continue
                if h.get("NAXIS") == "2" and "NAXIS1" in h and "NAXIS2" in h and "BITPIX" in h: gruppi[d, h["NAXIS1"], h["NAXIS2"], h["BITPIX"]].append((h.get("DATE-OBS", ""), p, h))
    if not gruppi: return None
    v = sorted(max(gruppi.values(), key=len), key=lambda x: x[:2]); i = max(0, (len(v) - quante) // 2); v = v[i:i + quante]; z = os.path.join(uscita, "pose_da_condividere.zip"); os.makedirs(uscita, exist_ok=True)
    with zipfile.ZipFile(z + ".parte", "w", zipfile.ZIP_DEFLATED, compresslevel=1) as q:
        for n, (_, p, h) in enumerate(v, 1):
            righe = []
            with open(p, "rb") as f:
                testa = f.read(h["_dati"]); dati = f.read(int(h["NAXIS1"]) * int(h["NAXIS2"]) * abs(int(h["BITPIX"])) // 8)
            for j in range(0, len(testa), 80):
                k = testa[j:j+8].decode("latin1").strip()
                if k == "END": break
                if k in TENUTE and testa[j+8:j+9] == b"=": righe.append(f"{k:<8}= " + (f"'{h[k]:<8}'" if testa[j+10:j+80].strip().startswith(b"'") else f"{h[k]:>20}"))      # riscritta: senza commenti
                elif k: tolte.add(k)
            t = "".join(x[:80].ljust(80) for x in righe) + "END".ljust(80)
            q.writestr(zipfile.ZipInfo(f"posa_{n:03d}.fit", (2000, 1, 1, 0, 0, 0)), t.ljust(-(-len(t) // 2880) * 2880).encode("latin1") + dati.ljust(-(-len(dati) // 2880) * 2880, b"\0"), zipfile.ZIP_DEFLATED, 1)
            print(f"  {n}/{len(v)}")
        q.writestr("voci_tolte.txt", "Voci tolte dalle intestazioni, solo i nomi / Header entries removed, names only:\n" + "\n".join(sorted(tolte)) + "\n")
    os.replace(z + ".parte", z); return z

# ---------- cataloghi in rete, con copia locale ----------
def scarica(url, dati=None, attesa=600):
    for g in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, dati, {"User-Agent": "seestar-dipiu"}), timeout=attesa) as r: return r.read()
        except (OSError, http.client.HTTPException):
            if g == 2: raise
            time.sleep(10 * (g + 1))
def scrivi(f, b):
    with open(f + ".tmp", "wb") as o: o.write(b)
    os.replace(f + ".tmp", f)
def gaia(ra, dec, r, cache):
    f = os.path.join(cache, f"gaia_{ra:.1f}_{dec:.1f}_{r:.1f}.csv"); ra, dec = round(ra, 1), round(dec, 1); r = round(r, 1) + .1
    if not os.path.exists(f):
        q = f"SELECT TOP 3000 ra,dec,phot_g_mean_mag FROM gaiadr3.gaia_source WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},{r:.1f})) AND phot_g_mean_mag<12.5 ORDER BY phot_g_mean_mag"
        b = scarica("https://gea.esac.esa.int/tap-server/tap/sync", urllib.parse.urlencode(dict(REQUEST="doQuery", LANG="ADQL", FORMAT="csv", QUERY=q)).encode(), 90)
        if not b.startswith(b"ra,"): raise ValueError("risposta inattesa da Gaia")
        scrivi(f, b)
    return np.loadtxt(f, delimiter=",", skiprows=1, ndmin=2)
def orbite(t, cache):
    """Tutti i satelliti con le orbite pubblicate più vicine a quella notte (SatChecker, IAU; senza account)."""
    f = os.path.join(cache, f"tle_{t:%Y%m%d}.zip")
    if not os.path.exists(f):
        b = scarica(f"https://satchecker.cps.iau.org/tools/tles-at-epoch/?epoch={jd(t):.1f}&format=zip"); zipfile.ZipFile(io.BytesIO(b)).testzip(); scrivi(f, b)
    with zipfile.ZipFile(f) as z: r = list(csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8")))
    return list({x["satellite_id"]: x for x in r}.values())
def anagrafe(norad, cache):
    """Data di lancio, codice internazionale e tipo di un oggetto riconosciuto (SatChecker); vuoto se non risponde."""
    f = os.path.join(cache, f"oggetto_{norad}.json")
    if not os.path.exists(f):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://satchecker.cps.iau.org/tools/get-satellite-data/?id={norad}&id_type=catalog", None, {"User-Agent": "seestar-dipiu"}), timeout=30) as q: b = q.read()
            if json.loads(b).get("data"): scrivi(f, b)
            else: return {}
        except (OSError, ValueError, AttributeError, http.client.HTTPException): return {}
    x = json.load(open(f, encoding="utf-8"))["data"][0]; return {k: v for k, v in dict(lancio=x.get("launch_date"), codice=x.get("international_designator"), tipo=x.get("object_type")).items() if v}
def asteroidi(t, ra, dec, r, cache):
    f = os.path.join(cache, f"skybot_{jd(t):.2f}_{ra:.2f}_{dec:.2f}_{r:.1f}.txt")
    if not os.path.exists(f):
        url = f"https://ssp.imcce.fr/webservices/skybot/api/conesearch.php?-ep={jd(t):.6f}&-ra={ra:.5f}&-dec={dec:.5f}&-rd={min(r, 9.9):.2f}&-mime=text&-output=all&-observer=500&-filter=30&-from=seestar-dipiu"
        b = scarica(url, attesa=120) or scarica(url, attesa=120)      # vuota due volte = niente nel campo
        b = b or b"# nessun oggetto\n"      # risposta vuota (204): niente nel campo
        if not b.lstrip().startswith(b"#"): raise ValueError("risposta inattesa da SkyBoT")
        scrivi(f, b)
    out = []
    for l in open(f, encoding="utf-8", errors="replace"):
        c = [x.strip() for x in l.split("|")]
        if l.startswith("#") or len(c) < 12: continue
        s = lambda q: (lambda a: (-1 if q.strip().startswith("-") else 1) * (abs(float(a[0])) + float(a[1]) / 60 + float(a[2]) / 3600))(q.split())
        try: out.append(dict(num=c[0], nome=c[1], ra=s(c[2]) * 15, dec=s(c[3]), classe=c[4], mag=float(c[5]), dra=float(c[8]), ddec=float(c[9]), dist=float(c[10])))
        except ValueError: pass
    return out

# ---------- geometria ----------
def piano(ra, dec, c):
    """Proiezione tangente attorno a c (gradi) in pixel di metà risoluzione: x verso ovest, y verso nord."""
    a, d, a0, d0 = np.radians(ra), np.radians(dec), *np.radians(c); k = np.sin(d0) * np.sin(d) + np.cos(d0) * np.cos(d) * np.cos(a - a0); k = np.where(k > .05, k, np.nan); s = 206264.8 / SCALA
    return np.stack([-np.cos(d) * np.sin(a - a0) / k * s, (np.cos(d0) * np.sin(d) - np.sin(d0) * np.cos(d) * np.cos(a - a0)) / k * s], -1)
def ripiano(p, c):
    """Inverso di piano: da pixel del piano a (ra, dec) in gradi."""
    x, y = -p[0] * SCALA / 206264.8, p[1] * SCALA / 206264.8; a0, d0 = np.radians(c)
    return math.degrees(a0 + math.atan2(x, math.cos(d0) - y * math.sin(d0))) % 360, math.degrees(math.atan2(math.sin(d0) + y * math.cos(d0), math.hypot(x, math.cos(d0) - y * math.sin(d0))))
class Cielo:
    """Posizioni apparenti dei satelliti dal luogo di osservazione."""
    def __init__(s, tle, luogo):
        from sgp4.api import Satrec, SatrecArray
        from skyfield.api import load, wgs84
        s.ts = load.timescale(); s.qui = wgs84.latlon(luogo["lat"], luogo["lon"], luogo.get("quota", 0)); s.nomi = [(x["satellite_name"], x["satellite_id"], x["epoch"][:10]) for x in tle]
        s.sat = [Satrec.twoline2rv(x["tle_line1"], x["tle_line2"]) for x in tle]; s.A = SatrecArray
    def dove(s, idx, tt):
        from skyfield.sgp4lib import TEME
        t = s.ts.from_datetimes(tt); j = np.array([jd(x) for x in tt]); e, r, _ = s.A([s.sat[i] for i in idx]).sgp4(np.floor(j), j - np.floor(j))
        R = TEME.rotation_at(t); g = np.einsum("jik,nkj->nki", R, r); o = s.qui.at(t).position.km.T; v = g - o; v /= np.linalg.norm(v, axis=2)[..., None]; v[e != 0] = np.nan
        n = j[0] - 2451545; L = math.radians(280.46 + .9856474 * n); m = math.radians(357.528 + .9856003 * n); l = L + math.radians(1.915) * math.sin(m); ob = math.radians(23.44)
        sole = np.array([math.cos(l), math.cos(ob) * math.sin(l), math.sin(ob) * math.sin(l)]); p = g @ sole; luce = (p > 0) | (np.linalg.norm(g - p[..., None] * sole, axis=2) > 6345)      # un po' meno del raggio terrestre: al bordo dell'ombra il satellite si vede ancora
        return v, luce
    def dati(s, i, t):
        """Dati dell'orbita al momento del passaggio, per la scheda del rapporto."""
        o = s.sat[i]; tt = s.ts.from_datetime(t); from skyfield.sgp4lib import TEME; _, r, _ = o.sgp4(math.floor(jd(t)), jd(t) % 1); g = TEME.rotation_at(tt).T @ np.array(r); d = float(np.linalg.norm(g - s.qui.at(tt).position.km)); a = o.intldesg.strip(); y = int(a[:2]) if a[:2].isdigit() else None
        return dict(codice=f"{1900 + y if y >= 57 else 2000 + y}-{a[2:]}" if y is not None else "", quota=round(float(np.linalg.norm(r)) - 6378), distanza=round(d), incl=round(math.degrees(o.inclo), 1), giro=round(2 * math.pi / o.no_kozai, 1), minima=round(o.altp * 6378), massima=round(o.alta * 6378))
    def passaggi(s, t0, exp, ra, dec, c, raggio=1.0, prima=2.0):
        """Tracce (pixel del piano) dei satelliti illuminati che passano entro raggio dal centro della posa."""
        q = np.radians([ra, dec]); f = np.array([np.cos(q[1]) * np.cos(q[0]), np.cos(q[1]) * np.sin(q[0]), np.sin(q[1])]); passi = np.arange(-prima, exp + prima + 4, 4.); tutti = np.arange(len(s.sat))
        v, _ = s.dove(tutti, [t0 + dt.timedelta(seconds=float(x)) for x in passi]); cos = np.nanmax(np.nan_to_num(v @ f, nan=-1), 1); vic = tutti[cos > math.cos(math.radians(raggio + 3))]
        if not len(vic): return []
        fini = np.arange(-prima, exp + prima + .05, .1); v, luce = s.dove(vic, [t0 + dt.timedelta(seconds=float(x)) for x in fini]); out = []
        for k, i in enumerate(vic):
            ok = np.nan_to_num(v[k] @ f, nan=-1) > math.cos(math.radians(raggio)); ok &= luce[k]
            if ok.sum() < 2: continue
            xy = piano(np.degrees(np.arctan2(v[k, :, 1], v[k, :, 0])), np.degrees(np.arcsin(v[k, :, 2])), c); out.append((int(i), fini[ok], xy[ok]))
        return out

# ---------- strisce ----------
ANGOLI = np.arange(0, 180, .75)
def strisce(D, V, massimo=6):
    """Segmenti luminosi in D (in unità di rumore; V=0 dove non si guarda): somma lungo ogni direzione, a tre lunghezze."""
    a, w = D.shape; D = np.clip(D, -3, 4) * V; k = PASSO; d = cv2.resize(D, (w // k, a // k), interpolation=cv2.INTER_AREA); v = cv2.resize(V, (w // k, a // k), interpolation=cv2.INTER_AREA)
    s = 1.48 * np.median(np.abs(d[v > .9])) if (v > .9).sum() > 1000 else 0
    if not s: return []
    d /= s; h2, w2 = d.shape; L = int(math.hypot(h2, w2)) + 2; out = []
    for _ in range(massimo):
        meglio = (0,)
        for an in ANGOLI:
            M = cv2.getRotationMatrix2D((w2 / 2, h2 / 2), an, 1); M[:, 2] += L / 2 - np.array([w2 / 2, h2 / 2])
            # righe orizzontali nell'immagine ruotata, larghe 2 pixel, a passi di 15 pixel
            S, N = (cv2.resize(cv2.warpAffine(q, M, (L, L), flags=f), (L // 15, L), interpolation=cv2.INTER_AREA) * (L / (L // 15)) for q, f in ((d, cv2.INTER_LINEAR), (v, cv2.INTER_NEAREST)))
            S = S[1:] + S[:-1]; N = N[1:] + N[:-1]
            for lung in (3, 10, 0):
                s1, n1 = (q.sum(1, keepdims=True) if not lung else cv2.boxFilter(q, -1, (lung, 1), normalize=False, borderType=cv2.BORDER_CONSTANT) for q in (S, N))
                z = np.where(n1 > 40, s1 / np.sqrt(np.maximum(n1, 1) * 1.6), 0); j = int(z.argmax())
                if z.flat[j] > meglio[0]: meglio = (float(z.flat[j]), an, j // z.shape[1], M)
        if meglio[0] < SOGLIA: break
        z, an, riga, M = meglio; r = cv2.warpAffine(d, M, (L, L)); n = cv2.warpAffine(v, M, (L, L)); q = r[max(0, riga-1):riga+3].sum(0); m = n[max(0, riga-1):riga+3].sum(0) > 1
        # estremi: tratto che massimizza (segnale - metà del livello medio)
        liv = np.median(q[m & (cv2.blur(q[None], (25, 1))[0] > np.percentile(cv2.blur(q[None], (25, 1))[0][m], 80))]) if m.any() else 0; c = np.cumsum(np.where(m, q - max(liv, .8) / 2, 0)); mi = np.minimum.accumulate(np.r_[0, c[:-1]]); fine = int((c - mi).argmax()); ini = int(np.r_[0, c][:fine+1].argmin())
        I = cv2.invertAffineTransform(M); P = np.array([[ini, riga + .5, 1], [fine, riga + .5, 1]]) @ I.T; lun = float(np.linalg.norm(P[1] - P[0])); tot = float((q * m)[ini:fine+1].sum())
        larg = 4; pr = r[max(0, riga-12):riga+14, ini:fine+1].sum(1); forte = float(pr.max()); larg = int((pr > forte / 2).sum()) if forte > 0 else 99
        cv2.line(v, tuple(int(x) for x in P[0].round()), tuple(int(x) for x in P[1].round()), 0, max(7, min(2 * larg + 5, 25))); d *= v > 0
        if lun >= 22 and larg <= 14: out.append(dict(z=round(z, 1), p=((P + .5) * k - .5).round(1).tolist(), lung=round(lun * k * SCALA / 60, 1), larg=larg * k, pieno=round(tot / max(lun, 1), 2)))
    return out
def affina(D, V, P):
    """Rifinisce gli estremi perpendicolarmente alla striscia, a piena risoluzione del piano verde."""
    P = np.array(P, float); u = P[1] - P[0]; L = np.linalg.norm(u); u /= L; n = np.array([-u[1], u[0]]); x = np.linspace(0, L, max(int(L), 2)); o = np.arange(-3 * PASSO, 3 * PASSO + .01, .5); g = []
    for m in np.array_split(x, 6 if L > 150 else 3):
        X = P[0] + m[:, None, None] * u + o[None, :, None] * n; f = cv2.remap(np.clip(D * V, -3, 8), X[..., 0].astype(np.float32), X[..., 1].astype(np.float32), cv2.INTER_LINEAR).mean(0); f = np.convolve(f, np.ones(3) / 3, "same"); j = int(f.argmax()); g.append((m.mean(), o[j], max(f[j], 0)))
    g = np.array(g); buoni = np.abs(g[:, 1] - np.median(g[:, 1])) <= 2
    if buoni.sum() >= 2 and g[buoni, 2].sum() > 0:
        c = np.polyfit(g[buoni, 0], g[buoni, 1], 1, w=g[buoni, 2] + 1e-6); P = P + np.outer(np.polyval(c, [0, L]), n)
    return P

def mediana0(R):
    """Come nanmedian lungo il primo asse, ma molto più veloce."""
    R = np.sort(R, 0); n = np.isfinite(R).sum(0); k = np.maximum(n - 1, 0); g = lambda q: np.take_along_axis(R, q[None], 0)[0]; return (g(k // 2) + g((k + 1) // 2)) / 2, n
# ---------- immagini per il rapporto ----------
def a_colori(p, h):
    """La posa a colori e a piena risoluzione, con il fondo cielo neutro."""
    w, a = int(h["NAXIS1"]), int(h["NAXIS2"]); d = np.fromfile(p, ">i2", w * a, offset=h["_dati"]).reshape(a, w).astype(np.float32) + float(h.get("BZERO", 0)); c = cv2.cvtColor(d.clip(0, 65535).astype(np.uint16), {"GRBG": cv2.COLOR_BayerGB2BGR, "RGGB": cv2.COLOR_BayerBG2BGR, "BGGR": cv2.COLOR_BayerRG2BGR, "GBRG": cv2.COLOR_BayerGR2BGR}[h["BAYERPAT"].strip().upper()]).astype(np.float32)
    for k in range(3): q = c[::4, ::4, k]; m = np.median(q); c[..., k] = (c[..., k] - m) / (1.48 * np.median(np.abs(q - m)) + 1e-6)
    return (np.arcsinh((cv2.GaussianBlur(c, (0, 0), 1.0) + 1.2).clip(0) / 2.2) / np.arcsinh(28 / 2.2) * 255).clip(0, 255).astype(np.uint8)
def ridotta(c): return cv2.resize(c, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) if max(c.shape) > 3500 else c      # le pose 4K a metà, per non appesantire il rapporto
def film(q, x, esiti, tm, quanti=12):
    """Fotogrammi affiancati di un asteroide sullo sfondo delle stelle ferme (nord in alto, est a sinistra), con la posizione del cerchio."""
    idx = sorted(q); T = [(dt.datetime.fromisoformat(esiti[i]["t"]) + dt.timedelta(seconds=esiti[i]["exp"] / 2) - tm).total_seconds() / 3600 for i in idx]; k = np.minimum((np.array(T) - T[0]) / (T[-1] - T[0] + 1e-6) * quanti, quanti - 1).astype(int); lato = q[idx[0]].shape[0]; z = 450 / lato; F, C, O = [], [], []
    for j in sorted(set(k)):
        g = [n for n in range(len(idx)) if k[n] == j]; V = np.array([q[idx[n]] for n in g]); V = V - np.nanmedian(V, (1, 2))[:, None, None]; m = np.nan_to_num(np.nanmedian(V, 0) if len(g) > 2 else np.nanmean(V, 0)); s = 1.48 * np.median(np.abs(m - np.median(m))) + 1e-6
        F.append((np.clip((cv2.resize(m[::-1].clip(-5 * s, 12 * s).astype(np.float32), (450, 450), interpolation=cv2.INTER_CUBIC) + 1.2 * s) / (11 * s), 0, 1) ** .65 * 255).astype(np.uint8)); h = float(np.mean([T[n] for n in g])); c = [x["xy"][0] - round(x["xy"][0]) + lato // 2 + x["v"][0] * h, x["xy"][1] - round(x["xy"][1]) + lato // 2 + x["v"][1] * h]
        C.append([round((c[0] + .5) * z, 1), round((lato - c[1] - .5) * z, 1)]); O.append(f"{tm + dt.timedelta(hours=h):%H:%M}")
    return np.hstack(F), dict(lato=450, campo=round(lato * SCALA / 60, 1), pose=len(idx), ore=O, cerchi=C)
# ---------- lavoro su un gruppo di pose consecutive ----------
def gruppo(arg):
    pose, stelle, c, ast, ott = arg; ottica(*ott); cv2.setNumThreads(1); G, M, esiti = [], [], []
    for x in pose:
        r = dict(file=os.path.basename(x["p"]), t=x["t"].isoformat(), exp=x["exp"], ra=x["ra"], dec=x["dec"], strisce=[]); esiti.append(r)
        try: g = verde(x["p"], x["h"])
        except (OSError, ValueError): r["errore"] = "illeggibile"; G.append(None); M.append(None); continue
        q = cv2.medianBlur(g, 3); s = 1.48 * np.median(np.abs(g - q)) + 1e-6; g = np.where(np.abs(g - q) > 8 * s, np.where(cv2.dilate(q, np.ones((3, 3))) > np.median(q) + 12 * s, g, q), g)
        a = posizioni(g); pc = piano(x["ra"], x["dec"], c); B = stelle[np.hypot(*(stelle - pc).T) < 1.147 * SEMI * 3600 / SCALA][:100].astype(np.float32); best = (None, 0)
        for y in (1, -1):      # l'immagine può essere salvata capovolta
            T, n = allinea(a * np.float32([1, y]), B, tol=2.0, minime=9)
            if n > best[1] and T is not None: T = T.copy(); T[:, 1] *= y; best = (T, n)
        r["stelle"] = best[1]; r["allungamento"] = round(float(forma(q)[1]), 2)
        if r["allungamento"] > MOSSE: r["errore"] = "stelle mosse"
        elif best[0] is None: r["errore"] = "campo non risolto"
        G.append(g - cv2.resize(cv2.medianBlur(cv2.resize(g, None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA), 5), g.shape[::-1], interpolation=cv2.INTER_CUBIC)); M.append(best[0] if "errore" not in r else None)
    ritagli, mini = {}, {}; I3 = lambda T: np.vstack([T, [0, 0, 1]])
    for i, x in enumerate(pose):
        if M[i] is None: continue
        g = G[i]; a, w = g.shape; vicine = sorted((j for j in range(len(pose)) if j != i and M[j] is not None and G[j].shape == g.shape), key=lambda j: abs(j - i))[:7]
        if len(vicine) >= 3:
            R, W = [], []
            for j in vicine:      # le altre pose portate su questa: la mediana è il cielo fisso
                T = (np.linalg.inv(I3(M[i])) @ I3(M[j]))[:2]; R.append(cv2.warpAffine(G[j], T, (w, a), borderValue=float("nan")))
            rif, n = mediana0(np.array(R)); ok = n >= 3; rif = np.where(ok, rif, 0)
            D = g - rif; D -= np.median(D[ok], 0) if ok.any() else 0; s = 1.48 * np.median(np.abs(D[ok])) if ok.sum() > 1000 else 1e9
            V = (ok & (cv2.dilate(rif, np.ones((5, 5))) < 6 * s)).astype(np.float32); V[:4] = V[-4:] = 0; V[:, :4] = V[:, -4:] = 0
            D = D / s; Dm = np.where(V > 0, D, np.nan)
            with np.errstate(all="ignore"):
                D = D - np.nan_to_num(np.nanmedian(Dm, 0))[None]; D = D - np.nan_to_num(np.nanmedian(Dm, 1))[:, None]    # righe e colonne del sensore
            esiti[i]["rumore"] = round(float(s), 1)
            for st in strisce(D.astype(np.float32), V):
                P = affina(D.astype(np.float32), V, st["p"]); st["p"] = P.round(1).tolist(); st["cielo"] = (np.c_[P, [1, 1]] @ M[i].T).round(2).tolist(); lim = np.array([w, a]); st["dentro"] = [bool((q > 12).all() and (q < lim - 12).all()) for q in P]; esiti[i]["strisce"].append(st)
            if esiti[i]["strisce"]:
                v = np.clip((cv2.GaussianBlur(g, (0, 0), .8) / s + 1.5) / 9, 0, 1) ** .7 * 255; mini[i] = cv2.imencode(".jpg", v.astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()
        for k, (x0, y0, lato) in enumerate(ast):      # riquadro fisso nel cielo attorno al percorso di ogni asteroide
            T = M[i].copy(); T[:, 2] -= [x0, y0]; ritagli.setdefault(k, {})[i] = cv2.warpAffine(g, T, (lato, lato), flags=cv2.INTER_LINEAR, borderValue=float("nan")).clip(-60000, 60000).astype(np.float16)
    return esiti, ritagli, mini

def tara(pose, g, c):
    """Scala vera dalle stelle: la focale dichiarata è arrotondata, e su tutto il campo bastano pochi millesimi per non ritrovarsi."""
    s0 = SCALA; w, a = pose[0]["ott"][2:]; prove = sorted(np.arange(-.06, .0601, .004), key=abs)
    for x in [pose[i] for i in dict.fromkeys((len(pose) // 2, 0, len(pose) - 1, len(pose) // 4))]:
        q = posizioni(cv2.medianBlur(verde(x["p"], x["h"]), 3)); meglio = (0,)
        for d in prove:
            ottica(s0 * (1 + d), w, a); st = piano(g[:, 0], g[:, 1], c); B = st[np.hypot(*(st - piano(x["ra"], x["dec"], c)).T) < 1.147 * SEMI * 3600 / SCALA][:100].astype(np.float32)
            for y in (1, -1):
                T, n = allinea(q * np.float32([1, y]), B, tol=2.0, minime=9)
                if T is not None and n > meglio[0]: meglio = (n, SCALA, y, T, B)
            if meglio[0] >= 24: break
        if not meglio[0]: continue
        n, sc, y, T, B = meglio; P = (q * [1, y]) @ T[:, :2].T + T[:, 2]; e = np.hypot(*(P[:, None] - B[None]).transpose(2, 0, 1)); k = e.argmin(1); ok = e.min(1) < 2.5; u, v = q[ok] - q[ok].mean(0), B[k[ok]] - B[k[ok]].mean(0)
        ottica(sc * float(np.sqrt((v ** 2).sum() / (u ** 2).sum())), w, a); return True
    ottica(s0, w, a); return False

# ---------- riconoscimento ----------
def confronta(p, passaggi, exp):
    """Satelliti compatibili con una striscia: distanza dalla traccia prevista (primi), differenza d'angolo (gradi), istante del passaggio."""
    P = np.array(p["cielo"]); m = P.mean(0); u = P[1] - P[0]; r = []
    for i, t, xy in passaggi:
        k = int(np.hypot(*(xy - m).T).argmin()); a, b = max(0, k-3), min(len(t)-1, k+3); w = xy[b] - xy[a]; nw = np.hypot(*w)
        if nw < 1e-6: continue
        d = abs((m - xy[k]) @ np.array([-w[1], w[0]])) / nw * SCALA / 60; lungo = abs((m - xy[k]) @ w) / nw * SCALA / 60; an = abs(math.degrees(math.atan2(u[0]*w[1] - u[1]*w[0], u @ w))); an = min(an, 180 - an); vel = nw * SCALA / 60 / (t[b] - t[a])
        attesa = vel * exp      # chi si muove piano non può fare una striscia lunga
        if d < 6 and an < 3 and lungo < max(3, vel * .3) and p["lung"] < attesa * 1.3 + 2: r.append(dict(sat=i, dist=round(float(d), 2), ang=round(an, 2), sec=round(float(t[k]), 1), vel=round(float(vel), 1), voto=round(float(math.hypot(d / 1.5, an / max(.7, math.degrees(math.atan(.15 / max(p["lung"], 1)))))), 2)))
    return sorted(r, key=lambda x: x["voto"])[:4]
def giudizio(c): return "ignoto" if not c else "identificato" if c[0]["voto"] < 1 and (len(c) < 2 or c[1]["voto"] > c[0]["voto"] + 1) else "probabile"
def somma(cubo, tempi, vel, tm):
    """Somma le pose seguendo un moto (pixel/ora); restituisce immagine e rapporto segnale/rumore al centro."""
    n = len(cubo); a = cubo[0].shape[0]; S = []
    for q, t in zip(cubo, tempi): h = (t - tm).total_seconds() / 3600; S.append(cv2.warpAffine(q, np.float32([[1, 0, -vel[0] * h], [0, 1, -vel[1] * h]]), (a, a), flags=cv2.INTER_LINEAR, borderValue=float("nan")))
    S = np.array(S); m, s = np.nanmedian(S, 0), 1.48 * np.nanmedian(np.abs(S - np.nanmedian(S, 0)), 0); S[np.abs(S - m) > 3 * s + 1e-6] = np.nan; F = np.nan_to_num(np.nanmean(S, 0)).astype(np.float32); f = cv2.GaussianBlur(F, (0, 0), 1.0); c = a // 2
    Y, X = np.indices(f.shape); r = np.hypot(X - c, Y - c); an = f[(r > 7) & (r < 22)]; med = np.median(an); rum = 1.48 * np.median(np.abs(an - med)) + 1e-6; z = (f - med) / rum; zona = np.where(r <= 2.5, z, -99); j = np.unravel_index(zona.argmax(), z.shape)
    return z, float(zona.max()), (int(j[1]) - c, int(j[0]) - c)
PRONTE = {}      # data -> orbite, scaricate in anticipo una alla volta
def mezzo(pose): return pose[0]["t"] + (pose[-1]["t"] - pose[0]["t"]) / 2
def notte(nome, pose, a, luogo, cache):
    ottica(pose[0]["ott"][0], *pose[0]["ott"][2:])
    c = (float(np.degrees(np.angle(np.mean([np.exp(1j * math.radians(x["ra"])) for x in pose])))) % 360, float(np.median([x["dec"] for x in pose]))); pc = piano(np.array([x["ra"] for x in pose]), np.array([x["dec"] for x in pose]), c); est = float(np.hypot(*pc.T).max()) * SCALA / 3600
    if est > 4: return dict(nome=nome, errore=f"puntamenti sparsi su {est:.0f} gradi")
    g = gaia(*c, est + 1.24 * SEMI, cache); tm = mezzo(pose); avvisi = []
    if not pose[0]["ott"][1] and not tara(pose, g, c): avvisi.append("scala non trovata: controllare --focale e --pixel")
    pc = piano(np.array([x["ra"] for x in pose]), np.array([x["dec"] for x in pose]), c); stelle = piano(g[:, 0], g[:, 1], c)
    try: ast = [x for x in asteroidi(tm, *c, est + 1.033 * SEMI, cache) if x["mag"] <= MAG_MAX]
    except (OSError, ValueError, http.client.HTTPException) as e: ast = []; avvisi.append(f"asteroidi non controllati: {e}")
    try:
        if not os.path.exists(os.path.join(cache, f"tle_{tm:%Y%m%d}.zip")): print(f"  {nome}: {tr('scarico le orbite dei satelliti di quella notte: può richiedere alcuni minuti')}", flush=True)
        if f"{tm:%Y%m%d}" in PRONTE: PRONTE[f"{tm:%Y%m%d}"].result()
        tle = orbite(tm, cache)
    except (OSError, ValueError, http.client.HTTPException, zipfile.BadZipFile) as e: tle = []; avvisi.append(f"satelliti non riconosciuti: catalogo non scaricato ({e})")
    cielo = Cielo(tle, luogo) if tle and luogo else None
    if not luogo: avvisi.append("luogo di osservazione mancante: satelliti non riconosciuti")
    ore = (pose[-1]["t"] - pose[0]["t"]).total_seconds() / 3600; box = []
    for x in ast:
        x["v"] = [-x["dra"] / SCALA, x["ddec"] / SCALA]; p = piano(x["ra"], x["dec"], c)
        if luogo:       # parallasse: SkyBoT dà la posizione dal centro della Terra
            from skyfield.api import load, wgs84
            q = wgs84.latlon(luogo["lat"], luogo["lon"], luogo.get("quota", 0)); ts = load.timescale(); s = np.radians([x["ra"], x["dec"]]); v = np.array([math.cos(s[1]) * math.cos(s[0]), math.cos(s[1]) * math.sin(s[0]), math.sin(s[1])]) * x["dist"] * 149597870.7
            def par(t): w = v - q.at(ts.from_datetime(t)).position.km; return piano(math.degrees(math.atan2(w[1], w[0])), math.degrees(math.asin(w[2] / np.linalg.norm(w))), c)
            p0 = p; p = par(tm)
            if ore > .1: d = (par(pose[-1]["t"]) - par(pose[0]["t"])) / ore; x["v"] = [x["v"][0] + float(d[0]), x["v"][1] + float(d[1])]
        x["xy"] = [float(p[0]), float(p[1])]; lato = min(int(np.hypot(*x["v"]) * ore + (150 if x["mag"] < 16.5 else 70)), 400) // 2 * 2 + 1; box.append((round(x["xy"][0]) - lato // 2, round(x["xy"][1]) - lato // 2, lato))
    esiti, rit, mini = [], collections.defaultdict(dict), {}
    blocchi = [pose[i:i+BLOCCO] for i in range(0, len(pose), BLOCCO)]
    if len(blocchi) > 1 and len(blocchi[-1]) < 8: coda = blocchi.pop(); blocchi[-1] = blocchi[-1] + coda
    with cf.ProcessPoolExecutor(a.processi, mp_context=multiprocessing.get_context("spawn")) as ex:      # non fork: su Linux si blocca con OpenCV
        for e, r, m in ex.map(gruppo, [(b, stelle, c, box, (SCALA, *pose[0]["ott"][2:])) for b in blocchi]):
            n = len(esiti); esiti += e; mini.update({n + i: v for i, v in m.items()})
            for k, v in r.items(): rit[k].update({n + i: q for i, q in v.items()})
            print(f"\r  {nome}: {len(esiti)}/{len(pose)} {tr('pose')}", end="", flush=True)
    print()
    # difetti e riflessi: la stessa riga nello stesso punto del sensore in molte pose non è un satellite
    def chiave(s): P = np.array(s["p"]); u = P[1] - P[0]; th = math.atan2(u[1], u[0]) % math.pi; return math.degrees(th), float(P.mean(0) @ [-math.sin(th), math.cos(th)])
    K = [(i, s, chiave(s)) for i, e in enumerate(esiti) for s in e["strisce"]]
    for i, s, k in K:
        s["ripetuta"] = len({j for j, _, q in K if j != i and abs(j - i) > 1 and abs(q[0] - k[0]) < 1.5 and abs(q[1] - k[1]) < 6}) >= 3
    caso = prove = 0
    for i, e in enumerate(esiti):
        buone = [s for s in e["strisce"] if not s["ripetuta"]]
        if not buone or not cielo: continue
        t = dt.datetime.fromisoformat(e["t"]); qui = ripiano(np.mean([s["cielo"] for s in buone], (0, 1)), c)      # attorno alle strisce: nei mosaici le coordinate dichiarate possono essere lontane
        pp = cielo.passaggi(t, e["exp"], *qui, c, raggio=2.2 * SEMI)
        for s in buone: s["cand"] = [dict(q, nome=cielo.nomi[q["sat"]][0], norad=cielo.nomi[q["sat"]][1]) for q in confronta(s, pp, e["exp"])]; s["esito"] = giudizio(s["cand"])
        for s in buone:
            if s["cand"]: q = s["cand"][0]; s["dati"] = {**cielo.dati(q["sat"], t + dt.timedelta(seconds=q["sec"])), **anagrafe(q["norad"], cache)}
        if any(s["cand"] for s in buone): e["foto"] = f"img/{pulito(nome)}_{i:04d}_colore.jpg"; scrivi(os.path.join(a.uscita, e["foto"]), cv2.imencode(".jpg", ridotta(a_colori(pose[i]["p"], pose[i]["h"])), [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes())
        th = [chiave(s)[0] for s in buone if not s["cand"]]
        if len(th) >= 3 and max(min(abs(x - y), 180 - abs(x - y)) for x in th for y in th) > 10:      # più tratti storti: si è mosso il telescopio
            for s in buone: s["esito"] = "telescopio in movimento" if not s["cand"] else s["esito"]
        corte = [(s, chiave(s)[0]) for s in buone if not s["cand"] and all(s["dentro"])]
        for s, x in corte:      # tratti corti, paralleli e lunghi uguali: sono le stelle, trascinate da un sobbalzo
            if any(q is not s and min(abs(x - y), 180 - abs(x - y)) < 4 and .7 < s["lung"] / q["lung"] < 1.43 for q, y in corte): s["esito"] = "telescopio in movimento"
        for sposta in (-1800, 1800):         # controllo: le stesse strisce con l'ora sbagliata di mezz'ora
            pf = cielo.passaggi(t + dt.timedelta(seconds=sposta), e["exp"], *qui, c, raggio=2.2 * SEMI)
            for s in buone: prove += 1; caso += giudizio(confronta(s, pf, e["exp"])) == "identificato"
    for k, x in enumerate(ast):
        q = {}
        for i, v in rit[k].items():      # contano solo le pose in cui l'asteroide è davvero dentro, con cielo tutto attorno
            h = (dt.datetime.fromisoformat(esiti[i]["t"]) + dt.timedelta(seconds=esiti[i]["exp"] / 2) - tm).total_seconds() / 3600; m = v.shape[0] // 2; cx, cy = m + x["v"][0] * h, m + x["v"][1] * h
            z = v[max(0, round(cy) - 22):round(cy) + 23, max(0, round(cx) - 22):round(cx) + 23]
            if z.shape == (45, 45) and np.isfinite(z).mean() > .95: q[i] = v.astype(np.float32)
        x["pose"] = len(q)
        if len(q) < 10: x["esito"] = "fuori campo" if len(q) == 0 else "poche pose"; continue
        idx = sorted(q); C = np.array([q[i] for i in idx]); C -= np.nanmedian(C, (1, 2))[:, None, None]; fermo = np.nanmedian(C, 0); s = 1.48 * np.nanmedian(np.abs(C - fermo)); luci = fermo > 4 * s; C -= fermo; C[:, cv2.dilate(luci.astype(np.uint8), np.ones((3, 3))) > 0] = np.nan
        tt = [dt.datetime.fromisoformat(esiti[i]["t"]) + dt.timedelta(seconds=esiti[i]["exp"] / 2) for i in idx]; spost = float(np.hypot(*x["v"])) * ore; x["spostamento"] = round(spost * SCALA); x["moto"] = round(float(np.hypot(*x["v"])) * SCALA, 1)
        z, sn, sc = somma(C, tt, x["v"], tm); falsi = [somma(C, tt, (x["v"][0] * u - x["v"][1] * w, x["v"][0] * w + x["v"][1] * u), tm)[1] for u, w in ((-1, 0), (0, 1), (0, -1))]
        x["sn"] = round(sn, 1); x["sn_falso"] = round(max(falsi), 1); x["esito"] = "si muove troppo poco" if spost < 6 else "trovato" if sn > 6 and sn > 1.5 * max(falsi) else "incerto" if sn > 4.5 and sn > max(falsi) else "non visibile"
        m = z.shape[0] // 2; w = np.clip((z[m-20:m+21, m-20:m+21] + 2) / (max(sn, 6) + 2), 0, 1) * 255; scrivi(os.path.join(a.uscita, "img", f"{pulito(nome)}_ast{k}.png"), cv2.imencode(".png", cv2.resize(w.astype(np.uint8), None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC))[1].tobytes()); x["img"] = f"img/{pulito(nome)}_ast{k}.png"
        if x["esito"] == "trovato" and x["sn"] >= 25: f, x["film"] = film(q, x, esiti, tm); x["film"]["img"] = f"img/{pulito(nome)}_film{k}.jpg"; scrivi(os.path.join(a.uscita, x["film"]["img"]), cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes())
    for i, j in mini.items():
        if any(not s["ripetuta"] for s in esiti[i]["strisce"]): f = f"img/{pulito(nome)}_{i:04d}.jpg"; scrivi(os.path.join(a.uscita, f), j); esiti[i]["img"] = f
    return dict(nome=nome, scala=SCALA, lati=pose[0]["ott"][2:], n=len(pose), inizio=pose[0]["t"].isoformat(), fine=pose[-1]["t"].isoformat(), risolte=sum("errore" not in e for e in esiti), avvisi=avvisi, controllo=[caso, prove], asteroidi=ast, pose=esiti)
def pulito(s): return "".join(x if x.isalnum() else "_" for x in s)

# ---------- rapporto ----------
def nebulose(n):
    """Segnala le strisce ignote che cadono sempre nello stesso punto del cielo: sono nebulose o stelle molto luminose, non oggetti in moto."""
    S = [(i, s, np.mean(s["cielo"], 0)) for i, e in enumerate(n.get("pose", [])) for s in e["strisce"] if not s["ripetuta"] and s.get("esito", "ignoto") in ("ignoto", "telescopio in movimento")]
    for i, s, m in S:
        if s["lung"] < 30 and len({j for j, _, q in S if j != i and np.hypot(*(q - m)) * n.get("scala", 2 * 206.265 * 2.9 / 251.97) / 60 < 8}) >= 3: s["ripetuta"] = True; s["esito"] = "nebulosa o stella luminosa"
    return n
def rapporto(uscita):
    N = [nebulose(json.load(open(os.path.join(uscita, "notti", f), encoding="utf-8"))) for f in sorted(os.listdir(os.path.join(uscita, "notti"))) if f.endswith(".json")]; righe = []
    for n in N:
        for e in n.get("pose", []):
            for s in e["strisce"]:
                if not s["ripetuta"]: q = (s.get("cand") or [{}])[0]; righe.append([n["nome"], e["file"], e["t"], s.get("esito", "ignoto"), q.get("nome", ""), q.get("norad", ""), q.get("dist", ""), q.get("ang", ""), q.get("sec", ""), s["z"], s["lung"]])
    scrivi(os.path.join(uscita, "rapporto.html"), pagina_rapporto.pagina(N, LINGUA, avviso).encode())
    b = io.StringIO(); w = csv.writer(b, delimiter=";"); w.writerow("notte file inizio_utc esito satellite norad distanza_primi angolo_gradi secondo sn lunghezza_primi".split()); w.writerows(righe); scrivi(os.path.join(uscita, "strisce.csv"), b.getvalue().encode("utf-8-sig"))

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("comando", nargs="?", choices=["elenco", "analizza", "rapporto", "condividi"]); p.add_argument("cartelle", nargs="*"); p.add_argument("--uscita", help="cartella dei risultati / output folder", default=os.path.join(QUI, "risultati")); p.add_argument("--solo", help="solo le cartelle con questo testo nel nome / only folders whose name contains this", default=""); p.add_argument("--processi", help="processi in parallelo / parallel processes", type=int, default=max(1, (os.cpu_count() or 4) // 2)); p.add_argument("--max", type=int, default=0, help="solo le prime N pose di ogni notte / only the first N frames of each night")
    p.add_argument("--lat", type=float, help="latitudine, se manca nei FITS / latitude, if missing from the FITS (N +)"); p.add_argument("--lon", type=float, help="longitudine / longitude (E +)"); p.add_argument("--quota", type=float, default=0, help="metri / metres"); p.add_argument("--focale", type=float, help="focale in mm, se manca nei FITS / focal length, if missing"); p.add_argument("--pixel", type=float, help="lato dei pixel in micron / pixel size"); p.add_argument("--fuso", default="", help="se DATE-OBS non è in UTC, es. +0100 / if DATE-OBS is not UTC, e.g. -0700"); p.add_argument("--lingua", choices=["it", "en"]); a = p.parse_args()
    global LINGUA, FUSO, FOCALE, PIXEL; FUSO, FOCALE, PIXEL = a.fuso, a.focale, a.pixel; LINGUA = a.lingua or ("it" if (os.environ.get("LC_ALL") or os.environ.get("LANG") or locale.getlocale()[0] or "").lower().startswith("it") else "en"); apri = not a.comando or a.comando == "condividi" and not a.cartelle
    for f in (sys.stdout, sys.stderr): f.reconfigure(errors="replace", line_buffering=True)      # console Windows con pochi caratteri
    if apri:
        t = input(tr("Cartella con le pose (puoi trascinarla qui)") + ": ").strip(); a.comando = a.comando or "analizza"; a.cartelle = [t.strip("\"'")] if os.name == "nt" or os.path.isdir(t) else shlex.split(t)
    for c in a.cartelle:
        if not os.path.isdir(c): sys.exit(tr("Cartella non trovata") + ": " + c)
    if a.comando == "rapporto": return rapporto(a.uscita)
    if a.comando == "condividi":
        z = condividi(a.cartelle, a.uscita, a.max or 20)
        if not z: sys.exit(tr("Nessuna posa FITS trovata"))
        print(f"{tr('Pacchetto pronto')}: {z} ({os.path.getsize(z) / 1e6:.0f} MB)\n{tr('Luogo, numeri di serie e nomi dei file sono stati tolti. Le istruzioni per inviarlo sono qui')}: https://github.com/dinobaldi/seestar-dipiu/issues/new/choose"); return
    notti, scarti = trova(a.cartelle, a.solo)
    for k, v in notti.items(): print(f"{k:<40} {len(v):>5} {tr('pose')}  {v[0]['t']:%H:%M}-{v[-1]['t']:%H:%M} UTC  {'/'.join(sorted({format(x['exp'], 'g') for x in v}))} s")
    print(f"{len(notti)} {tr('notti')}, {sum(map(len, notti.values()))} {tr('pose')}. {tr('Scartati')}: {', '.join(f'{tr(k)} {v}' for k, v in scarti.items()) or tr('nessuno')}")
    if a.comando == "elenco": return
    cache = os.path.join(a.uscita, "cataloghi")
    for d in ("notti", "img", "cataloghi"): os.makedirs(os.path.join(a.uscita, d), exist_ok=True)
    try: os.nice(10)
    except AttributeError:      # Windows: priorità sotto il normale
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    f = os.path.join(QUI, "luogo.json"); fisso = dict(lat=a.lat, lon=a.lon, quota=a.quota) if a.lat is not None and a.lon is not None else json.load(open(f)) if os.path.exists(f) else None
    fila = cf.ThreadPoolExecutor(1)
    for k, v in notti.items():
        v = v[:a.max] if a.max else v; d = f"{mezzo(v):%Y%m%d}"
        if len(v) >= 4 and d not in PRONTE : PRONTE[d] = fila.submit(lambda t: (orbite(t, cache), None)[1], mezzo(v))
    for k, v in notti.items():
        if os.path.exists(os.path.join(a.uscita, "STOP")): print(tr("Trovato STOP: mi fermo")); fila.shutdown(wait=False, cancel_futures=True); break
        j = os.path.join(a.uscita, "notti", pulito(k) + ".json"); v = v[:a.max] if a.max else v
        vecchia = json.load(open(j, encoding="utf-8")) if os.path.exists(j) else {}
        if vecchia.get("errore") or vecchia.get("n") == len(v) and not vecchia.get("avvisi"): print(f"  {k}: {tr('già fatta')}"); continue
        if len(v) < 4: print(f"  {k}: {tr('meno di 4 pose, salto')}"); continue
        h = next((x["h"] for x in v if x["h"].get("SITELAT") and x["h"].get("SITELONG")), None); luogo = fisso if a.lat is not None else dict(lat=numero(h["SITELAT"]), lon=numero(h["SITELONG"]), quota=float(h.get("SITEELEV") or 0)) if h else fisso; t = time.time()
        try: r = notte(k, v, a, luogo, cache)
        except Exception as e: print(f"  {k}: {tr('ERRORE')} {type(e).__name__}: {e}"); continue     # le altre notti vanno avanti; questa si ritenta al prossimo giro
        scrivi(j, json.dumps(r, ensure_ascii=False).encode()); rapporto(a.uscita); print(f"  {tr('fatta in')} {time.time() - t:.0f} s")
    f = os.path.join(a.uscita, "rapporto.html")
    if os.path.exists(f):
        print(tr("Rapporto") + ": " + f)
        if apri: webbrowser.open("file://" + urllib.request.pathname2url(os.path.abspath(f)))
if __name__ == "__main__": main()
