"""Yüklenemeyen bölümün sessizce kaybolmadığını denetler (ağ/anahtar gerekmez)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import yukle  # noqa: E402
import yuklenemeyen  # noqa: E402

R, D = "2026-12-31-rakam", "2026-12-31-dunya"


class Yuklenemeyen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.kok, self.hedef = Path(t.name), Path(t.name) / "kurtarma"
        for ad in (R, D):
            k = self.kok / "videolar" / ad
            k.mkdir(parents=True)
            (k / "video.mp4").write_bytes(ad.encode())
            (k / "meta.json").write_text('{"baslik": "Deneme"}', encoding="utf-8")
        for ad, yol in (("VIDEOLAR", "videolar"), ("KAYIT", "yuklenenler.json"), ("SONUC", "sonuc.json")):
            y = mock.patch.object(yukle, ad, self.kok / yol)
            y.start()
            self.addCleanup(y.stop)

    def test_hepsi_yuklendiyse_sorun_yok(self):
        self.assertEqual(yuklenemeyen.topla({R: {}, D: {}}, {"hata": []}, self.hedef), ([], []))
        self.assertFalse(self.hedef.exists())

    def test_yalniz_yuklenemeyen_kurtarilir_ve_nedeni_yazilir(self):
        adlar, satir = yuklenemeyen.topla({R: {}}, {"hata": [{"video": D, "neden": ["HttpError: quotaExceeded"]}]}, self.hedef)
        self.assertEqual(adlar, [D])
        self.assertIn("quotaExceeded", satir[0])
        self.assertEqual((self.hedef / D / "video.mp4").read_bytes(), D.encode())
        self.assertTrue((self.hedef / D / "meta.json").exists())
        self.assertFalse((self.hedef / R).exists())

    def test_kota_kesilince_denenmeyen_video_da_sayilir(self):
        adlar, satir = yuklenemeyen.topla({}, {"hata": [{"video": D, "neden": ["quotaExceeded"]}]}, self.hedef)
        self.assertEqual((sorted(adlar), len(satir)), (sorted([R, D]), 2))

    def test_sinira_takilan_ve_hic_calismayan_yukleme(self):
        self.assertIn("sınırı", yuklenemeyen.topla({R: {}}, {"hata": [], "sirada": [D]}, self.hedef)[1][0])
        self.assertIn("çalışmadı", yuklenemeyen.topla({R: {}}, None, self.hedef)[1][0])

    def test_genel_hata_video_kalmasa_da_gorunur(self):
        adlar, satir = yuklenemeyen.topla({R: {}, D: {}}, {"hata": [{"video": None, "neden": ["RuntimeError: yanlış kanal"]}]}, self.hedef)
        self.assertEqual(adlar, [])
        self.assertIn("yanlış kanal", satir[0])

    def test_is_akisina_sonuc_bildirilir(self):
        yukle.SONUC.write_text(json.dumps({"hata": [{"video": D, "neden": ["x"]}]}), encoding="utf-8")
        yukle.KAYIT.write_text(json.dumps({R: {}}), encoding="utf-8")
        cikti, ozet = self.kok / "cikti", self.kok / "ozet"
        with mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(cikti), "GITHUB_STEP_SUMMARY": str(ozet)}), mock.patch.object(sys, "argv", ["x", str(self.hedef)]), mock.patch("builtins.print"):
            self.assertEqual(yuklenemeyen.main(), 0)
        self.assertEqual(cikti.read_text(), "sorun=true\nkurtarilan=1\n")
        self.assertIn("gunluk/2026-12-31/dunya.json", ozet.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
