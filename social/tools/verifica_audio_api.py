"""Verifica in sola lettura del token IG_FB_TOKEN (utente di sistema «Regia», 12/12/2026) e dell'Instagram Audio API.
Non pubblica, non modifica nulla e non stampa mai i token."""
import json, os, sys, urllib.parse, urllib.request

FB = "https://graph.facebook.com/v26.0"
T = os.environ.get("IG_FB_TOKEN", "").strip()
IGT = os.environ.get("IG_ACCESS_TOKEN", "").strip()


def get(base, path, tok, **q):
    q["access_token"] = tok
    url = f"{base}/{path}?{urllib.parse.urlencode(q)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return {"errore": json.load(e).get("error", {})}
        except Exception:
            return {"errore": {"message": f"HTTP {e.code}"}}


if not T:
    sys.exit("Manca il Secret IG_FB_TOKEN.")
d = get(FB, "debug_token", T, input_token=T).get("data", {})
print("1. Token:", "valido" if d.get("is_valid") else "NON valido", "| tipo", d.get("type"), "| app", d.get("application"),
      "| scade", "mai" if not d.get("expires_at") else d.get("expires_at"))
print("   permessi:", ", ".join(sorted(d.get("scopes", []))))
me = get(FB, "me", T, fields="id,name")
print("2. Utente:", me.get("name"), me.get("errore", ""))
pag = get(FB, "me/accounts", T, fields="id,name,instagram_business_account{id,username,followers_count,media_count}")
ig = None
for p in pag.get("data", []):
    a = p.get("instagram_business_account")
    print("3. Pagina:", p.get("name"), "| Instagram collegato:", (a or {}).get("username"), "| follower", (a or {}).get("followers_count"), "| post", (a or {}).get("media_count"))
    ig = ig or (a or {}).get("id")
if pag.get("errore"):
    print("3. Pagine: errore", pag["errore"].get("message"))
if IGT:
    t = get("https://graph.instagram.com/v23.0", "me", IGT, fields="username,account_type")
    print("4. Tipo di account Instagram (token attuale):", t.get("username"), t.get("account_type"), t.get("errore", ""))
if not ig:
    sys.exit("Nessun account Instagram collegato alla Pagina: l'Audio API non si puo' usare.")
FB = "https://graph.facebook.com/v26.0"
for tipo, ricerca in (("music", None), ("original_sound", None), ("music", "noir"), ("music", "piano"), ("music", "cinematic"), ("music", "suspense"), ("music", "christmas")):
    q = {"audio_type": tipo, "user_id": ig}
    if ricerca:
        q["search_query"] = ricerca
    r = get(FB, "ig_audio", T, **q)
    el = r.get("audio") or r.get("data") or []
    ok = [a for a in el if a.get("is_ads_eligible")]
    print(f"5. {tipo} " + (f"«{ricerca}»" if ricerca else "(tendenza)") + f": {len(el)} risultati, adatti alle inserzioni {len(ok)}, campo nullo {sum(a.get('is_ads_eligible') is None for a in el)}" + (" ERRORE " + r["errore"].get("message", "") if r.get("errore") else ""))
    for a in (ok or el)[:6]:
        print("   -", ("[ADS] " if a.get("is_ads_eligible") else "") + str(a.get("title")), "|", a.get("display_artist") or a.get("ig_username") or "", "|", round((a.get("duration_in_ms") or 0) / 1000), "s")
