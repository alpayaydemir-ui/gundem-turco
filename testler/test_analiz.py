import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import analiz  # noqa: E402


def video(i, durum="public", izl=100, an="2026-12-28T05:30:00Z"):
    return {"id": i, "status": {"privacyStatus": durum}, "snippet": {"publishedAt": an}, "statistics": {"viewCount": str(izl), "likeCount": "2"}}


class Analiz(unittest.TestCase):
    def test_gizli_video_yazilmaz(self):
        yt = mock.Mock()
        yt.videos().list().execute.return_value = {"items": [video("A"), video("G", "private")]}
        yt.channels().list().execute.return_value = {"items": [{"statistics": {"subscriberCount": "7"}}]}
        self.assertEqual(analiz.topla(yt, ["A", "G"]), {"abone": 7, "videolar": {"A": [100, 2, 0, "2026-12-28T05:30:00Z"]}})

    def test_bolum_bilgisi_kayittan_bulunur(self):
        b = analiz.bolumler({"2026-12-27-rakam": {"video_id": "A"}, "2026-12-27-yok": {"video_id": "B"}, "2026-12-27-dunya": {}})
        self.assertEqual((list(b), b["A"]["dizi"]), (["A"], "Rakamla Türkiye"))

    def test_rapor_karsilastirir(self):
        bolum = {f"v{i}": {"baslik": f"Başlık {i}", "dizi": "Rakamla Türkiye" if i < 3 else "Kim Ne Dedi?", "acilis": "soruyla" if i % 2 else "düz cümleyle"} for i in range(6)}
        izl = lambda k: {f"v{i}": [(i + 1) * k, 1, 0, "2026-12-28T05:30:00Z" if i < 3 else "2026-12-28T17:30:00Z"] for i in range(6)}      # noqa: E731
        bir = {"zaman": "2026-12-28T23:00+03:00", "abone": 5, "videolar": izl(10)}
        iki = {"zaman": "2027-01-04T07:41+03:00", "abone": 9, "videolar": {**izl(1000), "bilinmeyen": [9, 9, 9, "2026-12-28T05:30:00Z"]}}
        m = analiz.rapor(bolum, [bir, iki])
        for s in ("Yayında 6 video, toplam 21.000 izlenme; ortanca video 3.500", "Abone: 9 (+4)", "Son 6 günde izlenme: **+20.790**",
                  "28.12 20.30 | Kim Ne Dedi? | 5.940 | 6.000 | 1,7 |", "| 08.30 | 3 | 2.000 | 3.000 |",
                  "Dizi: en iyi **Kim Ne Dedi?** (5.000), en düşük **Rakamla Türkiye** (2.000)."):
            self.assertIn(s, m)
        ilk = analiz.rapor(bolum, [bir])
        self.assertIn("İlk kayıt", ilk)
        self.assertIn("henüz yok", ilk)                                                 # oturmamış video karşılaştırılmaz
        for t in (m, ilk):                                                             # tablo sütunları tutarlı
            blok = [s.count("|") for s in t.split("\n\n")[2].splitlines()]
            self.assertEqual(len(set(blok)), 1, blok)
        self.assertIn("Yayında video yok", analiz.rapor({}, [iki]))

    def test_ayni_gun_kaydi_yenilenir(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("yukle.youtube_istemcisi"), mock.patch.object(analiz, "topla", return_value={"abone": 1, "videolar": {}}):
            analiz.main([], Path(d)); analiz.main([], Path(d))
            self.assertEqual(len((Path(d) / "gecmis.jsonl").read_text(encoding="utf-8").splitlines()), 1)
            self.assertEqual(json.loads((Path(d) / "gecmis.jsonl").read_text(encoding="utf-8"))["abone"], 1)


if __name__ == "__main__":
    unittest.main()
