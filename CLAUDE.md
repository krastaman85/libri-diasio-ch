# libri.diasio.ch: memoria di progetto (leggila prima di lavorare)

Ultimo aggiornamento: 12 dicembre 2026 (pulizia e riorganizzazione per il 2027). La storia completa del 2026 (lanci, campagne, decisioni passo per passo) è in `social/archivio/CLAUDE-storia-2026.md`: consultarla solo se serve un dettaglio vecchio. Se questo file e il repo divergono, fidati del repo e correggi il file.

## Cos'è
Sito statico (GitHub Pages, CNAME `libri.diasio.ch`) di D. Iasio e motore che pubblica sui social. Quattro romanzi, tutti su Amazon Kindle in **KDP Select** (Kindle Unlimited, esclusiva Amazon degli ebook):

| Libro | Genere | Ebook | Cartaceo |
|---|---|---|---|
| Il Bug della Trasparenza | noir sociale | `https://www.amazon.it/dp/B0HLN2VSJP` | – |
| L'Economia dell'Oblio | thriller psicologico | `https://www.amazon.it/dp/B0HLMKWJZ5` | – |
| L'Aritmetica del Consenso | noir dinastico, per adulti | `https://www.amazon.it/dp/B0HM3Y19B6` | – |
| Vuoto a rendere | romanzo satirico | `https://www.amazon.it/dp/B0HM4HFK34` | `https://www.amazon.it/dp/B0HMFNKKJ2` |

Estratti gratuiti in `download/` (PDF ed EPUB, sotto il 10% del libro come vuole KDP Select): si dice «l'inizio è gratis», non «la Puntata 1 è gratis». Newsletter MailerLite (`davide-fek7ym.subscribepage.io`, pagina `/grazie/`), visite GoatCounter (`diasio`). Profili: Instagram `@_d.iasio_` (marchio D.IAsio, «noir e satira dal Ticino»), Pagina Facebook «D. Iasio» (ID 1377129402146055), TikTok `@d.diasio` (libri e musica dal 6.12.2026; `@d.iasio` non riceve più post).

**Obiettivo:** vendere i romanzi su Amazon Kindle. Strategia, formati e misure: `social/STRATEGIA.md`.

## Regole dell'utente (valgono sempre)
- Italiano, risposte chiare e operative; distinguere dati [D] e inferenze [I]; dire cosa fa Davide e cosa fa Claude; se manca un'informazione importante, chiedere prima.
- **Mai** seguire, scrivere, commentare o cliccare su Instagram/Facebook senza conferma esplicita (eccezione: la routine quotidiana autorizzata il 12.12.2026, con le sue regole). Niente azioni di massa.
- Approvare = unire su `main`, e l'unione **pubblica**. Non unire senza il sì di Davide. Nessun token o Secret in chat, nei file o nei commit.
- Citazioni dei romanzi: sempre testuali dagli EPUB di `download/`. Non inventare frasi né trama.
- Il repo è **pubblico**: niente romanzi interi, audiolibri, brani interi (solo pezzi brevi), dati personali. Tutto il resto va in Drive.
- Drive: a ogni obiettivo raggiunto salvare lì bozze e file che non vanno online, in cartelle ordinate e senza doppioni.
- Una sessione di lavoro alla volta. Aggiornare questo file quando si raggiungono obiettivi importanti.
- Navigazione nel browser: operazioni brevi, poco meccaniche, con un po' di casualità.

## Struttura del repo (dal 12.12.2026)
- **Sito:** `index.html`, `bug/`, `oblio/`, `vuoto/`, `aritmetica/`, `privacy/`, `grazie/`, `404.html`, `css/`, `js/config.js` (link degli store, `kindleUnlimited: true`, `cartaceo`), `js/main.js`, `js/video.js`, `media/` (trailer), `img/`, `fonts/`, `download/`. Dopo ogni modifica a css/js aggiornare i parametri `?v=` in tutte le pagine.
- **Social (`social/`):**
  - `calendar.json`: solo i contenuti **da uscire**. Le voci già uscite stanno in `archivio/calendario-uscito-2026.json`; `published.json` è lo stato (lo scrive il bot).
  - `publish.py` + `test_publish.py`: pubblicazione (Instagram, Facebook, TikTok via Buffer). `test_calendario.py`: regole del calendario. `misure.py` + `test_misure.py`: Insights.
  - `capsule/`: Capsule Dark-Social (`capsule.json`, `capsula.py`, `ciclo.py`, `audio/`, `README.md` con regole e flusso); `test_capsule.py`.
  - `citazioni/citazioni.json`: frasi della rubrica 23:10 (ordine = calendario, campi `cadenza`, `storie_fino`, `destinatario`); `sfondi-firefly.json`: prompt degli sfondi.
  - `tools/`: `citazioni.py --calendar` (voci della rubrica, idempotente), `frasi_del_mese.py` (carosello mensile), `pulisci_media.py` (media da togliere dopo ogni serie).
  - `img/` (`scene/` = sfondi riusabili per capsule e Reel, `raccolte/` = caroselli del mese, più i media dei post da uscire), `video/`, `kit/`, `commenti/REGOLE.md`, `AVVIO-ESTERNO.md`, `MISURE.md`, `archivio/`.
- **Workflow:** `social-publish` (cron GitHub e avvio esterno cron-job.org), `social-test` (test a ogni push), `social-misure` (lunedì), `social-capsule` (ogni mattina), `social-token` (rinnovo mensile del token).

## Come esce un contenuto
- Voce in `calendar.json`: `id`, `tipo` (reel, carosello, immagine, storia, testo), `quando` (ora di Zurigo), file, `didascalia` (+ `didascalia_fb`), facoltativi `piattaforme`, `poi` (Storia abbinata), `commento` (commento dell'autore), `trial` (Trial Reel), `audio_nome`, `miniatura_ms`, `sospeso`.
- `publish.py` pubblica al massimo un contenuto scaduto per esecuzione; salta quelli in ritardo di oltre 12 ore. Gli orari cadono nelle finestre di avvio di cron-job.org (`AVVIO-ESTERNO.md`, controllate da `test_calendario.py`). La rubrica ha un job proprio alle 23:04 e `publish.py` attende le 23:10:00 esatte.
- TikTok: Buffer riceve i video entro 36 ore prima e li pubblica all'ora esatta; un video inviato non si reinvia mai (stato `incerto` → controllo a mano in Buffer).
- **Regole di carico:** al massimo un contenuto di feed al giorno più la rubrica; niente file media uguali in due contenuti attivi; prima di ogni push `python3 -m unittest social/test_calendario.py social/test_publish.py social/test_misure.py social/test_capsule.py`.
- Dopo un'unione, Pages impiega 30-60 secondi (fino a qualche minuto): un dry run subito dopo può fallire con «File non raggiungibile».

## Calendario al 12.12.2026
- Rubrica 23:10: q51-q80, martedì/giovedì/sabato (pause il 28.1 e dal 15 al 27.2.2027); Storie della frase solo fino al 13.12; prova «Mandala a chi…» a gennaio.
- Capsule: cap07, cap01, cap09, cap04, cap08, cap06, cap02, cap03 dal 13 al 29.12 (Trial Reel, audio «Listino di Natale»); cap05 e cap10 le pubblica Davide dall'app con audio di tendenza (prova A/B).
- Solo Facebook: 16 Reel dei libri dal 14.12 al 23.1.2027.
- Quinta Muraria «Dalla platea» (aggiunti il 21.12.2026): mu24 Cielo dipinto 7.1, mu25 Venerdì Nero 12.1, mu26 Quelli che non hanno voglia 15.1, mu27 Infarto dell'Anima 19.1, mu28 Spirale di vetro 26.1 (pre-save), mu29 Sipario 3.2.2027; Instagram+Facebook in fascia serale, stesso giorno TikTok @d.diasio e YouTube Shorts (mu24t-mu29t). Le due Storie video (Infarto, Sipario) le pubblica Davide dall'app: `publish.py` pubblica solo Storie JPEG.
- Altri: pb7, pb8 (+ Storie), vn1, vn4, qr12-frasi-dicembre (29.12), sx1, d09-buon-anno; TikTok tsu07-tsu13, tasmr7-8, tvn4, mu16t-mu21t.
- Controlli programmati in sessione: 13.12 sera (prima capsula: `trial_params` accettato?), 21.12 (prime 4 capsule), 4.1.2027 (bilancio di dicembre).

## Motori sul PC (fuori dal repo, `C:\Users\krast\video-tools\lavori\`)
- `Citazioni\`: video della rubrica (`cit_serie.py`, `STILE=v3`, `LOOP=1`; `job_loop.ps1 -Lista`, `job_destinatario.ps1` + `destinatario.json` per l'etichetta del destinatario).
- `Voce narrante\`, `ASMR Aritmetica\`, `ASMR Vuoto\`, `Libri reel\`, `Vuoto lancio\`: motori dei Reel dei libri (vedi la storia 2026).
- `Brani promo 12.12.2026\`: tagli audio delle capsule dai brani MusicAI con licenza.
- Clone del repo sul PC: `C:\Users\krast\OneDrive\Documenti\GitHub\libri-diasio-ch` (`git -c core.autocrlf=true`; file grandi si spingono da lì).

## Drive (fuori dal repo)
- Romanzi, revisioni, copertine KDP: una cartella per libro (struttura in `social/archivio/CLAUDE-storia-2026.md`, sezione «Drive»).
- Musica con licenza dei social: `Audio e Video D. Iasio/1 Musica con licenza (MusicAI)/Audio - Libri/` (Brani promo 12.12.2026: Listino di Natale, Lago di Ghiaccio, Notifica alle 7.14, Chi dimentica, Rubrica 23.10, Sigillo D.IAsio, due versioni ciascuno con licenza).
- Rubrica: `Citazioni D. Iasio/` (testi, revisione, Reel, Storie, prova destinatario).
- Media tolti dal repo dopo l'uscita: `Audio e Video D. Iasio/6 Archivio media social pubblicati/tolti dal repo il <data>/`.
- Il connettore Drive crea solo file di testo; i file binari si copiano dal PC con Desktop Commander (`G:\Il mio Drive\…`).

## Spazio su GitHub
- Limiti Pages: sito massimo 1 GB. Il 12.12.2026, prima della pulizia, il sito era a 991 MB; dopo, circa 450 MB.
- **Dopo ogni serie:** `python3 social/tools/pulisci_media.py` elenca i media dei contenuti usciti e quelli non usati; copiarli prima in Drive (dal clone del PC), poi `--rimuovi`, test, PR. Tenere i file citati da `capsule/capsule.json` (sfondi) e i video delle capsule manuali.
- Togliere file riduce il sito, non il repo (storia di git): riscrivere la storia solo vicino a 1 GB e solo con il sì di Davide.

## Trappole già incontrate
- Fine riga: file LF nell'indice e CRLF sul disco Windows; da Linux `git status` mostra file «modificati» senza differenze: verificare con `git -c core.autocrlf=true status`. Lock vuoti in `.git` lasciati da una VM vanno rimossi.
- La sessione cloud non usa l'API GraphQL di GitHub: PR e unioni con `gh api` REST.
- Chromium in cloud non raggiunge libri.diasio.ch: per il sito pubblico usare curl.
- L'API di Meta non cancella né modifica post e non aggiunge musica della libreria Instagram (solo `audio_name`); le Storie non hanno sticker né link; i contenuti fissati e gli highlight si gestiscono solo dall'app.
- Insights delle Storie disponibili solo per 24 ore: non si misurano con il job del lunedì.
- Zone sicure dei video 9:16: testo tra y 250 e 1650 su 1920.
- Immagini IA: guardarle a piena risoluzione prima di usarle (mani, oggetti impossibili, scritte finte); Firefly gratuito solo da `firefly.adobe.com/generate/image`, Firefly Image 5.

## Mappa dei progetti dell'account (un progetto = un repository = una sessione)
| Repository | Cosa | Online | Visibilità |
|---|---|---|---|
| `libri-diasio-ch` | sito dei romanzi e pubblicazione social | libri.diasio.ch | pubblico |
| `musica-diasio-ch` | pagina artista D.IAsio | musica.diasio.ch | pubblico |
| `gerla` | app della spesa e dei menu | gerla.diasio.ch | pubblico |
| `Campanella` | piattaforma scuola-famiglia | campanella-nine.vercel.app | privato |
| `Bussola` | servizio per padri single in Ticino | bussola-dd85.vercel.app | privato |
| `NewCalendar` | calendario diritti di visita (PWA) | krastaman85.github.io/NewCalendar | privato |
| `davide-diasio-portfolio` | sito portfolio | diasio.ch | privato |
