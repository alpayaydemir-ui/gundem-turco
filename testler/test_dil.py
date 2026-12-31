"""Dil katmanı: İngilizce okunuş, süzgeç, denetim ve çizim. Türkçe varsayılan kalır."""
import copy
import importlib.util
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "araclar"))
import denetle  # noqa: E402
import dil  # noqa: E402
import okunus  # noqa: E402
import suzgec  # noqa: E402
import uret  # noqa: E402

GUN = date(2026, 12, 31)
VERI = {"seri": {"benzin": {"ad": "Regular gasoline", "not": "EIA, weekly", "bicim": "${}", "seri": [["2026-05-18", 4.5], ["2026-09-07", 3.9], ["2026-12-28", 3.32]]}}}
DOLGU = " ".join(["This sentence keeps the narration inside the allowed length for the test."] * 4)
BOLUM = {"dizi": "rakam", "baslik": "Your raise did not keep up", "ozet": "Pay and prices over one year.", "etiketler": ["inflation"], "sahneler": [
    {"tip": "kapak", "baslik": "Your raise lost the race", "vurgu": "lost", "buyuk": "–0.7%", "soz": "Pay rose 3.0%, but prices rose 3.7%."},
    {"tip": "sayi", "etiket": "Loan", "deger": "$1,234.50", "soz": "Gas costs $3.32 a gallon."},
    {"tip": "grafik", "seri": "benzin", "soz": DOLGU},
    {"tip": "cubuk", "etiket": "One year", "satirlar": [["Pay", 3.0, "+3.0%"], ["Prices", 3.7, "+3.7%"]], "soz": "Here is the gap."},
    {"tip": "baglam", "baslik": "Smaller basket", "metin": "The same hour of work buys a little less.", "soz": "Why it matters: the same hour buys less."}],
    "kaynaklar": [{"ad": "Bureau of Labor Statistics", "url": "https://www.bls.gov/x", "tarih": "2026-12-20", "baslik": "Real Earnings", "kanit": "3.0 3.7 0.7 1,234.50"}]}


class Ingilizce(unittest.TestCase):
    def setUp(self):
        dil.sec("us")
        self.addCleanup(dil.sec)

    def test_okunus(self):
        for a, b in {"$3.39": "three dollars and thirty-nine cents", "$1": "one dollar", "$0.50": "fifty cents", "$1,234": "one thousand two hundred thirty-four dollars", "$1.5 trillion": "one point five trillion dollars",
                     "3.7%": "three point seven percent", "In 2026 and 2005": "In twenty twenty-six and two thousand five", "the 21st and 30th": "the twenty-first and thirtieth", "50¢": "fifty cents", "a 30-year loan": "a thirty-year loan",
                     "12,000,000": "twelve million", "7.21%.": "seven point two one percent."}.items():
            self.assertEqual(okunus.oku(a), b)

    def test_sayi_bicimi(self):
        self.assertEqual((okunus.deger("1,234.5"), okunus.bicim(1234.5), denetle.sayilar("$1,234.50 and 3.7%")), (1234.5, "1,234.50", {1234.5, 3.7}))
        self.assertEqual((dil.tarih("2026-12-31"), dil.buyut("inflation")), ("December 31, 2026", "INFLATION"))

    def test_suzgec(self):
        for metin, renk in {"Gas prices fell again": "yesil", "You should buy this stock": "kirmizi", "The best sportsbook odds": "kirmizi", "A federal judge blocked the rule": "sari", "Congress passed the bill": "sari"}.items():
            self.assertEqual(suzgec.siniflandir(metin)[0], renk, metin)

    def hata(self, degis=lambda b: None):
        b = copy.deepcopy(BOLUM)
        degis(b)
        return " | ".join(denetle.denetle(b, VERI, GUN, "us"))

    def test_denetim(self):
        self.assertEqual(self.hata(), "")
        for degis, beklenen in ((lambda b: b["sahneler"][1].update(deger="$1,235.50"), "kaynağı olmayan sayı: 1235,5"), (lambda b: b["kaynaklar"][0].update(url="https://www.notbls.com/x"), "en az iki ayrı kaynak"),
                                (lambda b: b.update(dizi="skor"), "dizi şunlardan biri"), (lambda b: b["sahneler"][2].update(seri="yok"), "serisi yok")):
            self.assertIn(beklenen, self.hata(degis))

    def test_meta_ingilizce_ve_gizli(self):
        import yukle
        m = uret.meta(BOLUM, "2026-12-31")
        self.assertEqual((yukle.denetle(m), m["gizlilik"], m["yapay_icerik"]), ([], "private", True))
        self.assertIn("Not financial advice", m["aciklama"])
        self.assertNotRegex(m["aciklama"] + " ".join(m["etiketler"]), "[ğışİĞŞ]|Kaynak|Gündem")

    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("numpy", "PIL")), "numpy/pillow yok")
    def test_cizim_guvenli_alanda(self):
        import numpy as np
        from PIL import Image

        import video
        b = copy.deepcopy(BOLUM) | {"tarih": "2026-12-31", "kapanis_soz": dil.u("kapanis")}
        with tempfile.TemporaryDirectory() as t:
            sure = [(4.0, 3.7)] * (len(b["sahneler"]) + 1)
            video.olustur(b, VERI, sure, None, Path(t) / "us", [i * 4 + 3.6 for i in range(len(sure))])
            for y in sorted(Path(t).glob("us-*.png")):
                k = np.asarray(Image.open(y).convert("L")).astype(int)
                with self.subTest(y.name):
                    self.assertLess(k[:, 1040:].max(), 120, "yazı sağ kenara taşıyor")
                    self.assertGreater((k[280:1200] > 150).mean(), 0.004, "sahne boş")


class Yollar(unittest.TestCase):
    def test_ulke_yoldan_bulunur_ve_turkce_kanala_karismaz(self):
        self.assertEqual((dil.yoldan("gunluk/2026-12-27/rakam.json"), dil.yoldan("gunluk-us/2026-12-31/maas.json")), ("tr", "us"))
        self.assertEqual((dil.bolum_adi("tr", "2026-12-27", "rakam"), dil.bolum_adi("us", "2026-12-31", "maas")), ("2026-12-27-rakam", "2026-12-31-us-maas"))
        with tempfile.TemporaryDirectory() as t:
            (p := Path(t) / "gunluk-us" / "2026-12-31" / "rakam.json").parent.mkdir(parents=True)
            p.write_text("{}")
            self.assertEqual(uret.bekleyen(Path(t), GUN, {}), [])

    def test_varsayilan_turkce(self):
        self.assertEqual((dil.kod(), dil.dil(), dil.tarih("2026-12-31"), dil.buyut("ilgi ışık")), ("tr", "tr", "31 Aralık 2026", "İLGİ IŞIK"))


if __name__ == "__main__":
    unittest.main()
