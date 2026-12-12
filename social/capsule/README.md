# Capsule Dark-Social (dal 11/12/2026)

Reel di 15 secondi pensati per essere **mandati in privato a una persona precisa**: chi guarda li usa al posto delle sue parole. Il segnale che misuriamo è il rapporto **invii / copertura** (condivisioni in DM diviso account raggiunti), che Instagram dichiara come uno dei più pesanti per arrivare a chi non segue il profilo.

Decisioni di Davide (11/12/2026): si parte con «Vuoto a rendere» e l'aggancio natalizio; le capsule prendono il posto dei contenuti che non rendono, meglio pochi contenuti di qualità e misurati; profilo unico `_d.iasio_`; niente volto e niente voce.

## Il modello (fisso, `capsula.py`)

| Tempo | Cosa | Regola |
|---|---|---|
| 0-3 s | **Aggancio** in un riquadro bianco in alto, visibile dal fotogramma 0 | dice a chi mandarlo; massimo 70 caratteri; resta per tutto il video |
| 3-11,5 s | **Atto delegato**: due righe che compaiono una alla volta | fa la cosa al posto di chi invia (ricorda, chiude la discussione, propone, decide, ritrae) |
| 11,5-15 s | **Sigillo**: frase testuale della Puntata 1, in corsivo, su fondo più scuro | è la «firma invisibile»: niente logo, titolo, CTA o «seguimi» nel video |

Titolo del libro e riga Kindle solo in didascalia. Sfondo: un fotogramma dei video di Vuoto già fatti (tagliato in alto per togliere l'etichetta) o una scena Firefly, con avvicinamento lento.

## Audio (verificato l'11/12/2026)

- **API Instagram:** pubblica il video con l'audio che contiene; l'unico parametro audio dei Reel è `audio_name` (nome dell'audio originale, una volta sola). Nessun brano della libreria Instagram, quindi niente audio di tendenza in automatico.
- **Automatico:** brani MusicAI con licenza (PDF in Drive, «Audio - Libri»). Campo `"audio": {"file": "...", "da": secondi}`: `capsula.py` prende 15 s da quel punto, entrata 0,4 s, uscita 2 s, -14 LUFS, picco sotto -1 dBTP. In `social/capsule/audio/` vanno **solo i pezzi brevi**, mai i brani interi (il repo è pubblico). Ogni capsula esce con `audio_nome` = «D. Iasio · Vuoto a rendere». Dal 12/12/2026 le 8 capsule automatiche usano «Listino di Natale» (MusicAI, licenza commerciale, versioni A e B in Drive, «Audio - Libri/Brani promo 12.12.2026»): un tratto diverso per ogni capsula, nessun tratto ripetuto (`brano_previsto` dice versione e secondo di partenza). Da confermare all'ascolto di Davide. Senza `audio` la traccia è muta.
- **Prova A/B:** le capsule con `"pubblicazione": "manuale"` (cap05, cap10) non entrano nel calendario: Davide le pubblica dall'app come Trial Reel con un audio di tendenza e incolla il permalink in `link`. `ciclo.py` le ritrova tra gli ultimi contenuti e le mette in `ESITI.md` con la colonna «Audio», accanto alle capsule automatiche della stessa matrice (cap04, cap03).

## Le 5 matrici (`matrice` nella banca)

`sollecito` (ricordo senza sembrare pesante) · `dibattito` (chiudo la discussione) · `proposta` (regalamelo senza chiederlo) · `decisione` (scegliamo in 5 secondi) · `specchio` (questo sei tu).

## Flusso

1. **Banca** `capsule.json`: per ogni capsula destinatario, matrice, aggancio, atto, sigillo, sfondo, didascalia, data, stato.
2. **Approvazione**: Davide guarda i video; per ogni capsula approvata si mette `"stato": "approvata"` e si lancia `python3 social/capsule/capsula.py calendario` (toglie `sospeso`). Finché non è approvata, la voce resta sospesa e non esce.
3. **Pubblicazione**: `publish.py` le pubblica come **Trial Reel** (`trial_params`, API Instagram): le vede solo chi non segue il profilo. `SS_PERFORMANCE` = Instagram le passa anche ai follower se vanno bene; `MANUAL` = si promuovono dall'app. Solo Instagram (Facebook non ha i Trial Reel). Non contano nel limite di un post di feed al giorno, perché i follower non le vedono.
4. **Ciclo 48 ore**: il workflow `social-capsule` (ogni mattina) lancia `ciclo.py`, che scrive `esiti.json` e `ESITI.md`.
5. **Decisione** (proposta, la scelta resta a Davide):

| Invii / copertura | Decisione | Cosa si fa |
|---|---|---|
| sotto 0,5% | scarta | l'angolazione non si ripropone |
| 0,5-1% | rifai aggancio | zona non coperta dalla guida: si riscrive la riga dei primi 3 s, una volta |
| 1-2% | ottimizza aggancio | due agganci diversi sullo stesso atto e sigillo |
| sopra 2% | serializza | 4 varianti con lo stesso schema, cambia solo il destinatario |

Sotto 150 account raggiunti il rapporto non è affidabile (1 invio su 40 = 2,5%): la capsula resta «in osservazione» fino a 7 giorni. **Le soglie vengono dalla guida e non sono documentate da Meta**: punto di partenza, da ricalibrare dopo i primi due lotti. Per confronto, la media del profilo al 7/12/2026 era 6 invii su 7.462 account raggiunti (0,08%) su 132 post.

## Comandi

```
python3 social/capsule/capsula.py render cap01 cap04   # o "tutte"; video in social/video/capNN-slug.mp4
python3 social/capsule/capsula.py foglio tutte         # 3 fotogrammi per capsula, controllo a vista
python3 social/capsule/capsula.py calendario           # scrive le voci capNN-slug in calendar.json
python3 social/capsule/ciclo.py --prova                # rigenera ESITI.md senza rete
python3 -m unittest social/test_capsule.py             # sigilli testuali, forma, calendario, trial_params, soglie
```

Nuova capsula: aggiungerla in coda a `capsule.json` con un id nuovo (`capNN`), sigillo copiato dall'EPUB di `download/`, poi `render`, `foglio`, `calendario`, test.
