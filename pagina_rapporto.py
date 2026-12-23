"""La pagina del rapporto: una scheda per ogni oggetto riconosciuto, in italiano o inglese. Usata da dipiu.py; tutto ciò che scrive viene dai cataloghi."""
import datetime as dt, html, json, re, urllib.parse
E = lambda s: html.escape(str(s))
F = {      # frasi: italiano, inglese
"titolo": ("Nelle foto c'è di più", "There's more in the pictures"), "sotto": ("Chi è passato davanti alle tue foto", "Who passed in front of your pictures"),
"riepilogo": ("Notti: {n} · pose: {p} · satelliti, razzi e rottami riconosciuti: {s} · asteroidi e comete trovati: {a}", "Nights: {n} · frames: {p} · satellites, rockets and debris identified: {s} · asteroids and comets found: {a}"),
"notte": ("notte del {}", "night of {}"), "niente": ("Niente da segnalare in queste notti", "Nothing to report on these nights"), "nulla": ("Nessun oggetto riconosciuto in questa notte.", "No object identified on this night."),
"satellite": ("satellite", "satellite"), "razzo": ("stadio di razzo", "rocket stage"), "rottame": ("rottame spaziale", "space debris"), "oggetto": ("oggetto ancora senza nome nel catalogo", "object still unnamed in the catalogue"),
"probabile": ("probabile", "likely"), "prob_nota": ("La posizione o l'orario non coincidono del tutto, oppure c'è più di un candidato: prendilo come un'ipotesi.", "Position or timing do not match perfectly, or there is more than one candidate: take it as a hypothesis."),
"lanciato": ("È stato lanciato {}.", "It was launched {}."), "partito": ("Viene dal lancio {}.", "It comes from the launch {}."),
"passaggio": ("Quando l'hai fotografato era a circa {} km di quota, a {} km da te.", "When you photographed it, it was about {} km up, {} km away from you."),
"geo": ("È in orbita geosincrona: fa un giro in un giorno, come la Terra.", "It is in a geosynchronous orbit: one turn a day, like the Earth."), "gira": ("Fa un giro attorno alla Terra in {}.", "It goes around the Earth in {}."),
"anno": ("Lancio", "Launch"), "quota": ("Quota al passaggio", "Altitude at the pass"), "distanza": ("Distanza da te", "Distance from you"), "orbita": ("Orbita", "Orbit"), "da_a": ("da {} a {} km", "{} to {} km"), "incl": ("Inclinazione", "Inclination"), "giro": ("Un giro", "One orbit"), "norad": ("Numero NORAD", "NORAD number"), "codice": ("Codice internazionale", "International designator"), "scarto": ("Scarto dalla posizione prevista", "Offset from the predicted position"),
"posa": ("{} UTC, posa da {} s", "{} UTC, {} s frame"), "altre": ("visto in {} pose", "seen in {} frames"), "evid": ("Evidenzia", "Highlight"), "cerca": ("Cerca la sua storia", "Look up its story"), "scheda": ("Scheda con data di lancio e Paese", "Page with launch date and country"), "originale": ("Posa intera", "Full frame"),
"somma": ("somma di {} pose, campo {}′", "sum of {} frames, field {}′"), "cerchio": ("Cerchio", "Circle"), "pausa": ("Pausa", "Pause"), "avvia": ("Avvia", "Play"), "film": ("{} pose, campo {}′, nord in alto", "{} frames, field {}′, north is up"),
"asteroide": ("asteroide", "asteroid"), "cometa": ("cometa", "comet"), "ast_testo": ("Quella notte era a circa {} milioni di km dalla Terra. Durante le tue pose si è spostato di {}″ rispetto alle stelle.", "That night it was about {} million km from the Earth. During your frames it moved by {}″ against the stars."),
"ast_debole": ("In una posa singola è molto debole: il programma l'ha trovato sommando le pose lungo il suo percorso, e l'immagine mostra quella somma.", "It is very faint in a single frame: the program found it by adding the frames along its path, and the image shows that sum."),
"mag": ("Magnitudine prevista", "Predicted magnitude"), "terra": ("Distanza dalla Terra", "Distance from the Earth"), "milioni": ("{} milioni di km", "{} million km"), "gruppo": ("Gruppo", "Group"), "moto": ("Moto apparente", "Apparent motion"), "ora": ("{}″ all'ora", "{}″ per hour"), "sn": ("Segnale / rumore", "Signal / noise"), "numero": ("Numero", "Number"),
"ignoti": ("Strisce senza nome ({})", "Unnamed streaks ({})"), "ignoti_nota": ("Quasi sempre sono stelle mosse, riflessi, nebulose brillanti o aerei. Guardale prima di pensare a un oggetto misterioso: se è una linea sottile e dritta, che attraversa la foto, vale la pena indagare.", "They are nearly always moved stars, reflections, bright nebulae or planes. Look at them before thinking of a mystery object: a thin, straight line crossing the picture is worth investigating."),
"deboli": ("Asteroidi noti nel campo, ma non visibili ({})", "Known asteroids in the field, but not visible ({})"), "incerto": ("forse", "maybe"),
"numeri": ("Numeri e controlli", "Figures and checks"), "campo": ("{} pose, {} con le stelle riconosciute.", "{} frames, {} plate-solved."), "mosso": ("{} tratti scartati perché il telescopio si stava muovendo.", "{} trails discarded because the telescope was moving."), "controllo": ("Riprovando con l'orologio sbagliato di mezz'ora: {} riconoscimenti casuali su {} (devono essere vicini a zero).", "Trying again with the clock wrong by half an hour: {} chance identifications out of {} (they should be close to zero)."), "saltata": ("Notte saltata", "Night skipped"),
"fonti": ("Orbite: SatChecker (IAU CPS). Asteroidi: SkyBoT (IMCCE). Stelle: Gaia (ESA). Rapporto creato con", "Orbits: SatChecker (IAU CPS). Asteroids: SkyBoT (IMCCE). Stars: Gaia (ESA). Report made with")}
# inizio del nome (o testo contenuto, se comincia con *) -> descrizione italiana, inglese
FAMIGLIE = [r.split("|") for r in """*GLONASS|satellite russo per la navigazione (GLONASS)|Russian navigation satellite (GLONASS)
*GALILEO|satellite europeo per la navigazione (Galileo)|European navigation satellite (Galileo)
STARLINK|satellite di SpaceX per Internet (Starlink)|SpaceX Internet satellite (Starlink)
ONEWEB|satellite per Internet (OneWeb)|Internet satellite (OneWeb)
KUIPER|satellite di Amazon per Internet|Amazon Internet satellite
QIANFAN|satellite cinese per Internet (Qianfan)|Chinese Internet satellite (Qianfan)
HULIANWANG|satellite cinese per Internet|Chinese Internet satellite
IRIDIUM|satellite per la telefonia (Iridium)|satellite phone network (Iridium)
GLOBALSTAR|satellite per la telefonia (Globalstar)|satellite phone network (Globalstar)
NAVSTAR|satellite americano per la navigazione (GPS)|American navigation satellite (GPS)
BEIDOU|satellite cinese per la navigazione (BeiDou)|Chinese navigation satellite (BeiDou)
FENGYUN|satellite meteorologico cinese|Chinese weather satellite
NOAA|satellite meteorologico americano|American weather satellite
DMSP|satellite meteorologico militare americano|American military weather satellite
METEOR|satellite meteorologico sovietico o russo|Soviet or Russian weather satellite
YAOGAN|satellite cinese per l'osservazione della Terra|Chinese Earth observation satellite
FLOCK|piccolo satellite che fotografa la Terra (Planet)|small satellite photographing the Earth (Planet)
INTELSAT|satellite per le telecomunicazioni|communications satellite
ECHOSTAR|satellite per le telecomunicazioni|communications satellite
COSMOS|satellite sovietico o russo della serie Cosmos|Soviet or Russian satellite of the Cosmos series
USA |satellite militare americano|American military satellite""".split("\n")]
ORIGINE = [r.split("|") for r in """CZ-|Lunga Marcia, Cina|Long March, China
SL-|sovietico o russo|Soviet or Russian
BREEZE|Breeze-M, Russia|Breeze-M, Russia
FREGAT|Fregat, Russia|Fregat, Russia
ARIANE|Ariane, Europa|Ariane, Europe
VEGA|Vega, Europa|Vega, Europe
FALCON|Falcon, Stati Uniti|Falcon, United States
DELTA|Delta, Stati Uniti|Delta, United States
ATLAS|Atlas, Stati Uniti|Atlas, United States
TITAN|Titan, Stati Uniti|Titan, United States
THOR|Thor, Stati Uniti|Thor, United States
SCOUT|Scout, Stati Uniti|Scout, United States
PEGASUS|Pegasus, Stati Uniti|Pegasus, United States
H-2|Giappone|Japan
PSLV|India|India
GSLV|India|India""".split("\n")]
CLASSI = {"MB": ("fascia principale, fra Marte e Giove", "main belt, between Mars and Jupiter"), "Trojan": ("troiano di Giove, sulla stessa orbita del pianeta", "Jupiter Trojan, sharing the planet's orbit"), "NEA": ("passa vicino all'orbita della Terra", "comes near the Earth's orbit"), "Mars-Crosser": ("attraversa l'orbita di Marte", "crosses the orbit of Mars"), "Hungaria": ("gruppo Hungaria, bordo interno della fascia", "Hungaria group, inner edge of the belt"), "KBO": ("oltre Nettuno", "beyond Neptune"), "Centaur": ("centauro, fra Giove e Nettuno", "Centaur, between Jupiter and Neptune"), "Comet": ("cometa", "comet")}
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(), "January February March April May June July August September October November December".split()
CSS = """:root{--fondo:#0d1117;--testo:#d8dee9;--tenue:#8b949e;--oro:#ffc34d;--si:#58a6ff;--riga:#21262d}
*{box-sizing:border-box}body{margin:0;background:var(--fondo);color:var(--testo);font:17px/1.6 -apple-system,Segoe UI,Roboto,sans-serif}a{color:var(--si)}main{max-width:900px;margin:0 auto;padding:30px 20px 60px}
h1{margin:0;font-size:34px;line-height:1.2}h2{margin:46px 0 4px;padding-top:22px;border-top:1px solid var(--riga);font-size:27px}h2 small{font-weight:400;font-size:17px;color:var(--tenue)}h3{font-size:25px;line-height:1.25;margin:0;overflow-wrap:anywhere}
.sotto{font-size:20px;margin:2px 0 10px}.nota{color:var(--tenue);font-size:15px}.tipo{margin:0;color:var(--oro);font-size:15px}.tipo b{border:1px solid;border-radius:4px;padding:0 6px;font-weight:400;margin-left:6px}.avviso{color:var(--oro);font-size:15px}
article{padding:26px 0 18px;scroll-margin-top:10px}article+article{border-top:1px solid var(--riga)}article svg{display:block;width:100%;max-height:640px;margin:14px auto 0;border-radius:4px;background:#000}.film svg{max-width:520px}.somma svg{max-width:400px}.somma circle{stroke-width:.8!important}
line,.cerchio circle{stroke:#ffb000;fill:none}.cerchio circle{stroke-width:1.5}.senza .segno{display:none}svg text{fill:#cfd4dc;font:14px system-ui}
.comandi{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:10px 0;color:var(--tenue);font-size:15px}button{font:inherit;background:#161b22;color:inherit;border:1px solid #45505f;border-radius:6px;padding:4px 14px;cursor:pointer}button[aria-pressed=true]{border-color:#ffb000;color:var(--oro)}
dl{margin:14px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));column-gap:34px}dl div{display:flex;justify-content:space-between;gap:16px;border-bottom:1px solid var(--riga);padding:5px 0;font-size:15px}dt{color:var(--tenue)}dd{margin:0;text-align:right}
details{border-top:1px solid var(--riga);padding:10px 0}summary{cursor:pointer;color:var(--tenue)}.g{display:flex;flex-wrap:wrap;gap:14px}.g figure{margin:0;width:150px;font-size:13px;line-height:1.4}.g img,.g svg{width:150px;display:block}.g line{opacity:.7}ul{padding-left:20px}
@media(max-width:700px){h1{font-size:29px}dl{grid-template-columns:1fr}}"""
JS = """document.querySelectorAll('.evid').forEach(b=>b.onclick=()=>b.setAttribute('aria-pressed',!b.closest('article').classList.toggle('senza')));
document.querySelectorAll('.film:not(.somma)').forEach(f=>{const c=JSON.parse(f.dataset.cerchi),o=JSON.parse(f.dataset.ore),im=f.querySelector('image'),k=f.querySelector('circle'),t=f.querySelector('text'),H=+im.getAttribute('height'),p=f.querySelector('.play');let i=0,fine=0,via=!matchMedia('(prefers-reduced-motion: reduce)').matches;
 const mostra=()=>{im.setAttribute('x',-H*i);k.setAttribute('cx',c[i][0]);k.setAttribute('cy',c[i][1]);t.textContent=o[i]+' UTC';p.textContent=via?p.dataset.p:p.dataset.v};
 setInterval(()=>{if(!via||(i==c.length-1&&fine++<3))return;fine=0;i=(i+1)%c.length;mostra()},c.length<6?900:350);p.onclick=()=>{via=!via;mostra()};mostra()});"""

def pagina(N, lingua, avviso):
    L = 0 if lingua == "it" else 1; t = lambda k, *a, **b: F[k][L].format(*a, **b) if a or b else F[k][L]
    def num(x, d=0): s = f"{x:,.{d}f}"; return s if L else s.translate({44: ".", 46: ","})
    def tondo(x): return num(round(x, -1) if x < 10000 else round(x, -2))
    def data(s): y, m, g = s.split("-"); return f"{int(g)} {MESI[L][int(m) - 1]} {y}"
    def notte_del(g): return t("notte", data(g)).replace("del 8 ", "dell'8 ").replace("del 11 ", "dell'11 ")
    def durata(m): h, r = divmod(round(m), 60); return f"{h} h {r} min" if h else f"{r} min"
    def dati(R): return "<dl>" + "".join(f"<div><dt>{t(k)}</dt><dd>{E(v)}</dd></div>" for k, v in R if v not in ("", None)) + "</dl>"
    def tipo(nome, cat=""):
        n = nome.upper(); razzo, rott = "R/B" in n or cat == "ROCKET BODY", " DEB" in n or n.endswith("DEB") or "TANK" in n or cat == "DEBRIS"; fam = next((f[1 + L] for f in FAMIGLIE if (f[0][1:] in n if f[0][0] == "*" else n.startswith(f[0]))), "")
        if razzo or rott: o = next((f[1 + L] for f in ORIGINE if n.startswith(f[0])), "") or (fam if rott else ""); return t("razzo" if razzo else "rottame") + (f" ({o})" if o and "(" not in o else f": {o}" if o else "")
        return t("oggetto") if n.startswith(("OBJECT", "TBA")) else fam or t("satellite")
    def satellite(n, V, W, H):
        e, s = max(V, key=lambda v: v[1]["z"]); q, d = s["cand"][0], s.get("dati") or {}; nome = q["nome"]; ty = tipo(nome, d.get("tipo", "")); anno = data(d["lancio"]) if d.get("lancio") else (d.get("codice") or "")[:4]; quando = ("il " if d.get("lancio") else "nel ", "on " if d.get("lancio") else "in ")[L] + anno; P = s["p"]; prob = all(v[1]["esito"] != "identificato" for v in V); T = []
        if anno: T.append(t("lanciato" if "R/B" not in nome and "DEB" not in nome else "partito", quando if "R/B" not in nome and "DEB" not in nome or L else quando.replace("il ", "del ").replace("nel ", "del ")).replace(" il 8 ", " l'8 ").replace(" il 11 ", " l'11 ").replace(" del 8 ", " dell'8 ").replace(" del 11 ", " dell'11 "))
        if d: T += [t("passaggio", tondo(d["quota"]), tondo(d["distanza"])), t("geo") if 1400 < d["giro"] < 1470 else t("gira", durata(d["giro"]))]
        if prob: T.append(t("prob_nota"))
        x0, x1 = sorted((P[0][0], P[1][0])); y0, y1 = sorted((P[0][1], P[1][1])); z = W / 540; h = min(H, max(.563 * W, y1 - y0 + 60 * z)); y = min(max(0, (y0 + y1) / 2 - h / 2), H - h); u = ((P[1][0] - P[0][0]), (P[1][1] - P[0][1])); m = (u[0] ** 2 + u[1] ** 2) ** .5 or 1; o = (-u[1] / m * 7 * z, u[0] / m * 7 * z)
        righe = "".join(f'<line x1="{P[0][0] + g * o[0]:.1f}" y1="{P[0][1] + g * o[1]:.1f}" x2="{P[1][0] + g * o[0]:.1f}" y2="{P[1][1] + g * o[1]:.1f}"/>' for g in (-1, 1)); debole = s["z"] < 40; f = e.get("foto") or e.get("img")
        return f'''<article id="{E(n)}-{E(q["norad"])}"{'' if debole else ' class="senza"'}><p class="tipo">{E(ty)}{f"<b>{t('probabile')}</b>" if prob else ""}</p><h3>{E(nome)}</h3>
<svg viewBox="0 {y:.0f} {W} {h:.0f}" role="img" aria-label="{E(nome)}"><image href="{f}" width="{W}" height="{H}"/><g class="segno" style="stroke-width:{.8 * z:.1f}">{righe}</g></svg>
<p class="comandi"><button class="evid" aria-pressed="{str(debole).lower()}">{t("evid")}</button><span>{t("posa", e["t"][11:19], format(e["exp"], "g"))}{", " + t("altre", len(V)) if len(V) > 1 else ""}</span><a href="{f}">{t("originale")}</a></p>
<p>{" ".join(T)}</p>{dati([("anno", anno), ("quota", d and tondo(d["quota"]) + " km"), ("distanza", d and tondo(d["distanza"]) + " km"), ("orbita", d and (t("da_a", tondo(d["minima"]), tondo(d["massima"])) if tondo(d["minima"]) != tondo(d["massima"]) else tondo(d["massima"]) + " km")), ("incl", d and num(d["incl"], 1) + "°"), ("giro", d and durata(d["giro"])), ("norad", q["norad"]), ("codice", d.get("codice")), ("scarto", num(q["dist"], 1) + "′")])}
<p><a href="https://www.n2yo.com/satellite/?s={E(q["norad"])}">{t("scheda")}</a> · <a href="https://duckduckgo.com/?q={urllib.parse.quote(f'{nome} NORAD {q["norad"]}')}">{t("cerca")}</a></p></article>'''
    def asteroide(n, x, scala):
        com = x["classe"].lower().startswith("comet") or re.match(r"[CP]/", x["nome"]); f = x["sn"] >= 25 and x.get("film"); km = x["dist"] * 149.6; cl = next((v[L] for k, v in CLASSI.items() if x["classe"].startswith(k)), x["classe"]); num_ = x["num"] if x["num"] != "-" else ""
        quadro = f'''<div class="film" data-cerchi='{json.dumps(f["cerchi"])}' data-ore='{json.dumps(f["ore"])}'><svg viewBox="0 0 {f["lato"]} {f["lato"]}" role="img" aria-label="{E(x["nome"])}"><image href="{f["img"]}" width="{f["lato"] * len(f["ore"])}" height="{f["lato"]}"/><g class="cerchio segno"><circle r="20"/></g><text x="12" y="{f["lato"] - 14}"></text></svg>
<p class="comandi"><button class="play" data-v="{t("avvia")}" data-p="{t("pausa")}">{t("pausa")}</button><button class="evid" aria-pressed="true">{t("cerchio")}</button><span>{t("film", f["pose"], num(f["campo"], 1))}</span></p></div>''' if f else f'''<div class="film somma"><svg viewBox="0 0 205 205" role="img" aria-label="{E(x["nome"])}"><image href="{x["img"]}" width="205" height="205"/><g class="cerchio segno"><circle cx="102.5" cy="102.5" r="16"/></g></svg>
<p class="comandi"><button class="evid" aria-pressed="true">{t("cerchio")}</button><span>{t("somma", x["pose"], num(41 * scala / 60, 1))}</span></p></div>'''
        return f'''<article id="{E(n)}-{E(x["nome"])}"><p class="tipo">{t("cometa" if com else "asteroide")}</p><h3>{E(num_ + " " if num_ else "")}{E(x["nome"])}</h3>{quadro}
<p>{t("ast_testo", num(km), num(x["spostamento"]))}{" " + t("ast_debole") if x["sn"] < 25 else ""}</p>{dati([("gruppo", cl), ("terra", t("milioni", num(km))), ("mag", num(x["mag"], 1)), ("moto", t("ora", num(x["moto"]))) if x.get("moto") else ("moto", ""), ("sn", num(x["sn"], 1))])}
<p><a href="https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr={urllib.parse.quote(num_ or x["nome"])}">NASA JPL</a></p></article>'''
    corpo, vuote, ns, na = [], [], 0, 0
    for n in N:
        g, ogg = n["nome"].split(" ", 1); W, H = n.get("lati", (540, 960)); tit = f'{E(ogg)} <small>{notte_del(g)}</small>'
        if n.get("errore"): vuote.append(f"<li>{tit}: {t('saltata')}, {E(avviso(n['errore']))}</li>"); continue
        S = [(e, s) for e in n["pose"] for s in e["strisce"] if not s["ripetuta"]]; per = {}
        for e, s in S:
            if s.get("cand"): per.setdefault(s["cand"][0]["norad"], []).append((e, s))
        A = sorted((x for x in n["asteroidi"] if x["esito"] == "trovato"), key=lambda x: x["mag"]); sch = [satellite(n["nome"], v, W, H) for v in sorted(per.values(), key=lambda v: (all(q[1]["esito"] != "identificato" for q in v), -max(q[1]["z"] for q in v)))] + [asteroide(n["nome"], x, n.get("scala", 4.748)) for x in A]; ns += len(per); na += len(A)
        ign = [(e, [s for s in e["strisce"] if not s["ripetuta"] and s.get("esito", "ignoto") == "ignoto"]) for e in n["pose"]]; ign = [v for v in ign if v[1]]; deb = [x for x in n["asteroidi"] if x["esito"] in ("incerto", "non visibile", "si muove troppo poco", "poche pose")]; mossi = sum(s.get("esito") == "telescopio in movimento" for _, s in S); code = "".join(f'<p class="avviso">{E(avviso(x))}</p>' for x in n["avvisi"])
        if ign: code += f'<details><summary>{t("ignoti", sum(len(v[1]) for v in ign))}</summary><p class="nota">{t("ignoti_nota")}</p><div class="g">' + "".join(f'''<figure><a href="{e["img"]}"><svg viewBox="0 0 {W} {H}" style="stroke-width:{W / 270:.1f}"><image href="{e["img"]}" width="{W}" height="{H}"/>{"".join(f'<line x1="{s["p"][0][0] + W / 60 * k}" y1="{s["p"][0][1]}" x2="{s["p"][1][0] + W / 60 * k}" y2="{s["p"][1][1]}"/>' for s in B for k in (-1, 1))}</svg></a>{e["t"][11:19]} UTC</figure>''' for e, B in ign) + "</div></details>"
        if deb: code += f'<details><summary>{t("deboli", len(deb))}</summary><ul>' + "".join(f'<li>{E(x["nome"])}, mag {num(x["mag"], 1)}{" (" + t("incerto") + ")" if x["esito"] == "incerto" else ""}</li>' for x in sorted(deb, key=lambda x: x["mag"])) + "</ul></details>"
        falsi, prove = n["controllo"]; code += f'<details><summary>{t("numeri")}</summary><p class="nota">{t("campo", n["n"], n["risolte"])} {t("mosso", mossi) if mossi else ""} {t("controllo", falsi, prove) if prove else ""}</p></details>'
        if sch or ign or n["avvisi"]: corpo.append(f'<section><h2>{tit}</h2>{"".join(sch) or "<p>" + t("nulla") + "</p>"}{code}</section>')
        else: vuote.append(f"<li>{tit}</li>")
    if vuote: corpo.append(f'<details><summary>{t("niente")} ({len(vuote)})</summary><ul>{"".join(vuote)}</ul></details>')
    return f'''<!doctype html><html lang="{lingua}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t("titolo")}</title><style>{CSS}</style></head><body><main>
<h1>{t("titolo")}</h1><p class="sotto">{t("sotto")}</p><p class="nota">{t("riepilogo", n=len(N), p=num(sum(n.get("n", 0) for n in N)), s=ns, a=na)}</p>
{"".join(corpo)}<p class="nota">{t("fonti")} <a href="https://github.com/dinobaldi/seestar-dipiu">Seestar dipiù</a>.</p></main><script>{JS}</script></body></html>'''
