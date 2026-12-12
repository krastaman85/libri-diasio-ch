# Pubblicazione automatica su Instagram e Facebook

Account Instagram `@_d.iasio_`, Pagina Facebook "D. Iasio" e TikTok `@d.diasio` (via Buffer). Cosa esce e perché: `STRATEGIA.md`.

Contenuto della cartella: `calendar.json` (solo i contenuti da uscire), `published.json` (stato), `img/` e `video/` (media dei contenuti da uscire; `img/scene/` sfondi riusabili, `img/raccolte/` caroselli del mese), `publish.py` (pubblicazione), `misure.py` (Insights), `capsule/` (Capsule Dark-Social), `citazioni/` (rubrica 23:10), `tools/` (`citazioni.py`, `frasi_del_mese.py`, `pulisci_media.py`), `kit/` (Goodreads, aNobii, contatore visite), `archivio/` (calendario già uscito e strategia 2026).

## Come funziona

- `calendar.json`: data/ora (ora di Roma), immagine, didascalia e testo alternativo di ogni post.
- `publish.py`: ogni 15 minuti, ai minuti 7, 22, 37 e 52 (workflow `social-publish`; GitHub può comunque ritardare le esecuzioni programmate) pubblica al massimo **un** post scaduto e non ancora pubblicato, tramite l'API Instagram con Instagram Login. L'immagine viene letta da `https://libri.diasio.ch/social/img/...`, quindi il sito deve essere già aggiornato.
- **Reel:** voci con `"tipo": "reel"` e `"video": "social/video/....mp4"`; facoltativo `"miniatura_ms"` sceglie il fotogramma della miniatura su Instagram (senza, prende il primo: quasi nero). Su Instagram escono come Reel (anche nel feed), su Facebook come video/Reel di Pagina. Sono MP4 H.264 1080×1920, max 90 secondi.
- **Caroselli:** voci con `"tipo": "carosello"` e `"immagini": [...]` (da 2 a 10 JPEG 1080×1350, nell'ordine di scorrimento). Su Instagram escono come carosello, su Facebook come un solo post con più foto.
- **Storie:** voci con `"tipo": "storia"` e `"immagine"` (JPEG 1080×1920, cartella `img/story/`). Niente didascalia, sticker, sondaggi o link: l'API non li supporta (restano manuali). Escono su Instagram e sulla Pagina Facebook.
- **Post di testo:** `"tipo": "testo"`, solo Facebook, con `"didascalia"` e `"link"` facoltativo (anteprima automatica). Instagram non ha post di solo testo.
- `"piattaforme": ["instagram"]` (o `["facebook"]`) limita qualsiasi voce a una sola piattaforma.
- `published.json`: stato (pubblicato, link, oppure saltato). Il workflow lo salva con un commit.
- Un post in ritardo di oltre 12 ore viene **saltato**, non pubblicato fuori orario.
- Il cron di GitHub può ritardare di qualche minuto: la pubblicazione avviene entro l'ora prevista + qualche minuto.

## Approvazione e controlli

- **Approvare** = fare il merge della PR su `main`. Prima del merge non parte niente.
- **Mettere in pausa**: in `calendar.json` imposta `"pausa": true` e fai commit su `main`.
- **Cambiare un post**: modifica data, didascalia o immagine in `calendar.json` prima che scada.
- **Test senza pubblicare**: Actions → "Pubblica su Instagram" → Run workflow con `dry_run` attivo. Controlla token, ID account e raggiungibilità dell'immagine.
- **Forzare un post**: stesso pulsante, `dry_run` disattivato e `post_id` con l'ID del post.

## Secret richiesti (Settings → Secrets and variables → **Actions**)

| Nome | Cosa | Note |
|---|---|---|
| `IG_ACCESS_TOKEN` | Token Instagram a lunga durata | Mai nel repo, mai in chat. Scade dopo circa 60 giorni. |
| `FB_PAGE_TOKEN` | Token della Pagina Facebook (permesso `pages_manage_posts`) | Facoltativo: senza, si pubblica solo su Instagram. Un token di Pagina ricavato da un token utente a lunga durata non scade. |
| `SECRETS_PAT` | Token GitHub a grana fine, solo questo repo, permesso "Secrets: Read and write" | Facoltativo. Serve al rinnovo mensile automatico del token. Senza, rinnova a mano prima della scadenza. |

L'ID dell'account Instagram non serve come Secret: lo script lo ricava dal token. L'ID della Pagina Facebook (`1377129402146055`) è nel workflow.

## Rinnovo del token a mano

Meta for Developers → app "Libri Diasio Social" → Casi d'uso → API con Instagram Login → Genera token, e aggiorna il Secret `IG_ACCESS_TOKEN`. Il rinnovo automatico (`social-token`, il 1° di ogni mese) usa `graph.instagram.com/refresh_access_token`.

## Generatori

- Rubrica 23:10: `python3 social/tools/citazioni.py --calendar` (idempotente; i video si fanno sul PC, `video-tools\lavori\Citazioni`).
- Carosello «Le frasi del mese»: `python3 social/tools/frasi_del_mese.py <mese> qNN qNN …`, poi la voce `qrMM-…` in `calendar.json`.
- Capsule: `python3 social/capsule/capsula.py render|foglio|calendario` (vedi `capsule/README.md`).
- Dopo ogni serie: `python3 social/tools/pulisci_media.py` (prima copia in Drive, poi `--rimuovi`).
- Test con API simulate: `python3 -m unittest social/test_calendario.py social/test_publish.py social/test_misure.py social/test_capsule.py`.

## Limiti

- Storie con sticker, sondaggi, link o musica non sono automatizzabili: solo immagine fissa.
- Se il repo resta inattivo 60 giorni GitHub disattiva i cron: i commit di `published.json` contano come attività finché ci sono post da pubblicare.
- Su Facebook la didascalia è `didascalia_fb` (link diretto al posto di "link in bio", 3 hashtag). Se Facebook fallisce, Instagram non viene ripubblicato: lo stato è per piattaforma.

## Misure (dal 12/11/2026)

`social/misure.py` legge da Instagram gli Insights di ogni post uscito (copertura, like, invii, salvataggi, visualizzazioni e, per i Reel, tempo medio di visione) e scrive `social/misure.json` e `social/MISURE.md`. Il workflow `social-misure` lo lancia ogni lunedì mattina; si può avviare a mano da Actions («Run workflow», con «tutti» per rileggere anche i post vecchi).

- Non pubblica e non modifica nulla su Instagram.
- Le Storie non si misurano (scadono dopo 24 ore). Dal 12/12/2026 si leggono anche le visualizzazioni dei Reel della Pagina Facebook (`FB_PAGE_TOKEN`), tenute separate da Instagram.
- Serve il permesso `instagram_business_manage_insights` sul token `IG_ACCESS_TOKEN`. Se manca, il job si ferma con un errore chiaro e non scrive file: va rigenerato il token dall'app Meta con quel permesso e salvato di nuovo nel Secret.
- `MISURE.md` raggruppa per serie (frase delle 23:10, ASMR, Moduli ticinesi, La puntata, Musica, Reel dei libri…) e per libro: è la base per decidere cosa tenere nel calendario.
