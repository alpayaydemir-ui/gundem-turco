import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import x_paylasim as x  # noqa: E402

SIMDI = datetime(2026, 12, 27, 20, 41, tzinfo=x.TR)
V = {"video_id": "abc", "url": "https://youtube.com/shorts/abc", "gizlilik": "private", "zaman": "2026-12-27 15:28"}


class XPaylasim(unittest.TestCase):
    def metin(self, **k):
        return x.html(*x.secim({"2026-12-27-rakam": {**V, **k}}, SIMDI))

    def test_gizli_videoya_x_linki_verilmez(self):
        m = self.metin()
        self.assertNotIn("x.com", m)
        self.assertIn("studio.youtube.com/video/abc/edit", m)
        self.assertIn("Neden gizli: elle gizlendi", m)

    def test_acilan_video_24_saat_listelenir(self):
        m = self.metin(gizlilik="public", acilis="2026-12-27T19:30:00+03:00")
        self.assertIn("x.com/intent/post?text=", m)
        self.assertNotIn("studio", m)
        self.assertEqual(self.metin(gizlilik="public", acilis="2026-12-26T19:30:00+03:00"), "")
        self.assertEqual(self.metin(gizlilik="unlisted"), "")
        self.assertEqual(self.metin(yayin_zamani="2026-12-28T10:00:00Z"), "")       # planlı, daha yayında değil
        self.assertIn("x.com", self.metin(yayin_zamani="2026-12-27T10:00:00Z"))

    def test_gonderi_siniri(self):
        for b in ({"baslik": "a" * 90, "etiketler": ["merkez bankası", "döviz"]}, {"baslik": "a" * 270}):
            m = x.gonderi(b, V["url"])
            self.assertLessEqual(len(m) - len(V["url"]) + 23, 280)
            self.assertTrue(m.endswith(V["url"]))
        self.assertIn("#Merkezbankası #Döviz #GündemTurco", x.gonderi({"baslik": "Kur", "etiketler": ["merkez bankası", "döviz", "faiz"]}, "u"))
        m = self.metin(gizlilik="public", acilis="2026-12-27T19:30:00+03:00")
        self.assertIn(V["url"], parse_qs(urlparse(m.split('href="')[1].split('"')[0]).query)["text"][0])

    def test_tazele_elle_acilani_isler(self):
        yt = mock.Mock()
        yt.videos().list().execute.return_value = {"items": [{"id": "abc", "status": {"privacyStatus": "public"}}]}
        k = {"a": dict(V), "eski": {**V, "video_id": "e", "zaman": "2026-10-01 10:00"}}
        self.assertEqual(x.tazele(yt, k, SIMDI), ["a"])
        self.assertEqual((k["a"]["gizlilik"], k["a"]["acilis"]), ("public", "2026-12-27T20:41:00+03:00"))
        self.assertEqual(x.tazele(yt, k, SIMDI + timedelta(hours=3)), [])
        self.assertEqual(k["eski"]["gizlilik"], "private")


if __name__ == "__main__":
    unittest.main()
