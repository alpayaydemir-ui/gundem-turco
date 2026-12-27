"""Kanal denetimi, tekrar silme ve kayıt gönderme (ağ/anahtar gerekmez)."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import kanal_denetimi as kd  # noqa: E402
import kaydi_gonder as kg  # noqa: E402
import yukle  # noqa: E402

Z = "2027-04-23T07:00:00Z"


def v(i, baslik="23 Nisan #shorts", yayin=Z, durum="private", izlenme=0):
    return {"id": i, "baslik": baslik, "durum": durum, "yayin": yayin, "sure": "PT42S", "izlenme": izlenme, "yuklendi": ""}


KAYIT = {"179-nisan": {"video_id": "ASIL", "yayin_zamani": Z, "gizlilik": "private"}, "094-eski": {"silinen_id": "ESKI", "gizlilik": "silindi"}}


class Karsilastir(unittest.TestCase):
    def test_tekrar_plan_ve_liste(self):
        kanal = [v("IKIZ"), v("ASIL"), v("ESKI", "Eski", None), v("BASKA", "23 Nisan #shorts", "2028-04-23T07:00:00Z")]
        b = kd.karsilastir(kanal, {"Yanlış": ["ASIL", "ASIL", "IKIZ"], "Doğru": []}, KAYIT, {"179-nisan": {"oynatma_listesi": "Doğru"}})
        self.assertEqual([(t["id"], t["kalan"]) for t in b["tekrar"]], [("IKIZ", "ASIL")])
        self.assertEqual([t["id"] for t in b["silinmemis"]], ["ESKI"])
        self.assertEqual([t["id"] for t in b["kayitsiz"]], ["BASKA"])
        self.assertEqual(b["liste"], [{"klasor": "179-nisan", "id": "ASIL", "olmali": "Doğru", "nerede": ["Yanlış"]}])
        self.assertEqual(b["listede_cift"], [{"liste": "Yanlış", "id": "ASIL", "kez": 2}])
        self.assertEqual((b["plan"], b["kanalda_yok"]), ([], []))

    def test_plan_farki_ve_kayip_video(self):
        b = kd.karsilastir([v("ASIL", yayin=None)], {}, {**KAYIT, "x": {"video_id": "YOK"}}, {})
        self.assertEqual((b["plan"][0]["kanal"], b["plan"][0]["kayit"]), ("private", Z))
        self.assertEqual(b["kanalda_yok"], [{"klasor": "x", "id": "YOK"}])


class TekrarSil(unittest.TestCase):
    def test_yalniz_dogrulanan_tekrar_silinir(self):
        silinen = []

        class YT:
            def videos(self):
                return self

            def delete(self, id):
                return mock.Mock(execute=lambda: silinen.append(id))
        kanal = [v("IKIZ"), v("ASIL"), v("ACIK", durum="public"), v("IZLENDI", izlenme=5), v("BASKA", "Başka video")]
        with mock.patch.object(yukle, "kanal_videolari", return_value=kanal), contextlib.redirect_stdout(io.StringIO()):
            hata = kd.tekrar_sil(YT(), ["IKIZ", "ASIL", "ACIK", "IZLENDI", "BASKA", "UYDURMA"], KAYIT)
        self.assertEqual((silinen, hata), (["IKIZ"], 5))


class KayitsizEs(unittest.TestCase):
    PLAN = datetime(2027, 4, 23, 7, tzinfo=timezone.utc)

    def test_onceki_kosunun_yukledigi_bulunur(self):
        m = {"baslik": "23 Nisan", "aciklama": "a"}
        self.assertEqual(yukle.kayitsiz_es([v("IKIZ")], {}, m, self.PLAN)["id"], "IKIZ")
        self.assertIsNone(yukle.kayitsiz_es([v("ASIL"), v("ESKI")], KAYIT, m, self.PLAN))      # bilinen video engel değil
        self.assertIsNone(yukle.kayitsiz_es([v("B", "Başka")], {}, m, self.PLAN))
        with self.assertRaises(RuntimeError):
            yukle.kayitsiz_es([v("IKIZ", yayin="2028-01-01T07:00:00Z")], {}, m, self.PLAN)


class ListeleriEsitle(unittest.TestCase):
    """Sahte kanal: yanlış listedeki taşınır, silinmiş videonun boş satırı çıkar, bilinmeyen videoya dokunulmaz."""
    def test_tasima_ve_bos_satir_temizligi(self):
        def o(vid, baslik="Video"):
            return {"id": f"oge-{vid}", "snippet": {"title": baslik, "resourceId": {"videoId": vid}}}
        listeler = {"Deyimler": [o("KANDIL"), o("SAHIPSIZ", "Deleted video"), o("YABANCI")], "Özel": [o("ESKI", "Deleted video")]}
        ekle, sil = [], []

        class Kaynak:
            def __init__(self, tur):
                self.tur = tur

            def list(self, **k):
                x = [{"id": a, "snippet": {"title": a}} for a in listeler] if self.tur == "liste" else listeler[k["playlistId"]]
                return mock.Mock(execute=lambda: {"items": x})

            def delete(self, id):
                return mock.Mock(execute=lambda: sil.append(id))
        yt = mock.Mock(playlists=lambda: Kaynak("liste"), playlistItems=lambda: Kaynak("oge"))
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for yol, veri in (("169/meta.json", {"oynatma_listesi": "Özel"}), ("eski_listeler.json", {"ELLE": "Deyimler"})):
                (t / yol).parent.mkdir(exist_ok=True)
                (t / yol).write_text(json.dumps(veri), encoding="utf-8")
            (t / "kayit.json").write_text(json.dumps({"169": {"video_id": "KANDIL"}, "094": {"silinen_id": "ESKI"}}), encoding="utf-8")
            with mock.patch.multiple(yukle, KAYIT=t / "kayit.json", VIDEOLAR=t, SONUC=t / "s.json", youtube_istemcisi=lambda: yt,
                                     listeye_ekle=lambda y, i, ad: ekle.append((i, ad))), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                yukle.listeleri_esitle()
        self.assertEqual(sorted(ekle), [("ELLE", "Deyimler"), ("KANDIL", "Özel")])
        self.assertEqual(sorted(sil), ["oge-ESKI", "oge-KANDIL", "oge-SAHIPSIZ"])


class KaydiGonder(unittest.TestCase):
    def test_araya_giren_gonderime_ragmen_kayit_kaybolmaz(self):
        def g(d, *a):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, check=True, capture_output=True)

        def yaz(d, ad, veri):
            (d / ad).parent.mkdir(parents=True, exist_ok=True)
            (d / ad).write_text(veri if isinstance(veri, str) else json.dumps(veri), encoding="utf-8")
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            g(t, "init", "-q", "--bare", "-b", "main", "uzak")
            g(t, "clone", "-q", "uzak", "a")
            a, b = t / "a", t / "b"
            for ad in ("001", "002"):
                yaz(a, f"videolar/{ad}/video.mp4", "x")
                yaz(a, f"videolar/{ad}/meta.json", "{}")
            yaz(a, "videolar/gizlilik.json", {"000": "sil", "005": "sil"})
            yaz(a, "yuklenenler.json", {"000": {"video_id": "SIFIR"}})
            for k in (("checkout", "-q", "-B", "main"), ("add", "-A"), ("commit", "-qm", "1"), ("push", "-q", "origin", "main")):
                g(a, *k)
            g(t, "clone", "-q", "uzak", "b")
            # iş sürerken main ilerler: 001 kaydı ve video silinmesi başka koşudan, yeni klasör kullanıcıdan
            yaz(b, "yuklenenler.json", {"000": {"video_id": "SIFIR"}, "001": {"video_id": "BIR"}})
            (b / "videolar/001/video.mp4").unlink()
            yaz(b, "videolar/003/video.mp4", "yeni")
            for k in (("add", "-A"), ("commit", "-qm", "2"), ("push", "-q", "origin", "main")):
                g(b, *k)
            yaz(a, "yuklenenler.json", {"000": {"silinen_id": "SIFIR"}, "002": {"video_id": "IKI"}})
            yaz(a, "videolar/gizlilik.json", {"005": "sil"})
            yaz(a, "videolar/004/video.mp4", "kodla üretilen, izlenmiyor")
            once = os.getcwd()
            try:
                os.chdir(a)
                g(a, "config", "user.name", "t")
                g(a, "config", "user.email", "t@t")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(kg.gonder(bekle=lambda s: None), 0)
                    self.assertEqual(kg.gonder(bekle=lambda s: None), 0)      # değişiklik yoksa sessizce biter
            finally:
                os.chdir(once)
            g(b, "pull", "-q", "origin", "main")
            kayit = json.loads((b / "yuklenenler.json").read_text(encoding="utf-8"))
            self.assertEqual({k: list(x.values())[0] for k, x in kayit.items()}, {"000": "SIFIR", "001": "BIR", "002": "IKI"})
            self.assertIn("silinen_id", kayit["000"])
            self.assertEqual(json.loads((b / "videolar/gizlilik.json").read_text(encoding="utf-8")), {"005": "sil"})
            self.assertFalse((b / "videolar/002/video.mp4").exists())
            self.assertTrue((b / "videolar/003/video.mp4").exists())
            self.assertFalse((b / "videolar/004").exists())


if __name__ == "__main__":
    unittest.main()
