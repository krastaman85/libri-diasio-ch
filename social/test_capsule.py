"""Controlli delle Capsule Dark-Social (dal 11/12/2026).
Uso: python3 -m unittest social/test_capsule.py
- il sigillo di ogni capsula è testuale dalla Puntata 1 (download/*.epub);
- forma: aggancio breve, due righe di atto, matrice nota, niente titolo né CTA nel video;
- calendario: ogni capsula con data ha la sua voce capNN-slug, Trial Reel solo Instagram, sospesa finché non è approvata;
- publish.py manda trial_params a Instagram;
- ciclo.py decide con le soglie della guida."""
import html, json, re, sys, unittest, zipfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR))
sys.path.insert(0, str(DIR / "capsule"))
import publish  # noqa: E402
import ciclo  # noqa: E402

EPUB = {"vuoto": DIR.parent / "download" / "vuoto-a-rendere-puntata-1.epub"}
MATRICI = {"sollecito", "dibattito", "proposta", "decisione", "specchio"}


def norma(s):
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip()


def testo_epub(f):
    with zipfile.ZipFile(f) as z:
        parti = [z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".xhtml")]
    return norma(html.unescape(re.sub(r"<[^>]+>", " ", " ".join(parti))))


BANCA = json.loads((DIR / "capsule" / "capsule.json").read_text(encoding="utf-8"))


class Banca(unittest.TestCase):
    def test_sigillo_testuale(self):
        t = testo_epub(EPUB[BANCA["libro"]])
        for c in BANCA["capsule"]:
            self.assertIn(norma(c["sigillo"]), t, f"{c['id']}: il sigillo non è nella Puntata 1")

    def test_forma(self):
        ids = [c["id"] for c in BANCA["capsule"]]
        self.assertEqual(len(ids), len(set(ids)))
        for c in BANCA["capsule"]:
            self.assertRegex(c["id"], r"^cap\d\d$")
            self.assertIn(c["matrice"], MATRICI, c["id"])
            self.assertLessEqual(len(c["aggancio"]), 70, f"{c['id']}: aggancio troppo lungo per i primi 3 secondi")
            self.assertEqual(len(c["atto"]), 2, c["id"])
            video = " ".join([c["aggancio"], *c["atto"]]).lower()
            self.assertNotRegex(video, r"amazon|kindle|link in bio|seguimi|segui |vuoto a rendere|d\. iasio", f"{c['id']}: niente titolo o CTA dentro il video")
            if c.get("audio"):
                self.assertTrue((DIR / "capsule" / "audio" / c["audio"]["file"]).exists(), f"{c['id']}: manca il pezzo audio")
            s = c["sfondo"]
            self.assertTrue((DIR.parent / (s.get("video") or s.get("immagine"))).exists(), f"{c['id']}: manca lo sfondo")


class Calendario(unittest.TestCase):
    def test_voci_coerenti(self):
        cal = {p["id"]: p for p in json.loads((DIR / "calendar.json").read_text(encoding="utf-8"))["post"]}
        pub = json.loads((DIR / "published.json").read_text(encoding="utf-8"))["pubblicati"]
        for c in BANCA["capsule"]:
            pid = f"{c['id']}-{c['slug']}"
            if c.get("pubblicazione") == "manuale":
                self.assertNotIn(pid, cal, f"{pid}: la pubblica Davide a mano, non deve stare nel calendario automatico")
                continue
            if not c.get("quando") or pid in pub:
                continue
            p = cal.get(pid)
            self.assertIsNotNone(p, f"{pid}: manca in calendar.json (python3 social/capsule/capsula.py calendario)")
            self.assertEqual(p["quando"], c["quando"], pid)
            self.assertEqual(p["piattaforme"], ["instagram"], pid)
            self.assertIn(p["trial"], ("MANUAL", "SS_PERFORMANCE"), pid)
            self.assertEqual(bool(p.get("sospeso")), c.get("stato") != "approvata", f"{pid}: esce solo se approvata")
            self.assertTrue((DIR.parent / p["video"]).exists(), f"{pid}: manca il video")


class TrialReel(unittest.TestCase):
    def test_trial_params(self):
        chiamate = []

        def finto(base, method, path, token, params=None):
            chiamate.append((method, path, params or {}))
            if path == "me":
                return {"user_id": "U1"}
            if method == "GET":
                return {"status_code": "FINISHED", "permalink": "https://example.test/p"}
            return {"id": "id1"}

        p = {"id": "cap01-x", "tipo": "reel", "video": "social/video/cap01-x.mp4", "didascalia": "d", "trial": "SS_PERFORMANCE"}
        with mock.patch.object(publish, "call", finto), mock.patch.object(publish.time, "sleep"):
            publish.publish_instagram(p, "https://example.test/v.mp4", "T")
        cont = [c for c in chiamate if c[0] == "POST" and c[1] == "U1/media"][0][2]
        self.assertEqual(cont["media_type"], "REELS")
        self.assertEqual(json.loads(cont["trial_params"]), {"graduation_strategy": "SS_PERFORMANCE"})
        self.assertNotIn("share_to_feed", cont)


class Soglie(unittest.TestCase):
    def test_decisioni(self):
        due_giorni, otto = timedelta(hours=49), timedelta(days=8)
        self.assertEqual(ciclo.verdetto(500, 5, timedelta(hours=10))[1], "in attesa")
        self.assertEqual(ciclo.verdetto(60, 2, due_giorni)[1], "in osservazione")
        self.assertEqual(ciclo.verdetto(400, 1, due_giorni)[1], "scarta")          # 0,25%
        self.assertEqual(ciclo.verdetto(400, 3, due_giorni)[1], "rifai aggancio")  # 0,75%
        self.assertEqual(ciclo.verdetto(400, 6, due_giorni)[1], "ottimizza aggancio")  # 1,5%
        self.assertEqual(ciclo.verdetto(400, 10, due_giorni)[1], "serializza")     # 2,5%
        self.assertEqual(ciclo.verdetto(60, 2, otto)[1], "serializza")            # dopo 7 giorni si giudica con quel che c'è


if __name__ == "__main__":
    unittest.main()
