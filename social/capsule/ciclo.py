#!/usr/bin/env python3
"""Ciclo di risposta delle Capsule Dark-Social: dopo 48 ore legge gli Insights di ogni capsula uscita
e decide cosa farne in base al rapporto invii / copertura (condivisioni in privato diviso account raggiunti).

Scrive social/capsule/esiti.json (dati) e social/capsule/ESITI.md (tabella leggibile).
Non pubblica, non cancella e non modifica nulla su Instagram: le decisioni restano proposte per Davide.

Uso:
  python3 social/capsule/ciclo.py           # con IG_ACCESS_TOKEN (lo stesso di publish.py e misure.py)
  python3 social/capsule/ciclo.py --prova   # senza rete: rilegge esiti.json e rigenera solo ESITI.md

Soglie (dalla guida operativa, da trattare come punto di partenza e da ricalibrare sui nostri dati):
  sotto 0,5%      scarta l'angolazione
  0,5% - 1%       zona grigia (la guida non la copre): rifai l'aggancio una volta, poi scarta
  1% - 2%         formato solido: ottimizza l'aggancio dei primi 3 secondi
  sopra 2%        serializza: 4 varianti con lo stesso schema, cambiando solo il destinatario
Con meno di COPERTURA_MIN account raggiunti il rapporto non è affidabile (1 invio su 40 = 2,5%):
la capsula resta «in osservazione» fino a 7 giorni, poi si giudica con quello che c'è.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUI = Path(__file__).resolve().parent
SOCIAL = QUI.parent
sys.path.insert(0, str(SOCIAL))

ESITI_JSON, ESITI_MD = QUI / "esiti.json", QUI / "ESITI.md"
CAPSULA = re.compile(r"^cap\d\d-")
ATTESA = timedelta(hours=48)
OSSERVAZIONE_MAX = timedelta(days=7)
COPERTURA_MIN = 150
METRICHE = ["reach", "shares", "saved", "likes", "comments", "views", "ig_reels_avg_watch_time", "reels_skip_rate"]
SOGLIE = [(0.5, "scarta"), (1.0, "rifai aggancio"), (2.0, "ottimizza aggancio"), (float("inf"), "serializza")]
AZIONE = {
    "scarta": "Angolazione troppo generica: non riproporla.",
    "rifai aggancio": "Zona grigia: riscrivi solo la riga dei primi 3 secondi e riprova una volta.",
    "ottimizza aggancio": "Formato solido: prova 2 agganci diversi sullo stesso atto e sigillo.",
    "serializza": "Vincente: 4 varianti con lo stesso schema (colleghi, partner, amici, famiglia).",
    "in osservazione": "Copertura ancora bassa: si rilegge al prossimo giro.",
    "in attesa": "Uscita da meno di 48 ore.",
}


def verdetto(reach, shares, eta):
    if eta < ATTESA:
        return None, "in attesa"
    if reach < COPERTURA_MIN and eta < OSSERVAZIONE_MAX:
        return (100.0 * shares / reach if reach else 0.0), "in osservazione"
    r = 100.0 * shares / reach if reach else 0.0
    for soglia, nome in SOGLIE:
        if r < soglia:
            return r, nome
    return r, "serializza"


def leggi(media_id, token):
    import publish
    try:
        r = publish.call(publish.IG_API, "GET", f"{media_id}/insights", token, {"metric": ",".join(METRICHE)})
    except publish.ApiError:   # reels_skip_rate o views possono mancare: si ripiega sulle metriche essenziali
        r = publish.call(publish.IG_API, "GET", f"{media_id}/insights", token, {"metric": "reach,shares,saved,likes,views"})
    out = {}
    for m in r.get("data", []):
        v = (m.get("values") or [{}])[0].get("value", m.get("total_value", {}).get("value"))
        if v is not None:
            out[m["name"]] = v
    return out


def banca():
    b = json.loads((QUI / "capsule.json").read_text(encoding="utf-8"))
    return {f"{c['id']}-{c['slug']}": c for c in b["capsule"]}


def manuali(token):
    """Prova A/B: capsule pubblicate a mano dall'app (con un audio di tendenza). In capsule.json hanno
    "pubblicazione": "manuale" e "link": permalink del Reel; qui si ritrovano media_id e ora tra gli ultimi contenuti."""
    import publish
    voci = {c["link"].rstrip("/"): f"{c['id']}-{c['slug']}" for c in banca().values()
            if c.get("pubblicazione") == "manuale" and c.get("link")}
    if not voci:
        return {}
    me = publish.call(publish.IG_API, "GET", "me", token, {"fields": "user_id"})
    uid = me.get("user_id") or me.get("id")
    r = publish.call(publish.IG_API, "GET", f"{uid}/media", token, {"fields": "id,permalink,timestamp", "limit": "100"})
    out = {}
    for m in r.get("data", []):
        pid = voci.get((m.get("permalink") or "").rstrip("/"))
        if pid:
            ts = m["timestamp"].replace("+0000", "+00:00")
            out[pid] = {"instagram": {"media_id": m["id"], "link": m["permalink"], "ora_utc": ts}, "manuale": True}
    return out


def aggiorna(token, ora=None):
    ora = ora or datetime.now(timezone.utc)
    pub = json.loads((SOCIAL / "published.json").read_text(encoding="utf-8"))["pubblicati"]
    pub = {**pub, **manuali(token)}
    esiti = json.loads(ESITI_JSON.read_text(encoding="utf-8")) if ESITI_JSON.exists() else {}
    for pid, stato in pub.items():
        ig = stato.get("instagram") or {}
        if not CAPSULA.match(pid) or not ig.get("media_id"):
            continue
        vecchio = esiti.get(pid, {})
        if vecchio.get("chiuso"):
            continue
        uscita = datetime.fromisoformat(ig["ora_utc"])
        eta = ora - uscita
        m = leggi(ig["media_id"], token) if eta >= ATTESA else {}
        rapporto, decisione = verdetto(m.get("reach", 0), m.get("shares", 0), eta)
        esiti[pid] = {"uscito": ig["ora_utc"], "audio": "tendenza (a mano)" if stato.get("manuale") else "MusicAI con licenza", "letto": ora.isoformat(timespec="seconds"), "link": ig.get("link", ""),
                      **m, "invii_su_copertura": None if rapporto is None else round(rapporto, 2), "decisione": decisione,
                      "chiuso": decisione not in ("in attesa", "in osservazione")}
    ESITI_JSON.write_text(json.dumps(esiti, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return esiti


def scrivi_md(esiti):
    b = banca()
    righe = ["# Esiti delle Capsule Dark-Social", "",
             f"Aggiornato: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. File scritto da `social/capsule/ciclo.py`: non modificarlo a mano.", "",
             "Rapporto = invii in privato / account raggiunti × 100. Soglie: sotto 0,5% scarta · 0,5-1% rifai l'aggancio · 1-2% ottimizza · sopra 2% serializza. "
             f"Sotto {COPERTURA_MIN} account raggiunti il rapporto non è affidabile e la capsula resta in osservazione fino a 7 giorni.", "",
             "| Capsula | Matrice | Audio | Uscita | Copertura | Invii | Rapporto | Visione media | Salto | Decisione |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for pid, e in sorted(esiti.items(), key=lambda kv: kv[1]["uscito"]):
        c = b.get(pid, {})
        rap = "–" if e.get("invii_su_copertura") is None else f"{e['invii_su_copertura']:.2f}%".replace(".", ",")
        vis = f"{e['ig_reels_avg_watch_time'] / 1000:.1f} s" if e.get("ig_reels_avg_watch_time") else "–"
        salto = f"{e['reels_skip_rate']}%" if e.get("reels_skip_rate") is not None else "–"
        righe.append(f"| [{pid}]({e.get('link', '')}) | {c.get('matrice', '')} | {e.get('audio', '')} | {e['uscito'][:10]} | {e.get('reach', '–')} | {e.get('shares', '–')} | {rap} | {vis} | {salto} | **{e['decisione']}** |")
    righe += ["", "## Cosa fare", ""]
    for nome, testo in AZIONE.items():
        ids = [p for p, e in esiti.items() if e["decisione"] == nome]
        if ids:
            righe.append(f"- **{nome}** ({', '.join(sorted(ids))}): {testo}")
    ESITI_MD.write_text("\n".join(righe) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prova", action="store_true")
    a = ap.parse_args()
    if a.prova:
        esiti = json.loads(ESITI_JSON.read_text(encoding="utf-8")) if ESITI_JSON.exists() else {}
    else:
        token = os.environ.get("IG_ACCESS_TOKEN")
        if not token:
            sys.exit("::error::manca IG_ACCESS_TOKEN")
        esiti = aggiorna(token)
    scrivi_md(esiti)
    print(f"Capsule lette: {len(esiti)}")


if __name__ == "__main__":
    main()
