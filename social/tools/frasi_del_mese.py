"""Carosello «Le frasi del mese» della rubrica delle 23:10 (decisione di Davide del 12/12/2026, approfondimento dell'analisi Instagram).

Perché: la rubrica porta persone nuove ma quasi nessuno salva; questo carosello è il primo contenuto pensato per essere salvato.
Come la rubrica: solo le frasi dell'autore (testo identico a social/citazioni/citazioni.json), firma «— D. Iasio» una volta,
nessuna pubblicità ai libri. Grafica solo tipografica (nessuna immagine IA).

Uso: python3 social/tools/frasi_del_mese.py dicembre q40 q42 q44 q45 q50 q53 q55 q58
Esce in social/img/raccolte/qr-<mese>-NN.jpg (1080x1350): copertina, una slide per frase, chiusura."""
import json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RADICE = Path(__file__).resolve().parents[2]
CIT = RADICE / "social" / "citazioni" / "citazioni.json"
OUT = RADICE / "social" / "img" / "raccolte"
FONT_SERIF = RADICE / "social" / "capsule" / "fonts" / "SourceSerif4-Italic.ttf"
FONT_SANS = RADICE / "social" / "capsule" / "fonts" / "Inter-Bold.otf"
W, H = 1080, 1350
FONDO, TESTO, OTTONE, SPENTO = (14, 13, 12), (242, 236, 224), (196, 164, 112), (150, 140, 124)
APPUNTAMENTO = ("Una frase alle 23:10,", "il martedì, il giovedì e il sabato.")


def serif(n):
    return ImageFont.truetype(str(FONT_SERIF), n)


def sans(n):
    return ImageFont.truetype(str(FONT_SANS), n)


def fondo(seme):
    """Nero caldo con vignettatura e grana leggera, uguale su tutte le slide (cambia solo la grana)."""
    img = Image.new("RGB", (W, H), FONDO)
    alone = Image.new("L", (W, H), 0)
    ImageDraw.Draw(alone).ellipse((-200, -120, W + 200, H + 260), fill=60)
    alone = alone.filter(ImageFilter.GaussianBlur(220))
    img = Image.composite(Image.new("RGB", (W, H), (34, 31, 27)), img, alone)
    rnd = random.Random(seme)
    grana = Image.effect_noise((W // 2, H // 2), 18).resize((W, H)).point(lambda v: 128 + (v - 128) // 4)
    img = Image.blend(img, Image.merge("RGB", (grana, grana, grana)), 0.05)
    d = ImageDraw.Draw(img)
    for _ in range(40):   # poche polveri, posizioni fisse per seme
        x, y = rnd.randrange(W), rnd.randrange(H)
        d.point((x, y), fill=(60, 56, 50))
    return img


def etichetta(d, testo, y=96):
    f = sans(26)
    x = 90
    for ch in testo.upper():   # spaziatura larga, lettera per lettera
        d.text((x, y), ch, font=f, fill=OTTONE)
        x += d.textlength(ch, font=f) + 5


def a_capo(d, parole, font, larg):
    righe, cur = [], []
    for p in parole:
        prova = " ".join(w for w, _ in cur + [(p[0], 0)])
        if cur and d.textlength(prova, font=font) > larg:
            righe.append(cur)
            cur = []
        cur.append(p)
    if cur:
        righe.append(cur)
    return righe


def frase(d, testo, enfasi, y_centro, size=58, larg=880):
    """Frase centrata a sinistra, la parola d'enfasi in ottone (come nei Reel della rubrica)."""
    enf = set(enfasi.lower().split())
    parole = [(w, w.strip("«».,:;?!’").lower() in enf) for w in testo.split()]
    while True:
        f = serif(size)
        righe = a_capo(d, parole, f, larg)
        lh = int(size * 1.32)
        if len(righe) * lh <= 640 or size <= 44:
            break
        size -= 2
    y = y_centro - len(righe) * lh // 2
    for r in righe:
        x = 90
        for w, e in r:
            d.text((x, y), w, font=f, fill=OTTONE if e else TESTO)
            x += d.textlength(w + " ", font=f)
        y += lh
    return y


def salva(img, mese, n):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"qr-{mese}-{n:02d}.jpg"
    img.save(p, quality=92)
    return p.relative_to(RADICE).as_posix()


def main(mese, ids):
    cit = json.loads(CIT.read_text(encoding="utf-8"))["citazioni"]
    per_n = {i + 1: c for i, c in enumerate(cit)}
    scelte = [per_n[int(q[1:3])] for q in ids]
    tot = len(scelte)
    file = []
    # copertina
    img = fondo(0); d = ImageDraw.Draw(img)
    etichetta(d, "Rubrica delle 23:10")
    d.text((86, 420), "Le frasi", font=serif(132), fill=TESTO)
    d.text((86, 570), f"di {mese}", font=serif(132), fill=OTTONE)
    d.text((90, 790), f"{tot} frasi da salvare.", font=serif(52), fill=TESTO)
    d.text((90, 860), "E da mandare a chi se le merita.", font=serif(52), fill=TESTO)
    d.text((90, 1180), "Scorri  →", font=sans(30), fill=SPENTO)
    file.append(salva(img, mese, 1))
    for i, c in enumerate(scelte, 1):
        img = fondo(i); d = ImageDraw.Draw(img)
        etichetta(d, f"Le frasi di {mese} · {i}/{tot}")
        frase(d, c["testo"], c.get("enfasi", ""), 660)   # firma una sola volta, nell'ultima slide (regola del 31/10/2026)
        file.append(salva(img, mese, i + 1))
    img = fondo(99); d = ImageDraw.Draw(img)
    etichetta(d, "Rubrica delle 23:10")
    d.text((86, 430), "Salvale.", font=serif(120), fill=TESTO)
    d.text((86, 570), "Prima o poi servono.", font=serif(76), fill=OTTONE)
    d.text((90, 820), APPUNTAMENTO[0], font=serif(48), fill=TESTO)
    d.text((90, 884), APPUNTAMENTO[1], font=serif(48), fill=TESTO)
    d.text((90, 1040), "— D. Iasio", font=serif(44), fill=SPENTO)
    file.append(salva(img, mese, tot + 2))
    print("\n".join(file))
    return file


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
