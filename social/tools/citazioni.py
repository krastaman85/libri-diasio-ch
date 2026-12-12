"""Rubrica «Citazioni D. Iasio»: variabili dei Reel e voci del calendario.

Legge social/citazioni/citazioni.json e, nell'ordine del file, assegna una sera a ogni frase dal giorno «inizio» (dal 15/12/2026 solo martedi, giovedi e sabato: campo «cadenza»):
Reel alle 23:10 (Instagram e Facebook) e, nella stessa esecuzione, la Storia della stessa frase (campo "poi"
del Reel); l'orario 23:13 della Storia serve solo da ripiego se il Reel non esce.

Uso (dalla radice del repo):
  python3 social/tools/citazioni.py --vars        # scrive social/reels-src/vars/qNN-*.json
  python3 social/tools/citazioni.py --calendar    # aggiunge o aggiorna le voci qNN nel calendario (non tocca le pubblicate)
Render: social/reels-src/render-citazioni.sh (vedi README dei Reel).
"""
import json, sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATI = ROOT / "social" / "citazioni" / "citazioni.json"
CAL = ROOT / "social" / "calendar.json"
PUB = ROOT / "social" / "published.json"
VARS = ROOT / "social" / "reels-src" / "vars"

LIBRI = {
    "bug": ("Il Bug della Trasparenza", "bug", "B0HLN2VSJP", ["#NoirItaliano", "#LetteraturaNoir"]),
    "oblio": ("L’Economia dell’Oblio", "oblio", "B0HLMKWJZ5", ["#ThrillerPsicologico", "#ThrillerItaliano"]),
    "aritmetica": ("L’Aritmetica del Consenso", "aritmetica", "B0HM3Y19B6", ["#NoirItaliano", "#RomanzoNoir"]),
    "vuoto": ("Vuoto a rendere", "vuoto", "B0HM4HFK34", ["#RomanzoSatirico", "#CommediaNera"]),
}
COMMUNITY = ["#ScrittoriItaliani", "#BookstagramItalia", "#IoLeggo", "#ConsigliDiLettura", "#LibriDaLeggere", "#ScrittoriEmergenti"]
GEO = ["#Ticino", "#SvizzeraItaliana", "#ScrittoriSvizzeri", "#BookstagramSvizzera", "#LeggereInSvizzera", "#CulturaTicino"]
TONO_IRONICO = ["#UmorismoNero", "#Ironia", "#Satira"]
TONO_SERIO = ["#AltaTensione", "#LibriThriller", "#GialloItaliano"]


def carica():
    return json.loads(DATI.read_text(encoding="utf-8"))


def sere(d):
    """Sere della rubrica, una dopo l'altra dal giorno «inizio».
    Dal giorno cadenza.dal (decisione dell'utente del 7/12/2026) solo nei giorni cadenza.giorni
    (lunedi=0), saltando le date in cadenza.pause ([dal, al] inclusi), per esempio le settimane di lancio dei brani."""
    g = date.fromisoformat(d["inizio"])
    cad = d.get("cadenza")
    while True:
        ok = True
        if cad and g >= date.fromisoformat(cad["dal"]):
            s = g.isoformat()
            ok = g.weekday() in cad["giorni"] and not any(a <= s <= b for a, b in cad.get("pause", []))
        if ok:
            yield g
        g += timedelta(days=1)


def voci(d):
    """(numero, id, data, citazione) nell'ordine del file."""
    for (i, c), g in zip(enumerate(d["citazioni"]), sere(d)):
        n = i + 1
        yield n, f"q{n:02d}-{c['slug']}", g, c


def tag(n, c, fb):
    titolo, _, _, genere = LIBRI[c["libro"]]
    tono = TONO_IRONICO if c["ironica"] else TONO_SERIO
    # Vuoto è satirico per genere: sulle sue frasi non ironiche niente tag di satira (regola dell'utente).
    if c["libro"] == "vuoto" and not c["ironica"]:
        genere = ["#NoirItaliano", "#LetteraturaNoir"]
    if not fb:
        return [genere[0], tono[n % len(tono)], COMMUNITY[n % len(COMMUNITY)], COMMUNITY[(n + 3) % len(COMMUNITY)], GEO[n % len(GEO)]]
    out = genere + [tono[n % len(tono)], tono[(n + 1) % len(tono)]] + COMMUNITY[:3] + [COMMUNITY[3 + n % 3]] + [GEO[n % len(GEO)], GEO[(n + 1) % len(GEO)]]
    seen, res = set(), []
    for t in out:
        if t.lower() not in seen:
            seen.add(t.lower()); res.append(t)
    return res


APPUNTAMENTO = "Una frase ogni sera alle 23:10."


def appuntamento(d, g):
    """Riga d'appuntamento della didascalia: dal giorno cadenza.dal vale «appuntamento» di citazioni.json (7/12/2026)."""
    cad = d.get("cadenza")
    if cad and d.get("appuntamento") and g >= date.fromisoformat(cad["dal"]):
        return d["appuntamento"]
    return APPUNTAMENTO


def didascalia(n, c, fb, app=APPUNTAMENTO):
    # Dal 31/10/2026 (scelta dell'autore) le frasi delle 23:10 sono pensieri a sé, non pubblicità ai libri:
    # niente titolo, link o riga Kindle; solo la frase, la firma e l'appuntamento.
    righe = [f"«{c['testo']}»", "— D. Iasio", "", app]
    # Prova di gennaio 2027 (12/12/2026): le frasi con «destinatario» aprono con la riga «Mandala a chi…»
    if c.get("destinatario"):
        righe = [c["destinatario"], ""] + righe
    return "\n".join(righe) + "\n\n" + " ".join(tag(n, c, fb))


def scrivi_vars(d):
    for n, pid, _, c in voci(d):
        v = {"quote": c["testo"], "emphasis": c["enfasi"], "num": f"N. {n:02d}"}
        (VARS / f"{pid}.json").write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("variabili scritte")


def con_storia(d, g):
    """Vero se la sera g ha anche la Storia della frase: solo fino a «storie_fino» (decisione di Davide del 12/12/2026)."""
    fino = d.get("storie_fino")
    return not fino or g <= date.fromisoformat(fino)


def calendario(d):
    raw = CAL.read_bytes()
    crlf = b"\r\n" in raw
    cal = json.loads(raw.decode("utf-8"))
    pub = json.loads(PUB.read_text(encoding="utf-8"))["pubblicati"]
    nuove = []
    for n, pid, g, c in voci(d):
        sid = pid.replace("-", "s-", 1)
        reel = {"id": pid, "tipo": "reel", "quando": f"{g.isoformat()}T{d['ora_reel']}",
                "segmento": "Reel · Citazioni D. Iasio", "video": f"social/video/{pid}.mp4", "miniatura_ms": 12500,
                "didascalia": didascalia(n, c, False, appuntamento(d, g)), "didascalia_fb": didascalia(n, c, True, appuntamento(d, g)), "poi": sid}
        if not con_storia(d, g):
            # dal 15/12/2026 (decisione di Davide del 12/12) il Reel esce senza la Storia che lo ripete
            del reel["poi"]
            nuove.append(reel)
            continue
        storia = {"id": sid, "tipo": "storia", "quando": f"{g.isoformat()}T{d['ora_storia']}",
                  "segmento": "Storia · Citazioni D. Iasio", "immagine": f"social/img/story/{pid}.jpg"}
        nuove += [reel, storia]
    # la miniatura gia' fissata a mano (firma + 0,8 s) non va persa quando si rigenera
    # come le piattaforme scelte a mano (Storie solo Instagram): una rigenerazione non deve cambiarle (7/12/2026)
    vecchie = {p["id"]: p for p in cal["post"]}
    for p in nuove:
        for campo in ("miniatura_ms", "piattaforme"):
            if campo in vecchie.get(p["id"], {}):
                p[campo] = vecchie[p["id"]][campo]
    ids = {p["id"] for p in nuove} | {pid.replace("-", "s-", 1) for _, pid, g, _ in voci(d) if not con_storia(d, g)}
    tenute = [p for p in cal["post"] if p["id"] not in ids or p["id"] in pub]
    gia = {p["id"] for p in tenute}
    cal["post"] = sorted(tenute + [p for p in nuove if p["id"] not in gia], key=lambda x: x["quando"])
    txt = json.dumps(cal, indent=2, ensure_ascii=False) + "\n"
    CAL.write_bytes((txt.replace("\n", "\r\n") if crlf else txt).encode("utf-8"))
    print(f"calendario: {len(nuove)} voci della rubrica, {len(cal['post'])} in tutto")


if __name__ == "__main__":
    d = carica()
    if "--vars" in sys.argv:
        scrivi_vars(d)
    if "--calendar" in sys.argv:
        calendario(d)
