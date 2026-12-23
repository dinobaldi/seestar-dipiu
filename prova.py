"""Prova senza telescopio e senza rete / self-test, no telescope and no network needed:  python prova.py [s50 s30 s30pro s50pro origin]
Disegna pose finte con stelle e un satellite inventato, con le misure di ogni telescopio, poi controlla che il programma risolva il campo e lo riconosca."""
import datetime as dt, math, os, sys, tempfile, types, zipfile
import numpy as np, cv2, dipiu
LUOGO = dict(lat=51.48, lon=0.0, quota=0)      # Greenwich
# larghezza, altezza, focale dichiarata e vera (mm), pixel (micron), colori, fuso
TELESCOPI = {"s50": (1080, 1920, 250, 251.97, 2.9, "GRBG", ""), "s30": (1080, 1920, 150, 151.3, 2.9, "GRBG", ""), "s30pro": (2160, 3840, 160, 158.6, 2.9, "GRBG", ""), "s50pro": (2160, 3840, 260, 262, 2.9, "GRBG", ""), "origin": (3056, 2048, 335, 333, 2.4, "RGGB", "-0700")}
TLE = [dict(satellite_name=f"PROVA {i}", satellite_id=str(90000 + i), epoch="2026-03-01", tle_line1=f"1 {90000+i}U 26001A   26060.00000000  .00000000  00000+0  00000+0 0  9990", tle_line2=f"2 {90000+i}  70.0000 {o:8.4f} 0001000   0.0000 {m:8.4f} 13.80000000    10") for i, (o, m) in enumerate((o, m) for o in range(0, 360, 60) for m in range(0, 360, 45))]
def fits(p, img, t, ra, dec, w, a, focale, pixel, colori, fuso):
    t += dt.timedelta(hours=int(fuso[:3] or 0)); c = dict(SIMPLE="T", BITPIX=16, NAXIS=2, NAXIS1=w, NAXIS2=a, BZERO=32768, BSCALE=1, BAYERPAT=f"'{colori}'", IMAGETYP="'Light'", EXPTIME=10.0, FOCALLEN=focale, XPIXSZ=pixel, RA=round(ra, 6), DEC=round(dec, 6), OBJECT="'Prova'", SITELAT=LUOGO["lat"], SITELONG=LUOGO["lon"], **{"DATE-OBS": f"'{t:%Y-%m-%dT%H:%M:%S.%f}'"}, **({"TIMEZONE": f"'{fuso}'"} if fuso else {}))
    h = "".join(f"{k:<8}= {v}".ljust(80) for k, v in c.items()) + "END".ljust(80); d = (np.clip(img, 0, 65535) - 32768).astype(">i2").tobytes()
    with open(p, "wb") as f: f.write(h.ljust(-(-len(h) // 2880) * 2880).encode() + d.ljust(-(-len(d) // 2880) * 2880, b"\0"))
def prova(nome_t, w, a, focale, vera, pixel, colori, fuso):
    w2, a2 = w // 2, a // 2; dipiu.ottica(2 * 206.265 * pixel / vera, w2, a2); scala = dipiu.SCALA
    rng = np.random.default_rng(7); cielo = dipiu.Cielo(TLE, LUOGO); t0 = dt.datetime(2026, 3, 1, 19, 0, tzinfo=dt.timezone.utc)
    for m in range(0, 600, 2):      # primo satellite illuminato e alto sull'orizzonte
        t = t0 + dt.timedelta(minutes=m); v, luce = cielo.dove(np.arange(len(TLE)), [t]); z = cielo.qui.at(cielo.ts.from_datetime(t)).position.km; alt = v[:, 0] @ (z / np.linalg.norm(z)); k = int(np.nanargmax(np.where(luce[:, 0], alt, -1)))
        if alt[k] > .85: break
    q = v[k, 0]; ra, dec = math.degrees(math.atan2(q[1], q[0])) % 360, math.degrees(math.asin(q[2])); inizio = t - dt.timedelta(seconds=5); c = (ra, dec); lim = 1.35 * math.hypot(w2, a2) / 2
    n = int(900 * (lim / 986) ** 2 * .8); st = rng.uniform(-lim, lim, (n, 2)); mag = np.sort(rng.uniform(6, 12.5, n)); gaia = np.c_[np.array([dipiu.ripiano(p, c) for p in st]), mag]
    traccia = [xy for i, _, xy in cielo.passaggi(inizio, 10, ra, dec, c, raggio=2.2 * dipiu.SEMI, prima=0) if i == k][0]
    with tempfile.TemporaryDirectory() as D:
        os.makedirs(f"{D}/pose"); os.makedirs(f"{D}/ris/img"); os.makedirs(f"{D}/ris/notti")
        for n in range(12):
            g = np.zeros((a2, w2), np.float32); o = np.array([w2 / 2, a2 / 2]) + rng.uniform(-6, 6, 2)
            for (x, y), m in zip(st + o, mag):
                if 6 < x < w2 - 7 and 6 < y < a2 - 7: Y, X = np.mgrid[int(y)-5:int(y)+6, int(x)-5:int(x)+6]; g[int(y)-5:int(y)+6, int(x)-5:int(x)+6] += 4000 * 10 ** (-.4 * (m - 9)) * np.exp(-((X - x) ** 2 + (Y - y) ** 2) / 3)
            if n == 6: s = np.zeros_like(g); cv2.polylines(s, [np.int32(traccia + o)], False, 90., 2); g += cv2.GaussianBlur(s, (0, 0), 1)
            fits(f"{D}/pose/Light_{n:02d}.fit", 1000 + np.repeat(np.repeat(g, 2, 0), 2, 1) + rng.normal(0, 25, (a, w)).astype(np.float32), inizio + dt.timedelta(seconds=12 * (n - 6)), ra, dec, w, a, focale, pixel, colori, fuso)
        dipiu.gaia = lambda *_: gaia; dipiu.orbite = lambda *_: TLE; dipiu.asteroidi = lambda *_: []; dipiu.anagrafe = lambda *_: dict(lancio="2026-01-08"); dipiu.ottica(9, 100, 100)      # niente rete, e scala da ritrovare
        notti, scarti = dipiu.trova([f"{D}/pose"]); (nome, pose), = notti.items(); r = dipiu.notte(nome, pose, types.SimpleNamespace(processi=2, uscita=f"{D}/ris"), LUOGO, D)
        dipiu.scrivi(f"{D}/ris/notti/a.json", dipiu.json.dumps(r).encode()); dipiu.rapporto(f"{D}/ris"); pag = open(f"{D}/ris/rapporto.html", encoding="utf-8").read(); assert f"PROVA {k}" in pag and "_colore.jpg" in pag
        z = dipiu.condividi([f"{D}/pose"], f"{D}/ris", 5); os.makedirs(f"{D}/zip")      # pacchetto da condividere: senza luogo, e ancora leggibile dal programma
        with zipfile.ZipFile(z) as q: q.extractall(f"{D}/zip")
        n2, _ = dipiu.trova([f"{D}/zip"]); v2, = n2.values(); assert len(v2) == 5 and not any(k.startswith("SITE") for x in v2 for k in x["h"]) and v2[0]["t"] in [x["t"] for x in pose] and np.array_equal(dipiu.verde(v2[0]["p"], v2[0]["h"]), next(dipiu.verde(x["p"], x["h"]) for x in pose if x["t"] == v2[0]["t"]))
    S = [(i, s) for i, e in enumerate(r["pose"]) for s in e["strisce"] if not s["ripetuta"]]; trovato = [s["cand"][0]["nome"] for i, s in S if i == 6 and s["esito"] == "identificato"]
    ok = r["risolte"] == 12 and len(S) == 1 and trovato == [f"PROVA {k}"] and abs(r["scala"] / scala - 1) < .002
    print(f"{nome_t}: {'OK' if ok else 'ERRORE / FAILED'}   campi risolti / plate-solved: {r['risolte']}/12   scala / scale: {r['scala']:.3f} ({scala:.3f})   strisce / streaks: {len(S)}   riconosciuto / identified: {trovato} (PROVA {k})"); return ok
if __name__ == "__main__": sys.exit(not all([prova(x, *TELESCOPI[x]) for x in sys.argv[1:] or TELESCOPI]))
