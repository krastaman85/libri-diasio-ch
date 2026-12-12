"""Capsule Dark-Social: dalla banca (capsule.json) ai Reel 9:16 e alle voci del calendario.

Uso:
  python3 social/capsule/capsula.py render cap01 cap04        # rende le capsule indicate (o "tutte")
  python3 social/capsule/capsula.py foglio                # foglio di controllo (3 fotogrammi per capsula)
  python3 social/capsule/capsula.py calendario            # scrive/aggiorna le voci capNN-slug in calendar.json

Modello fisso (15 s, 1080x1920, 30 fps, leggibile senza audio):
  0,0-15 s  aggancio in alto, riquadro bianco con testo nero (chi deve ricevere il video), visibile dal fotogramma 0
  3,0-11,5 s  atto delegato: due righe che compaiono una alla volta al centro
  11,5-15 s  sigillo: la frase testuale della Puntata 1, in corsivo, su fondo più scuro; nessun logo, nessuna CTA
Lo sfondo è un fotogramma di un video già pubblicato o una scena Firefly, con un avvicinamento lento.
Serve ffmpeg. Font nella cartella fonts/ accanto (OFL).
"""
import json, subprocess, sys, tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

QUI = Path(__file__).resolve().parent
REPO = QUI.parent.parent
BANCA = QUI / "capsule.json"
USCITA = REPO / "social" / "video"
W, H, FPS, DUR = 1080, 1920, 30, 15.0
T_ATTO1, T_ATTO2, T_SIGILLO = 3.0, 6.6, 11.5
SANS = QUI / "fonts" / "Inter-Bold.otf"
SERIF = QUI / "fonts" / "SourceSerif4-Italic.ttf"
MARGINE = 96                # zona sicura laterale
Y_AGGANCIO = 300            # sotto la fascia «Reels» e profilo (circa 270 px)


def banca():
    return json.loads(BANCA.read_text(encoding="utf-8"))


def nome(c):
    return f"{c['id']}-{c['slug']}"


def a_capo(testo, font, larghezza, d):
    """A capo bilanciato: stesso numero di righe del taglio più largo, ma righe di lunghezza simile (niente parola sola in fondo)."""
    righe = _a_capo(testo, font, larghezza, d)
    lo, hi = larghezza * 0.4, larghezza
    while hi - lo > 4:
        mid = (lo + hi) / 2
        if len(_a_capo(testo, font, mid, d)) == len(righe):
            hi = mid
        else:
            lo = mid
    return _a_capo(testo, font, hi, d)


def _a_capo(testo, font, larghezza, d):
    righe, riga = [], ""
    for parola in testo.split():
        prova = (riga + " " + parola).strip()
        if d.textlength(prova, font=font) <= larghezza:
            riga = prova
        else:
            righe.append(riga)
            riga = parola
    if riga:
        righe.append(riga)
    return righe


def sfondo(c, tmp):
    s = c["sfondo"]
    if "video" in s:
        f = Path(tmp) / "bg.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(s.get("da", 0.6)), "-i", str(REPO / s["video"]),
                        "-frames:v", "1", str(f)], check=True)
        im = Image.open(f).convert("RGB")
        taglio = int(im.height * s.get("taglia_alto", 0.22))   # via l'etichetta «VUOTO A RENDERE» e il segno IA dei video già usciti
        im = im.crop((0, taglio, im.width, im.height))
    else:
        im = Image.open(REPO / s["immagine"]).convert("RGB")
    # riempi 1080x1920 (cover) con un margine del 10% per l'avvicinamento
    sc = max(W * 1.1 / im.width, H * 1.1 / im.height)
    im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
    return im


def fotogramma(base, t):
    z = 1.0 + 0.08 * (t / DUR)                        # avvicinamento lento e continuo
    cw, ch = W * 1.1 / z, H * 1.1 / z
    x0 = (base.width - cw) / 2
    y0 = (base.height - ch) / 2
    return base.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((W, H), Image.BILINEAR)


def comparsa(t, da, durata=0.35):
    return max(0.0, min(1.0, (t - da) / durata))


class Strati:
    """Testi pre-calcolati una volta sola: il rendering di 450 fotogrammi resta veloce."""

    def __init__(self, c):
        d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        self.f_agg = ImageFont.truetype(str(SANS), 50)
        self.f_atto = ImageFont.truetype(str(SANS), 58)
        self.f_sig = ImageFont.truetype(str(SERIF), 72)
        self.agg = a_capo(c["aggancio"], self.f_agg, W - 2 * MARGINE - 60, d)
        self.atto = [a_capo(r, self.f_atto, W - 2 * MARGINE, d) for r in c["atto"]]
        self.sig = a_capo(c["sigillo"], self.f_sig, W - 2 * MARGINE - 20, d)
        if len(self.sig) > 5:
            self.f_sig = ImageFont.truetype(str(SERIF), 60)
            self.sig = a_capo(c["sigillo"], self.f_sig, W - 2 * MARGINE - 20, d)

    def aggancio(self, img, y0=Y_AGGANCIO):
        d = ImageDraw.Draw(img)
        lh = 66
        h = lh * len(self.agg) + 56
        larg = max(d.textlength(r, font=self.f_agg) for r in self.agg) + 64
        x = (W - larg) / 2
        d.rounded_rectangle((x, y0, x + larg, y0 + h), radius=22, fill=(255, 255, 255))
        for i, r in enumerate(self.agg):
            d.text((W / 2, y0 + 28 + i * lh + lh / 2), r, font=self.f_agg, fill=(14, 14, 14), anchor="mm")
        return y0 + h

    def testo(self, img, righe, font, y_centro, lh, alfa, colore=(255, 255, 255)):
        if alfa <= 0:
            return
        strato = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(strato)
        y = y_centro - lh * len(righe) / 2 + lh / 2
        for r in righe:
            for dx, dy in ((3, 3), (0, 3), (3, 0), (-2, 2)):
                d.text((W / 2 + dx, y + dy), r, font=font, fill=(0, 0, 0, int(170 * alfa)), anchor="mm")
            d.text((W / 2, y), r, font=font, fill=colore + (int(255 * alfa),), anchor="mm")
            y += lh
        img.alpha_composite(strato)


def audio_in(c):
    """Ingresso audio e filtro: il pezzo da 15 s del brano con licenza indicato in "audio" (file in social/capsule/audio/,
    solo pezzi brevi: il repo è pubblico), entrata 0,4 s, uscita 2 s, -14 LUFS e picco sotto -1 dBTP.
    Senza "audio" la traccia è muta (le capsule si capiscono senza suono)."""
    a = c.get("audio")
    if not a:
        return ["-f", "lavfi", "-t", str(DUR), "-i", "anullsrc=r=48000:cl=stereo"]
    filtro = (f"[1:a]atrim=start={a.get('da', 0)}:duration={DUR},asetpts=PTS-STARTPTS,"
              f"afade=t=in:d=0.4,afade=t=out:st={DUR - 2}:d=2,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    return ["-i", str(QUI / "audio" / a["file"]), "-filter_complex", filtro, "-map", "0:v", "-map", "[a]"]


def rendi(c, uscita=None):
    uscita = Path(uscita or USCITA / f"{nome(c)}.mp4")
    st = Strati(c)
    with tempfile.TemporaryDirectory() as tmp:
        base = sfondo(c, tmp)
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               *audio_in(c),
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
               "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", str(DUR), "-movflags", "+faststart", str(uscita)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(DUR * FPS)):
            t = i / FPS
            img = fotogramma(base, t).convert("RGBA")
            buio = 0.56 + 0.22 * comparsa(t, T_SIGILLO, 0.6)        # il fondo si scurisce per il sigillo
            img.alpha_composite(Image.new("RGBA", img.size, (8, 8, 10, int(255 * buio))))
            fine_agg = st.aggancio(img, c.get("y_aggancio", Y_AGGANCIO))
            centro = (fine_agg + 1600) / 2
            if t < T_SIGILLO + 0.4:
                via = 1 - comparsa(t, T_SIGILLO - 0.1, 0.4)
                a1, a2 = st.atto
                lh = 74
                blocco = lh * (len(a1) + len(a2)) + 40
                y1 = centro - blocco / 2 + lh * len(a1) / 2
                y2 = y1 + lh * len(a1) / 2 + 40 + lh * len(a2) / 2
                st.testo(img, a1, st.f_atto, y1, lh, comparsa(t, T_ATTO1) * via)
                st.testo(img, a2, st.f_atto, y2, lh, comparsa(t, T_ATTO2) * via)
            st.testo(img, st.sig, st.f_sig, centro, int(st.f_sig.size * 1.32), comparsa(t, T_SIGILLO, 0.6), (246, 236, 214))
            p.stdin.write(img.convert("RGB").tobytes())
        p.stdin.close()
        if p.wait():
            raise SystemExit(f"ffmpeg non riuscito per {nome(c)}")
    print(f"{nome(c)}: {uscita.relative_to(REPO) if uscita.is_relative_to(REPO) else uscita}")
    return uscita


def foglio(ids, uscita="/tmp/capsule-foglio.jpg"):
    """Tre fotogrammi per capsula (aggancio, atto, sigillo) a 270 px: controllo a vista prima della PR."""
    righe = []
    for c in ids:
        v = USCITA / f"{nome(c)}.mp4"
        tiles = []
        for t in (0.0, 9.0, 14.0):
            with tempfile.NamedTemporaryFile(suffix=".png") as f:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(v), "-frames:v", "1", f.name], check=True)
                tiles.append(Image.open(f.name).convert("RGB").resize((270, 480)))
        righe.append(tiles)
    im = Image.new("RGB", (270 * 3, 480 * len(righe)))
    for r, tiles in enumerate(righe):
        for k, t in enumerate(tiles):
            im.paste(t, (k * 270, r * 480))
    im.save(uscita, quality=85)
    print(uscita)


def scegli(args):
    cs = banca()["capsule"]
    if not args or args == ["tutte"]:
        return cs
    return [c for c in cs if c["id"] in args or nome(c) in args]


# ---------- calendario ----------
AUDIO_NOME = "D. Iasio · Vuoto a rendere"     # nome dell'audio originale su Instagram (audio_name dell'API, si può dare una volta sola)
KINDLE_IG = "«Vuoto a rendere» di D. Iasio: su Amazon Kindle e in Kindle Unlimited, link in bio."
TAG_IG = "#RomanzoSatirico #Satira #Ticino #BookstagramItalia #ScrittoriSvizzeri"


def didascalia(c):
    return f"{c['didascalia']}\n\n{KINDLE_IG}\nVideo creato con l'IA.\n\n{TAG_IG}"


def calendario():
    """Aggiunge o aggiorna le voci capNN-slug (Trial Reel solo Instagram) per le capsule con campo "quando".
    Le voci già pubblicate non si toccano. Il JSON si riscrive con indent=2 e ensure_ascii=False."""
    f = REPO / "social" / "calendar.json"
    testo = f.read_text(encoding="utf-8")
    cal = json.loads(testo)
    pub = json.loads((REPO / "social" / "published.json").read_text(encoding="utf-8"))["pubblicati"]
    per_id = {p["id"]: p for p in cal["post"]}
    n = 0
    for c in banca()["capsule"]:
        pid = nome(c)
        if c.get("pubblicazione") == "manuale" and pid in per_id and pid not in pub:   # prova A/B: la pubblica Davide dall'app con un audio di tendenza
            cal["post"].remove(per_id.pop(pid))
        if not c.get("quando") or c.get("pubblicazione") == "manuale":
            continue
        if pid in pub:
            continue
        voce = {"id": pid, "tipo": "reel", "quando": c["quando"], "segmento": "capsula",
                "video": f"social/video/{pid}.mp4", "piattaforme": ["instagram"],
                "trial": c.get("trial", "SS_PERFORMANCE"), "miniatura_ms": 0,
                "audio_nome": AUDIO_NOME,
                "didascalia": didascalia(c)}
        if c.get("stato") != "approvata":
            voce["sospeso"] = True          # esce solo dopo il sì di Davide (stato "approvata" nella banca)
            voce["nota"] = "capsula da approvare: in social/capsule/capsule.json mettere stato approvata e rilanciare calendario"
        if pid in per_id:
            per_id[pid].clear(); per_id[pid].update(voce)
        else:
            cal["post"].append(voce)
        n += 1
    fine = "\r\n" if "\r\n" in testo else "\n"
    out = json.dumps(cal, indent=2, ensure_ascii=False) + "\n"
    f.write_text(out.replace("\n", fine), encoding="utf-8", newline="")
    print(f"calendario: {n} capsule scritte")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "render":
        for c in scegli(args):
            rendi(c)
    elif cmd == "foglio":
        foglio(scegli(args))
    elif cmd == "calendario":
        calendario()
    else:
        raise SystemExit(__doc__)
