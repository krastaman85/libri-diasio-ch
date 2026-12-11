#!/usr/bin/env python3
"""Pubblica su Instagram e sulla Pagina Facebook i post di social/calendar.json.

Solo libreria standard. I token arrivano da variabili d'ambiente (Secret di GitHub,
mai nel repo):
  IG_ACCESS_TOKEN   token Instagram (API con Instagram Login). L'ID account si ricava con /me.
  FB_PAGE_TOKEN     token della Pagina Facebook (facoltativo: senza, si pubblica solo su Instagram)
  FB_PAGE_ID        ID della Pagina Facebook (obbligatorio se c'è FB_PAGE_TOKEN)

Uso:
  publish.py                 pubblica al massimo 1 post scaduto per piattaforma
  publish.py --dry-run       controlla token, immagine e didascalia senza pubblicare
  publish.py --id 03-...     forza un post preciso (test), ignorando data e finestra

Tipi di post in calendar.json: immagine (campo "immagine"), "tipo": "reel" (campo "video"),
"tipo": "carosello" (campo "immagini": da 2 a 10 file JPEG), "tipo": "storia" (campo "immagine": JPEG 1080x1920,
senza didascalia), "tipo": "testo" (solo Facebook: "didascalia" + "link" facoltativo, anteprima automatica).
Il campo facoltativo "piattaforme": ["instagram"] o ["facebook"] limita un post a una sola piattaforma.
Il campo facoltativo "poi": "<id>" abbina un secondo post (di solito la Storia della stessa frase): esce nella
stessa esecuzione, subito dopo il primo, senza aspettare il suo orario. Solo se il primo è uscito senza errori;
altrimenti resta in calendario con il suo orario, come ripiego.

TikTok (dal 12/10/2026, tramite Buffer): i post con "piattaforme": ["tiktok"] (Reel, campo "video") non passano dal
flusso Instagram/Facebook. Ogni esecuzione invia a Buffer quelli che scadono entro TIKTOK_ANTICIPO_ORE ore, con l'orario
esatto ("customScheduled"): è Buffer a pubblicarli all'ora giusta, anche fuori dalle finestre di cron-job.org. Un post
già inviato ha la voce "tiktok" in published.json e non viene mai reinviato. Servono le variabili d'ambiente
  BUFFER_API_KEY         chiave API di Buffer (Secret di GitHub)
  BUFFER_TIKTOK_CHANNEL  ID del canale TikTok in Buffer (non segreto)
  BUFFER_YOUTUBE_CHANNEL ID del canale YouTube D.IAsio_music in Buffer (non segreto). I post TikTok con "youtube": true
                         escono anche come YouTube Shorts, alla stessa ora (dal 15/11/2026).
Senza, TikTok è semplicemente disattivato. Campo facoltativo "ia" (default vero): dichiara a TikTok il contenuto generato con IA.
"""
import argparse, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
IG_API = "https://graph.instagram.com/v23.0"
FB_API = "https://graph.facebook.com/v23.0"
SITE = "https://libri.diasio.ch"
BUFFER_API = "https://api.buffer.com"
TIKTOK_ANTICIPO_ORE = 36   # un post TikTok si invia a Buffer quando mancano al massimo 36 ore
TIKTOK_PER_ESECUZIONE = 2
CAL, STATE = ROOT / "calendar.json", ROOT / "published.json"


class ApiError(Exception):
    pass


def call(base, method, path, token, params=None):
    params = dict(params or {})
    params["access_token"] = token
    data = urllib.parse.urlencode(params).encode()
    url = f"{base}/{path}"
    req = urllib.request.Request(url + ("?" + data.decode() if method == "GET" else ""),
                                 data=None if method == "GET" else data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise ApiError(f"{method} {path}: HTTP {e.code} {e.read().decode('utf-8', 'replace')}")


def media_ok(url, content_type):
    """True se l'URL risponde 200 con un Content-Type che contiene `content_type`
    (es. "image/jpeg" per le immagini, "video/" per i Reel)."""
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200 and content_type in r.headers.get("Content-Type", "")
    except Exception:
        return False


def fb_token():
    """FB_PAGE_TOKEN può essere un token di Pagina o un token utente a lunga durata:
    nel secondo caso ricava il token della Pagina (che serve per pubblicare)."""
    tok, page = os.environ["FB_PAGE_TOKEN"], os.environ["FB_PAGE_ID"]
    try:
        r = call(FB_API, "GET", page, tok, {"fields": "access_token"})
        return r.get("access_token") or tok
    except ApiError:
        return tok


def platforms():
    out = []
    if os.environ.get("IG_ACCESS_TOKEN", "").strip():
        out.append("instagram")
    if os.environ.get("FB_PAGE_TOKEN", "").strip() and os.environ.get("FB_PAGE_ID", "").strip():
        out.append("facebook")
    return out


def entry(state, pid):
    return state["pubblicati"].setdefault(pid, {})


def pending(post, state, plats):
    done = state["pubblicati"].get(post["id"], {})
    if done.get("saltato") or post.get("sospeso"):
        return []
    allowed = post.get("piattaforme") or (["facebook"] if is_text(post) else plats)
    return [p for p in plats if p in allowed and p not in done]


# Uscita all'orario esatto (15/11/2026): per i Reel della rubrica delle 23:10 l'esecuzione parte qualche minuto prima
# (cron-job.org alle 23:04), Instagram elabora il video in anticipo e la pubblicazione avviene alle 23:10:00 precise.
ESATTO_ANTICIPO = timedelta(minutes=8)
RUBRICA_REEL = re.compile(r"^q\d\d-")


def esatto(p):
    """Post da pubblicare al secondo: i Reel della rubrica (qNN-slug) o i post con "esatto": true."""
    return bool(p.get("esatto")) or (RUBRICA_REEL.match(p["id"]) is not None and is_reel(p))


def attendi(al):
    """Aspetta fino all'istante `al` (datetime con fuso), se non è già passato."""
    if al is None:
        return
    resto = (al - datetime.now(timezone.utc)).total_seconds()
    if resto > 0:
        print(f"In attesa dell'orario esatto: {resto:.0f} s")
        time.sleep(resto)


def pick(cal, state, plats, now, forced):
    """Primo post con almeno una piattaforma da fare. Segna come saltati quelli troppo in ritardo."""
    if forced:
        p = next((x for x in cal["post"] if x["id"] == forced), None)
        return p, plats
    tz = ZoneInfo(cal.get("fuso", "Europe/Rome"))
    late = timedelta(hours=cal.get("max_ritardo_ore", 12))
    for p in sorted(cal["post"], key=lambda x: x["quando"]):
        todo = pending(p, state, plats)
        if not todo:
            continue
        when = datetime.fromisoformat(p["quando"]).replace(tzinfo=tz)
        if when > now and not (esatto(p) and when - now <= ESATTO_ANTICIPO):
            continue
        if now - when > late:
            entry(state, p["id"])["saltato"] = "oltre la finestra di ritardo"
            print(f"Saltato {p['id']}: programmato {p['quando']}, troppo in ritardo.")
            continue
        return p, todo
    return None, []


def is_reel(p):
    return p.get("tipo") == "reel"


def is_carousel(p):
    return p.get("tipo") == "carosello"


def is_story(p):
    return p.get("tipo") == "storia"


def is_text(p):
    return p.get("tipo") == "testo"


def media_urls(p):
    """URL pubblici dei file del post (uno solo, tranne nei caroselli)."""
    if is_text(p):
        return []
    if is_reel(p):
        return [f"{SITE}/{p['video']}"]
    if is_carousel(p):
        return [f"{SITE}/{x}" for x in p["immagini"]]
    return [f"{SITE}/{p['immagine']}"]


def is_tiktok(p):
    return "tiktok" in (p.get("piattaforme") or [])


def kind_of(p):
    return "reel" if is_reel(p) else "carosello" if is_carousel(p) else "storia" if is_story(p) else "testo" if is_text(p) else "immagine"


def companion(cal, state, plats, p):
    """Post abbinato a `p` con il campo "poi", e le sue piattaforme ancora da fare (vuote se già uscito)."""
    cid = p.get("poi")
    if not cid:
        return None, []
    c = next((x for x in cal["post"] if x["id"] == cid), None)
    if c is None:
        print(f"::warning::{p['id']}: il post abbinato {cid} non è in calendario.")
        return None, []
    return c, pending(c, state, plats)


def check_media(p):
    """URL del post, dopo aver controllato numero di slide e raggiungibilità. Esce con errore se qualcosa non va."""
    urls = media_urls(p)
    if is_carousel(p) and not 2 <= len(urls) <= 10:
        sys.exit(f"Un carosello ha da 2 a 10 slide: {p['id']} ne ha {len(urls)}.")
    for u in urls:
        if not media_ok(u, "video/" if is_reel(p) else "image/jpeg"):
            sys.exit(f"File non raggiungibile o di tipo sbagliato: {u} (il sito è aggiornato?)")
    return urls


def publish_post(p, todo, urls, state, al=None):
    """Pubblica `p` sulle piattaforme `todo`, salva lo stato dopo ognuna. Restituisce l'elenco degli errori.
    Con `al` (orario esatto) Instagram prepara il contenuto prima e pubblica a quell'istante; Facebook subito dopo."""
    errors = []
    for plat in todo:
        try:
            if plat == "instagram":
                res = publish_instagram(p, urls if is_carousel(p) else urls[0], os.environ["IG_ACCESS_TOKEN"], al)
            else:
                attendi(al)
                res = publish_facebook(p, urls if is_carousel(p) else (urls[0] if urls else None), fb_token(), os.environ["FB_PAGE_ID"])
            res["ora_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            entry(state, p["id"])[plat] = res
            print(f"Pubblicato su {plat}: {res['link']}")
            esito = commenta(plat, p, res)
            if esito:
                res["commento"] = esito
        except ApiError as e:
            errors.append(f"{plat}: {e}")
            print(f"::error::Errore su {plat} ({p['id']}): {e}")
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return errors


def commenta(plat, p, res):
    """Primo commento dell'autore (campo "commento", dal 19/11/2026), scritto subito dopo la pubblicazione.
    Instagram: POST /{media}/comments (permesso instagram_business_manage_comments); Facebook: POST /{post}/comments
    (pages_manage_engagement). Fissarlo in cima resta un gesto dall'app: le API non lo prevedono.
    Un errore qui non ferma nulla: il post è già uscito; si annota «errore» e si avvisa nel log."""
    testo = (p.get("commento_fb") if plat == "facebook" else None) or p.get("commento")
    if not testo or is_story(p):
        return None
    try:
        if plat == "instagram":
            r = call(IG_API, "POST", f"{res['media_id']}/comments", os.environ["IG_ACCESS_TOKEN"], {"message": testo})
        else:
            r = call(FB_API, "POST", f"{res['post_id']}/comments", fb_token(), {"message": testo})
        print(f"Commento su {plat}: scritto ({r.get('id')})")
        return "scritto"
    except (ApiError, KeyError) as e:
        print(f"::warning::Commento su {plat} ({p['id']}) non scritto: {str(e)[:200]}")
        return "errore"


def wait_container(cid, token, tries, wait):
    for _ in range(tries):
        st = call(IG_API, "GET", cid, token, {"fields": "status_code"}).get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise ApiError(f"container {cid} in stato {st}")
        time.sleep(wait)
    raise ApiError(f"container {cid} non pronto in tempo")


def publish_instagram(p, media_url, token, al=None):
    me = call(IG_API, "GET", "me", token, {"fields": "user_id,username"})
    uid = me.get("user_id") or me.get("id")
    if is_story(p):
        # Storia con una sola immagine 1080x1920 (niente didascalia, sticker o link: l'API non li supporta)
        cid = call(IG_API, "POST", f"{uid}/media", token, {"media_type": "STORIES", "image_url": media_url})["id"]
        wait_container(cid, token, 20, 3)
        media = call(IG_API, "POST", f"{uid}/media_publish", token, {"creation_id": cid})["id"]
        link = call(IG_API, "GET", media, token, {"fields": "permalink"}).get("permalink", "")
        return {"media_id": media, "link": link}
    if is_carousel(p):
        # un contenitore per slide, poi un contenitore CAROUSEL che le raccoglie (2-10 slide)
        kids = []
        for url in media_url:
            k = call(IG_API, "POST", f"{uid}/media", token, {"image_url": url, "is_carousel_item": "true"})["id"]
            wait_container(k, token, 20, 3)
            kids.append(k)
        params = {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": p["didascalia"]}
        cid = call(IG_API, "POST", f"{uid}/media", token, params)["id"]
        wait_container(cid, token, 20, 3)
        media = call(IG_API, "POST", f"{uid}/media_publish", token, {"creation_id": cid})["id"]
        link = call(IG_API, "GET", media, token, {"fields": "permalink"}).get("permalink", "")
        return {"media_id": media, "link": link}
    if is_reel(p):
        params = {"media_type": "REELS", "video_url": media_url, "caption": p["didascalia"], "share_to_feed": "true"}
        if p.get("trial"):
            # Trial Reel (Capsule Dark-Social, 11/12/2026): esce solo a chi non segue il profilo.
            # graduation_strategy: MANUAL (si promuove dall'app) o SS_PERFORMANCE (Instagram lo promuove se va bene).
            params["trial_params"] = json.dumps({"graduation_strategy": p["trial"]})
            params.pop("share_to_feed")
        if p.get("audio_nome"):                    # nome dell'audio originale (audio_name; Instagram lo accetta una volta sola)
            params["audio_name"] = p["audio_nome"]
        if p.get("miniatura_ms") is not None:      # fotogramma usato come miniatura (millisecondi)
            params["thumb_offset"] = str(int(p["miniatura_ms"]))
        tries, wait = 60, 5          # i video richiedono più tempo di elaborazione
    else:
        params = {"image_url": media_url, "caption": p["didascalia"], "alt_text": p.get("alt", "")}
        tries, wait = 20, 3
    c = call(IG_API, "POST", f"{uid}/media", token, params)
    cid = c["id"]
    wait_container(cid, token, tries, wait)
    attendi(al)                                   # orario esatto: contenuto già elaborato, si pubblica al secondo
    media = call(IG_API, "POST", f"{uid}/media_publish", token, {"creation_id": cid})["id"]
    link = call(IG_API, "GET", media, token, {"fields": "permalink"}).get("permalink", "")
    return {"media_id": media, "link": link}


def publish_facebook(p, media_url, token, page_id):
    if is_text(p):
        params = {"message": p["didascalia_fb"] if p.get("didascalia_fb") else p["didascalia"]}
        if p.get("link"):
            params["link"] = p["link"]
        r = call(FB_API, "POST", f"{page_id}/feed", token, params)
        return {"post_id": r.get("id"), "link": f"https://www.facebook.com/{r.get('id')}"}
    if is_story(p):
        photo = call(FB_API, "POST", f"{page_id}/photos", token, {"url": media_url, "published": "false"})["id"]
        r = call(FB_API, "POST", f"{page_id}/photo_stories", token, {"photo_id": photo})
        post_id = r.get("post_id") or r.get("id") or photo
        return {"post_id": post_id, "link": f"https://www.facebook.com/{post_id}"}
    text = p.get("didascalia_fb") or p["didascalia"]
    if is_carousel(p):
        # Facebook: le foto vengono caricate non pubblicate e poi allegate a un solo post di Pagina
        ids = [call(FB_API, "POST", f"{page_id}/photos", token, {"url": url, "published": "false"})["id"] for url in media_url]
        r = call(FB_API, "POST", f"{page_id}/feed", token,
                 {"message": text, "attached_media": json.dumps([{"media_fbid": i} for i in ids])})
        post_id = r.get("id")
        return {"post_id": post_id, "link": f"https://www.facebook.com/{post_id}"}
    media_url = media_url[0] if isinstance(media_url, list) else media_url
    if is_reel(p):
        # su Facebook ogni video pubblicato in Pagina è un Reel
        r = call(FB_API, "POST", f"{page_id}/videos", token,
                 {"file_url": media_url, "description": text, "published": "true"})
    else:
        r = call(FB_API, "POST", f"{page_id}/photos", token,
                 {"url": media_url, "caption": text, "alt_text_custom": p.get("alt", ""), "published": "true"})
    post_id = r.get("post_id") or r.get("id")
    return {"post_id": post_id, "link": f"https://www.facebook.com/{post_id}"}


def check_tokens(plats):
    if "instagram" in plats:
        me = call(IG_API, "GET", "me", os.environ["IG_ACCESS_TOKEN"], {"fields": "user_id,username"})
        print(f"Instagram: account @{me.get('username')}")
    if "facebook" in plats:
        pg = call(FB_API, "GET", os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"], {"fields": "name"})
        print(f"Facebook: Pagina «{pg.get('name')}»")
        try:
            eff = fb_token()
            dbg = call(FB_API, "GET", "debug_token", eff, {"input_token": eff}).get("data", {})
            src = call(FB_API, "GET", "debug_token", os.environ["FB_PAGE_TOKEN"],
                       {"input_token": os.environ["FB_PAGE_TOKEN"]}).get("data", {})
            se = src.get("expires_at", 0)
            print(f"Facebook: token salvato di tipo {src.get('type', '?')}, "
                  + ("non scade" if not se else "scade il " + datetime.fromtimestamp(se, timezone.utc).strftime("%Y-%m-%d")))
            print(f"Facebook: permessi {', '.join(dbg.get('scopes', []))}")
            exp = dbg.get("expires_at", 0)
            when = "non scade" if not exp else "scade il " + datetime.fromtimestamp(exp, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            print(f"Facebook: token {dbg.get('type', '?')}, valido={dbg.get('is_valid')}, {when}")
            if exp:
                print("::warning::Il token effettivo della Pagina ha una scadenza.")
        except ApiError as e:
            print(f"Facebook: scadenza non verificabile ({str(e)[:120]})")


# --- TikTok tramite Buffer ---------------------------------------------------------------------------

BUFFER_CREATE = """mutation CreatePost($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""


# Canali TikTok in Buffer (14/11/2026): i post con "tiktok_canale": "musica" vanno SOLO sul profilo personale di Davide
# (@d.diasio, variabile BUFFER_TIKTOK_CHANNEL_MUSICA); gli altri sul canale dei libri (BUFFER_TIKTOK_CHANNEL).
CANALI_TIKTOK = {None: "BUFFER_TIKTOK_CHANNEL", "musica": "BUFFER_TIKTOK_CHANNEL_MUSICA"}


def canale_tiktok(p):
    """ID del canale Buffer del post, oppure stringa vuota se la variabile del suo canale non è impostata."""
    return os.environ.get(CANALI_TIKTOK.get(p.get("tiktok_canale"), "-"), "").strip()


# YouTube Shorts (15/11/2026): i post TikTok con "youtube": true escono anche sul canale YouTube D.IAsio_music.
YOUTUBE_ENV = "BUFFER_YOUTUBE_CHANNEL"
YOUTUBE_CATEGORIA = "10"   # Music
DESTINAZIONI = ("tiktok", "youtube")


def is_short(p):
    return is_tiktok(p) and bool(p.get("youtube"))


def canale_buffer(p, dest):
    """ID del canale Buffer per la destinazione, oppure stringa vuota se non è impostato o il post non la prevede."""
    if dest == "youtube":
        return os.environ.get(YOUTUBE_ENV, "").strip() if is_short(p) else ""
    return canale_tiktok(p) if is_tiktok(p) else ""


def tiktok_attivo():
    variabili = list(CANALI_TIKTOK.values()) + [YOUTUBE_ENV]
    return bool(os.environ.get("BUFFER_API_KEY", "").strip() and any(os.environ.get(v, "").strip() for v in variabili))


def senza_parentesi_angolari(t):
    """YouTube rifiuta < e > in titolo e descrizione."""
    return t.replace("<", "‹").replace(">", "›")


def titolo_short(p):
    """Titolo dello Short (max 100 caratteri): "youtube_titolo" così com'è, altrimenti la prima riga della didascalia
    più · D.IAsio."""
    coda = "" if p.get("youtube_titolo") else " · D.IAsio"
    t = senza_parentesi_angolari((p.get("youtube_titolo") or p["didascalia"].strip().split("\n")[0]).strip())
    if len(t) + len(coda) > 100:
        t = t[:100 - len(coda) - 1].rstrip() + "…"
    return t + coda


class Incerto(Exception):
    """La richiesta a Buffer è partita ma la risposta non è arrivata: il post potrebbe esistere."""


def buffer_call(query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(BUFFER_API, data=body, method="POST", headers={
        "Authorization": "Bearer " + os.environ["BUFFER_API_KEY"].strip(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        raise ApiError(f"Buffer: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Incerto(f"Buffer: nessuna risposta ({e})")
    if res.get("errors"):
        raise ApiError("Buffer: " + "; ".join(x.get("message", "?") for x in res["errors"]))
    return res.get("data") or {}


def check_buffer():
    """Chiave valida e canali TikTok impostati presenti nell'account Buffer."""
    attesi = {os.environ.get(v, "").strip(): v for v in list(CANALI_TIKTOK.values()) + [YOUTUBE_ENV]
              if os.environ.get(v, "").strip()}
    orgs = buffer_call("query { account { organizations { id name } } }")["account"]["organizations"]
    for o in orgs:
        q = 'query { channels(input: {organizationId: "%s"}) { id name service } }' % o["id"]
        for c in buffer_call(q).get("channels", []):
            if c.get("id") in attesi:
                print(f"Buffer: {attesi.pop(c['id'])} = canale {c.get('service')} «{c.get('name')}»")
    if attesi:
        raise ApiError("Buffer: canali non presenti nell'account: " + ", ".join(f"{v}={k}" for k, v in attesi.items()))


def tiktok_input(p, when, now, dest="tiktok"):
    if dest == "youtube":
        inp = {"text": senza_parentesi_angolari(p.get("youtube_testo") or p["didascalia"]), "channelId": canale_buffer(p, dest),
               "schedulingType": "automatic", "needsApproval": False,
               "assets": [{"video": {"url": f"{SITE}/{p['video']}"}}],
               "metadata": {"youtube": {"title": titolo_short(p), "categoryId": YOUTUBE_CATEGORIA,
                                        "madeForKids": False, "notifySubscribers": True, "embeddable": True,
                                        "isAiGenerated": bool(p.get("ia", True))}}}
    else:
        inp = {"text": p["didascalia"], "channelId": canale_tiktok(p),
               "schedulingType": "automatic", "needsApproval": False,
               "assets": [{"video": {"url": f"{SITE}/{p['video']}",
                                     "metadata": {"thumbnailOffset": int(p.get("miniatura_ms", 1000))}}}],
               "metadata": {"tiktok": {"isAiGenerated": bool(p.get("ia", True))}}}
    if when - now <= timedelta(minutes=5):
        inp["mode"] = "shareNow"
    else:
        inp["mode"] = "customScheduled"
        inp["dueAt"] = when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return inp


def tiktok_da_inviare(cal, state, now, forced=None, dest="tiktok"):
    """Post da inviare adesso a Buffer per la destinazione (tiktok o youtube), al massimo TIKTOK_PER_ESECUZIONE.
    Segna quelli troppo in ritardo."""
    nome = "TikTok" if dest == "tiktok" else "YouTube Shorts"
    tz = ZoneInfo(cal.get("fuso", "Europe/Rome"))
    late = timedelta(hours=cal.get("max_ritardo_ore", 12))
    ahead = timedelta(hours=TIKTOK_ANTICIPO_ORE)
    out = []
    for p in sorted(cal["post"], key=lambda x: x["quando"]):
        if not is_tiktok(p) or (forced and p["id"] != forced):
            continue
        done = state["pubblicati"].get(p["id"], {})
        if dest in done or done.get("saltato") or p.get("sospeso"):
            continue
        if not canale_buffer(p, dest):   # canale non configurato o post senza questa destinazione: aspetta
            continue
        when = datetime.fromisoformat(p["quando"]).replace(tzinfo=tz)
        if not forced:
            if when - now > ahead:
                continue
            if now - when > late:
                entry(state, p["id"])[dest] = {"saltato": "oltre la finestra di ritardo"}
                print(f"{nome}: saltato {p['id']}, programmato {p['quando']}, troppo in ritardo.")
                continue
        out.append((p, max(when, now)))
    return out[:TIKTOK_PER_ESECUZIONE]


def tiktok_pass(cal, state, now, forced=None, dry=False, dest="tiktok"):
    """Invia a Buffer i post in scadenza per la destinazione (tiktok o youtube). Restituisce l'elenco degli errori."""
    nome = "TikTok" if dest == "tiktok" else "YouTube Shorts"
    errors = []
    for p, when in tiktok_da_inviare(cal, state, now, forced, dest):
        url = f"{SITE}/{p['video']}"
        if not media_ok(url, "video/"):
            errors.append(f"{dest}: file non raggiungibile {url}")
            print(f"::error::{nome} {p['id']}: file non raggiungibile o di tipo sbagliato: {url}")
            continue
        inp = tiktok_input(p, when, now, dest)
        if dry:
            print(f"{nome} (dry run): {p['id']} andrebbe a Buffer, modo {inp['mode']}, orario {p['quando']} → {url}")
            continue
        try:
            r = buffer_call(BUFFER_CREATE, {"input": inp}).get("createPost") or {}
            if not r.get("post"):
                raise ApiError("Buffer: " + (r.get("message") or "risposta senza post"))
            entry(state, p["id"])[dest] = {"buffer_post_id": r["post"].get("id"), "dueAt": r["post"].get("dueAt"),
                                               "modo": inp["mode"], "ora_utc": now.isoformat(timespec="seconds")}
            print(f"{nome}: {p['id']} inviato a Buffer ({inp['mode']}, uscita {r['post'].get('dueAt')})")
        except Incerto as e:
            # meglio un post mancante che un doppione: si segna e si controlla a mano in Buffer
            entry(state, p["id"])[dest] = {"incerto": str(e)[:200], "ora_utc": now.isoformat(timespec="seconds")}
            errors.append(f"{dest}: {e}")
            print(f"::error::{nome} {p['id']}: esito incerto, controllare la coda di Buffer ({e})")
        except ApiError as e:
            errors.append(f"{dest}: {e}")
            print(f"::error::{nome} {p['id']}: {e}")
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--id")
    a = ap.parse_args()

    plats = platforms()
    if not plats:
        sys.exit("Nessun token: servono IG_ACCESS_TOKEN e/o FB_PAGE_TOKEN + FB_PAGE_ID (Secret, sezione Actions).")
    cal = json.loads(CAL.read_text(encoding="utf-8"))
    state = json.loads(STATE.read_text(encoding="utf-8"))
    if cal.get("pausa") and not a.id:
        print("Calendario in pausa (pausa: true). Nessuna pubblicazione.")
        return

    extra = ["tiktok (Buffer)"] if tiktok_attivo() else []
    if tiktok_attivo() and os.environ.get(YOUTUBE_ENV, "").strip():
        extra.append("youtube shorts (Buffer)")
    print("Piattaforme attive:", ", ".join(plats + extra))
    try:
        check_tokens(plats)
    except ApiError as e:
        sys.exit(f"Errore token: {e}")
    tk = tiktok_attivo()
    if tk:
        try:
            check_buffer()
        except (ApiError, Incerto) as e:
            print(f"::error::TikTok disattivato in questa esecuzione: {e}")
            if a.dry_run:
                sys.exit(f"Errore Buffer: {e}")
            tk = False

    now = datetime.now(timezone.utc)
    forced_tk = bool(a.id) and any(x["id"] == a.id and is_tiktok(x) for x in cal["post"])
    tk_errors = []
    if tk and (forced_tk or not a.id):
        for dest in DESTINAZIONI:
            tk_errors += tiktok_pass(cal, state, now, a.id if forced_tk else None, a.dry_run, dest)
    if forced_tk:
        sys.exit(1 if tk_errors else 0)
    p, todo = pick(cal, state, plats, now, a.id)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    if not p:
        print("Nessun post da pubblicare adesso.")
        if tk_errors:
            sys.exit(1)
        return
    urls = check_media(p)
    print(f"Post: {p['id']} ({kind_of(p)}, {p['segmento']}) su {', '.join(todo)} → {', '.join(urls)}")
    c, ctodo = companion(cal, state, plats, p)
    curls = []
    if c and ctodo:
        curls = check_media(c)
        print(f"Abbinato: {c['id']} ({kind_of(c)}) su {', '.join(ctodo)}, subito dopo → {', '.join(curls)}")
    if a.dry_run:
        print("Dry run riuscito: token validi, file raggiungibili. Non pubblico.")
        return

    al = None
    if esatto(p) and not a.id:
        al = datetime.fromisoformat(p["quando"]).replace(tzinfo=ZoneInfo(cal.get("fuso", "Europe/Rome")))
        if al <= now:
            al = None                                  # già in ritardo: si pubblica subito
        else:
            print(f"Orario esatto: {p['id']} esce alle {p['quando'][11:]}:00 ({cal.get('fuso', 'Europe/Rome')})")
    errors = publish_post(p, todo, urls, state, al)
    if errors:
        if c and ctodo:
            print(f"{c['id']} non esce adesso: resta in calendario per le {c['quando'][11:]} (ripiego).")
        sys.exit(1)
    if c and ctodo:
        if publish_post(c, ctodo, curls, state):
            sys.exit(1)
    if tk_errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
