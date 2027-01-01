"""Üretim testleri. Çizim testleri numpy ve pillow ister (yoksa atlanır; uret.yml'de kurulu olarak ayrıca koşar)."""
import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "araclar"))
import denetle  # noqa: E402
import uret  # noqa: E402
import veri_dali  # noqa: E402

CIZIM = all(importlib.util.find_spec(m) for m in ("numpy", "PIL"))
ORNEK = KOK / "gunluk" / "2026-12-27"


class Akis(unittest.TestCase):
    def test_bekleyen_yalniz_yeni_ve_yuklenmemis(self):
        with tempfile.TemporaryDirectory() as t:
            for y in ("2026-12-24/rakam", "2026-12-26/dunya", "2026-12-27/rakam", "2026-12-27/skor", "2026-12-27/veri", "2026-12-28/rakam"):
                (p := Path(t) / "gunluk" / f"{y}.json").parent.mkdir(parents=True, exist_ok=True)
                p.write_text("{}")
            b = uret.bekleyen(Path(t), date(2026, 12, 27), {"2026-12-27-skor": {}})
            self.assertEqual([f"{y.parent.name}/{y.stem}" for y in b], ["2026-12-27/rakam"])

    def test_veri_dalinda_ozet_ve_suclama_yok(self):
        o = {"baslik": "A", "kaynak": "K", "url": "u", "zaman": "z", "ilgi": 1, "ozet": "gizli"}
        s = veri_dali.sadelestir({"tarih": "t", "zaman": "z", "eksik": [], "haber": {"karar": [o, {**o, "dikkat": ["yargı"]}, {**o, "baslik": "B", "dikkat": ["siyaset"]}]}})
        self.assertEqual([x["baslik"] for x in s["haber"]["karar"]], ["A", "B"])
        self.assertNotIn("gizli", json.dumps(s))

    def test_alinti_sayfada_aynen_aranir_baslik_sayilmaz(self):
        sayfa = "<title>Yılmaz: Hazırız</title><h1>Yılmaz: Hazırız biz</h1><p><a href=x>A Partisi</a> Genel Başkanı Ayşe Yılmaz, &quot;İzmir&#8217;de <b>kazanacağız</b>&quot; dedi.</p>"
        b = lambda **k: {"kaynaklar": [{"ad": "K", "url": "https://k"}], "sahneler": [{"tip": "alinti", "kaynak": 0, "kisi": "Ayşe Yılmaz", "gorev": "A Partisi Genel Başkanı", "alinti": "İzmir'de kazanacağız", **k}]}      # noqa: E731
        bak = lambda **k: " ".join(uret.alintilari_dogrula(b(**k), lambda u: sayfa.encode()))      # noqa: E731
        self.assertEqual(bak(), "")
        self.assertIn("söz kaynakta geçmiyor", bak(alinti="Hazırız biz"))
        self.assertIn("söz kaynakta geçmiyor", bak(alinti="Ankara'da kazanacağız"))
        self.assertIn("unvan kaynakta geçmiyor", bak(gorev="B Partisi Genel Başkanı"))

        def kapali(u):
            raise OSError
        self.assertIn("kaynak açılamadı", uret.alintilari_dogrula(b(), kapali)[0])

    def test_ornek_bolumler_denetimden_gecer(self):
        veri = json.loads((ORNEK / "veri.json").read_text(encoding="utf-8"))
        for dizi in denetle.DIZI:
            with self.subTest(dizi):
                self.assertEqual(denetle.denetle(json.loads((ORNEK / f"{dizi}.json").read_text(encoding="utf-8")), veri, date(2026, 12, 27)), [])


@unittest.skipUnless(CIZIM, "numpy/pillow yok")
class Cizim(unittest.TestCase):
    def test_altyazi_butun_kelimeler_sirayla_ve_bosluksuz(self):
        import canli
        import video
        soz = "Fenerbahçe ise 28 puanla 6. sırada. Dolar 51,55 lira: artış sürüyor, ama yavaş."
        p = [(a, o, " ".join(w for *_, w in k)) for a, o, k in video.altyazi(soz, canli.kelimeler(soz, 0.0, 6.0))]
        self.assertEqual(" ".join(m for _, _, m in p), soz)
        self.assertEqual((p[0][0], round(p[-1][1], 6)), (0.0, 6.3))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(p, p[1:])))
        self.assertIn("6. sırada.", " ".join(m for _, _, m in p if "sırada" in m))
        self.assertLessEqual(max(len(m) for _, _, m in p), 32)

    def test_fotograf_kutuphanesi_lisansli_ve_kunyeli(self):
        import portre
        from PIL import Image
        self.assertEqual({f.name for f in portre.KLASOR.glob("*.jpg")}, {k["dosya"] for k in portre.KUNYE.values()})
        for kisi, k in portre.KUNYE.items():
            with self.subTest(kisi):
                self.assertRegex(k["lisans"], r"^(CC BY(-SA)? [234]\.0|CC0|kamu malı)")
                self.assertNotRegex(k["lisans"], r"NC|ND")          # ticari kullanıma ve kırpmaya kapalı lisans olmaz
                self.assertTrue(k["yazar"] and k["yil"] and k["sayfa"].startswith("https://commons.wikimedia.org/"))
                with Image.open(portre.KLASOR / k["dosya"]) as im:
                    self.assertGreater(k["odak"][2] * im.height, 120)          # yüz bulanık olmayacak kadar büyük
        b = json.loads((ORNEK / "soz.json").read_text(encoding="utf-8"))
        m = uret.meta(b, "2026-12-27")["aciklama"]
        for k in portre.kisiler(b):
            self.assertIn(portre.KUNYE[k]["yazar"], m)
            self.assertIn(portre.KUNYE[k]["sayfa"], m)

    def test_alinti_giris_sozunden_ayrilir_ve_efekt_konusmayi_uzatmaz(self):
        import canli
        b = json.loads((ORNEK / "soz.json").read_text(encoding="utf-8"))
        for s in canli.sozler(b):
            g = canli.giris_sozu(s)
            self.assertTrue(g and g.endswith(":"), s["soz"])
            k = canli.kelimeler(s["soz"], 0, 6.0)
            self.assertTrue(0.5 < canli.alinti_ani(s, k) < 5.0)
        x = canli.efekt(b, [(5.0, 4.5)] * (len(b["sahneler"]) + 1), 8000)
        self.assertTrue(0 < abs(x).max() < 0.2)

    def test_her_dizi_cizilir_ve_guvenli_alanda_kalir(self):
        import numpy as np
        from PIL import Image

        import video
        veri = json.loads((ORNEK / "veri.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as t:
            for dizi in denetle.DIZI:
                b = json.loads((ORNEK / f"{dizi}.json").read_text(encoding="utf-8")) | {"tarih": "2026-12-27", "kapanis_soz": uret.KAPANIS}
                sure = [(4.0, 3.7)] * (len(b["sahneler"]) + 1)
                video.olustur(b, veri, sure, None, Path(t) / dizi, [i * 4 + 3.6 for i in range(len(sure))])
                for y in sorted(Path(t).glob(f"{dizi}-*.png")):
                    k = np.asarray(Image.open(y).convert("L")).astype(int)
                    with self.subTest(y.name):
                        self.assertEqual(k.shape, (1920, 1080))
                        self.assertLess(k[:, 1040:].max(), 120, "yazı sağ kenara taşıyor")
                        self.assertGreater((k[280:1200] > 150).mean(), 0.004, "sahne boş")

    def test_meta_yukleyiciden_gecer(self):
        import yukle
        for dizi in denetle.DIZI:
            m = uret.meta(json.loads((ORNEK / f"{dizi}.json").read_text(encoding="utf-8")), "2026-12-27")
            self.assertEqual(yukle.denetle(m), [])
            self.assertEqual((m["gizlilik"], bool(yukle.yayin_plani(m)), m["yapay_icerik"]), ("private", False, True) if dizi in ("karar", "soz") else ("public", True, True))
            self.assertIn("https://", m["aciklama"])
        self.assertIn("yatırım tavsiyesi değildir", uret.meta(json.loads((ORNEK / "rakam.json").read_text(encoding="utf-8")), "2026-12-27")["aciklama"])

    def test_riskli_bolum_gizli_digeri_acik(self):
        b = json.loads((ORNEK / "rakam.json").read_text(encoding="utf-8"))
        g = lambda **k: uret.meta({**b, **k}, "2026-12-27")["gizlilik"]      # noqa: E731
        self.assertEqual((g(), denetle.onay_nedeni(b)), ("public", []))
        for ozet in ("Mahkeme davayı karara bağladı.", "CHP Genel Başkanı açıkladı.", "Depremde hasar oluştu.", "Öne sürülen iddia edildi.", "Göçmen sayısı açıklandı.", "S-400'ler ülkeden ayrıldı.", "F-35 teslimi bekleniyor."):
            self.assertEqual(g(ozet=ozet), "private", ozet)
        self.assertEqual(g(onay="iki kaynağın rakamı farklı"), "private")                # yazan emin değilse
        self.assertEqual(uret.meta(json.loads((ORNEK / "soz.json").read_text(encoding="utf-8")), "2026-12-27")["gizlilik"], "private")

    def test_ses_benzerligi(self):
        import ses
        self.assertGreater(ses.benzerlik("Dolar 51,55 lira.", "dolar elli bir virgül elli beş lira"), 0.98)
        self.assertLess(ses.benzerlik("Dolar 51,55 lira.", "euro kırk iki lira oldu"), 0.6)

    def test_metin_cumlelere_ayrilir_kisa_cumle_tek_kalmaz(self):
        import ses
        self.assertEqual(ses.parcala("Kaynaklar açıklamada. Gündem Turco."), ["Kaynaklar açıklamada. Gündem Turco."])
        c = ["Dolar bir yılda yüzde yirmi arttı ve elli bir liraya geldi.", "Euro ise aynı dönemde daha sakin kaldı."]
        self.assertEqual(ses.parcala(" ".join(c)), c)
        uzun = ses.parcala(", ".join(["bu uzun cümlenin bir parçası"] * 12) + ".")
        self.assertGreater(len(uzun), 1)
        self.assertLessEqual(max(map(len, uzun)), 200)

    def test_belgesel_sesi_yanlis_okuyunca_yeniden_dener(self):
        from unittest import mock

        import numpy as np

        import ses
        ton = np.concatenate([np.sin(np.arange(ses.HZ) / 20) * 0.5, np.zeros(ses.HZ // 2)]).astype(np.float32)
        metin, denenen = "Merkez Bankası faiz kararını açıkladı.", []

        def motor(m, i):
            denenen.append(i)
            return ton
        uzun = [("MHP", 0.0, 1.2), (" açıkladı.", 1.2, 1.9)]
        cevap = iter([("bambaşka bir söz", [("söz", 0.5, 0.9)]), (metin, uzun), (metin, [("Merkez", 0.1, 0.4), ("açıkladı.", 0.5, 1.0)])])
        with mock.patch.dict(ses.MOTOR, {"belgesel": motor}), mock.patch.object(ses, "duy", lambda x: next(cevap)):
            x, b, kelime = ses.seslendir(metin, "belgesel")
        self.assertEqual((denenen, b), ([0, 1, 2], 1.0))          # yanlış okuma ve hecesi uzayan okuma elenir
        self.assertEqual([w for *_, w in kelime], metin.split())
        self.assertEqual(sorted(kelime), kelime)
        self.assertLess(len(x), 1.2 * ses.HZ)
        with mock.patch.dict(ses.MOTOR, {"belgesel": motor}), mock.patch.object(ses, "duy", lambda x: ("alakasız", [("alakasız", 0.1, 0.5)])), self.assertRaises(RuntimeError):
            ses.seslendir(metin, "belgesel")

    def test_ses_kaydi_yoksa_baska_sese_gecmez(self):
        from unittest import mock

        import ses
        with mock.patch.dict("os.environ", {"SES_REF": "/yok/ses.flac"}), self.assertRaisesRegex(RuntimeError, "bulunamadı"):
            ses.referans()


if __name__ == "__main__":
    unittest.main()
