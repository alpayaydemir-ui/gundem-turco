"""yukle.py'nin zaman, gövde ve başlık mantığı (ağ/anahtar gerekmez)."""
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import yukle  # noqa: E402

SIMDI = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)   # 12:00 TR


def meta(**ek):
    return {"baslik": "Deneme", "aciklama": "Açıklama", **ek}


class YayinPlani(unittest.TestCase):
    def test_bos_ise_hemen(self):
        self.assertIsNone(yukle.yayin_plani(meta(yayin_zamani=None), SIMDI))

    def test_gelecek_tr_saati_utcye_cevrilir(self):
        plan = yukle.yayin_plani(meta(yayin_zamani="2026-11-20T19:00:00+03:00"), SIMDI)
        self.assertEqual(plan, datetime(2026, 11, 20, 16, 0, tzinfo=timezone.utc))

    def test_saat_dilimi_yoksa_tr_sayilir(self):
        plan = yukle.yayin_plani(meta(yayin_zamani="2026-11-20T19:00:00"), SIMDI)
        self.assertEqual(plan.hour, 16)

    def test_gecmis_ya_da_cok_yakin_ise_hemen(self):
        self.assertIsNone(yukle.yayin_plani(meta(yayin_zamani="2026-11-20T11:00:00+03:00"), SIMDI))
        self.assertIsNone(yukle.yayin_plani(meta(yayin_zamani="2026-11-20T12:10:00+03:00"), SIMDI))

    def test_public_degilse_zamanlanmaz(self):
        self.assertIsNone(yukle.yayin_plani(meta(yayin_zamani="2026-11-21T19:00:00+03:00", gizlilik="unlisted"), SIMDI))

    def test_bozuk_bicim_hata_verir(self):
        with self.assertRaises(ValueError):
            yukle.yayin_plani(meta(yayin_zamani="yarın akşam"), SIMDI)


class YayinSaati(unittest.TestCase):
    def saat(self, kayit, simdi=SIMDI, **k):
        p = yukle.yayin_plani(meta(yayin_zamani="sira", **k), simdi, kayit)
        return p and p.strftime("%d %H:%M")

    def test_siradaki_bos_saat(self):
        self.assertEqual(self.saat({}), "20 11:30")                                         # 12:00 TR → 14:30 TR
        self.assertEqual(self.saat({"a": {"yayin_zamani": "2026-11-20T11:30:00Z"}}), "20 14:30")      # 14:30 dolu → 17:30 TR
        self.assertEqual(self.saat({}, datetime(2026, 11, 20, 11, 20, tzinfo=timezone.utc)), "20 14:30")      # 14:20 TR: 14:30'a yetişmez
        self.assertEqual(self.saat({}, datetime(2026, 11, 20, 18, 0, tzinfo=timezone.utc)), "21 05:30")      # 21:00 TR → ertesi gün 08:30
        self.assertIsNone(self.saat({}, gizlilik="private"))                              # onay bekleyen video zamanlanmaz

    def test_arka_arkaya_uc_saat(self):
        kayit, cikti = {}, []
        for i in range(6):
            p = yukle.siradaki_saat(kayit, datetime(2026, 11, 20, 4, 0, tzinfo=timezone.utc))
            kayit[i] = {"yayin_zamani": p.strftime("%Y-%m-%dT%H:%M:%SZ")}
            cikti.append(p.strftime("%d %H:%M"))
        self.assertEqual(cikti, ["20 05:30", "20 08:30", "20 11:30", "20 14:30", "20 17:30", "21 05:30"])


class ParcaliVideo(unittest.TestCase):
    def test_parcalar_sirayla_birlesir_ve_depoya_yazilmaz(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(yukle, "VIDEOLAR", Path(d)):
            k = Path(d) / "170-uzun"; k.mkdir(); (k / "meta.json").write_text('{"baslik": "Deneme"}', encoding="utf-8")
            self.assertEqual(yukle.bekleyenler({}), [])
            for ek, icerik in (("ab", b"iki"), ("aa", b"bir")):
                (k / f"video.mp4.part-{ek}").write_bytes(icerik)
            [(ad, video, _)] = yukle.bekleyenler({})
            self.assertEqual((ad, video.read_bytes()), ("170-uzun", b"biriki"))
            self.assertFalse((k / "video.mp4").exists())
            (k / "video.mp4").write_bytes(b"tek")
            self.assertEqual(yukle.bekleyenler({})[0][1].read_bytes(), b"tek")


class Govde(unittest.TestCase):
    def test_planli_video_gizli_ve_publishAt_ile(self):
        plan = yukle.yayin_plani(meta(yayin_zamani="2026-11-20T19:00:00+03:00"), SIMDI)
        d = yukle.govde(meta(), plan)["status"]
        self.assertEqual(d["privacyStatus"], "private")
        self.assertEqual(d["publishAt"], "2026-11-20T16:00:00Z")

    def test_plansiz_video_meta_gizliligiyle(self):
        d = yukle.govde(meta(gizlilik="unlisted"))["status"]
        self.assertEqual(d["privacyStatus"], "unlisted")
        self.assertNotIn("publishAt", d)


class Yorum(unittest.TestCase):
    def test_yayindan_once_yazilmaz_sonra_yazilir(self):
        k = {"bekleyen_yorum": "selam", "yayin_zamani": "2026-11-20T16:00:00Z"}
        self.assertFalse(yukle.yorum_zamani_geldi(k, SIMDI))
        self.assertTrue(yukle.yorum_zamani_geldi(k, datetime(2026, 11, 20, 16, 1, tzinfo=timezone.utc)))
        self.assertFalse(yukle.yorum_zamani_geldi({"yayin_zamani": "2026-11-20T16:00:00Z"}, SIMDI))


class EskiyiGizle(unittest.TestCase):
    def test_eski_liste_disi_olur(self):
        cagri = {}
        class Ist:
            def execute(self): return {}
        class Vid:
            def update(self, part, body): cagri.update(body); return Ist()
        class YT:
            def videos(self): return Vid()
        kayit = {"035-x": {"video_id": "abc", "gizlilik": "public"}}
        yukle.eskiyi_gizle(YT(), kayit, "035-x")
        self.assertEqual(cagri["id"], "abc")
        self.assertEqual(cagri["status"]["privacyStatus"], "unlisted")
        self.assertEqual(kayit["035-x"]["gizlilik"], "unlisted")
        with self.assertRaises(RuntimeError):
            yukle.eskiyi_gizle(YT(), kayit, "yok")


class GizlilikUygula(unittest.TestCase):
    def test_liste_disi_ve_plan(self):
        import tempfile, json
        cagri = []
        class Ist:
            def execute(self): return {}
        class Vid:
            def update(self, part, body): cagri.append(body); return Ist()
        class YT:
            def videos(self): return Vid()
        with tempfile.TemporaryDirectory() as d:
            eski = (yukle.GIZLILIK_IS, yukle.KAYIT)
            yukle.GIZLILIK_IS, yukle.KAYIT = Path(d) / "g.json", Path(d) / "k.json"
            try:
                yukle.GIZLILIK_IS.write_text(json.dumps({"a": "unlisted", "b": "2099-01-01T13:00:00+03:00", "yok": "public"}))
                kayit = {"a": {"video_id": "A"}, "b": {"video_id": "B"}}
                sonuc = {"hata": []}
                yukle.gizlilik_uygula(YT(), kayit, sonuc)
                self.assertEqual(cagri[0]["status"]["privacyStatus"], "unlisted")
                self.assertEqual(cagri[1]["status"]["publishAt"], "2099-01-01T10:00:00Z")
                self.assertTrue(all(c["status"][a] for c in cagri for a in ("containsSyntheticMedia", "embeddable", "publicStatsViewable", "license")))       # öteki ayarlar sıfırlanmaz
                self.assertEqual(kayit["b"]["gizlilik"], "private")
                self.assertEqual(json.loads(yukle.GIZLILIK_IS.read_text()), {"yok": "public"})   # başarısız satır kalır
                self.assertEqual(len(sonuc["hata"]), 1)
            finally:
                yukle.GIZLILIK_IS, yukle.KAYIT = eski


class ListeEsitle(unittest.TestCase):
    def test_yalniz_kendi_videomuz_tasinir(self):
        kayit = {"a": {"video_id": "A"}, "b": {"video_id": "B"}, "c": {"video_id": "C"}, "silindi": {"silinen_id": "S"}}
        hedef = {"a": "Yeni", "b": "Eski", "c": "Yeni", "silindi": "Yeni"}
        icerik = {"Eski": {"A": "1", "B": "2", "YABANCI": "3"}, "Yeni": {"C": "4"}}
        ekle, cikar = yukle.tasinacaklar(kayit, hedef, icerik)
        self.assertEqual(ekle, [("a", "A", "Yeni")])
        self.assertEqual(cikar, [("a", "1", "Eski", "Yeni")])


class VideoSil(unittest.TestCase):
    def test_yalniz_yayinda_olmayan_silinir(self):
        silinen = []
        durum = {"A": {"privacyStatus": "unlisted"}, "B": {"privacyStatus": "public"},
                 "C": {"privacyStatus": "private", "publishAt": "2099-01-01T10:00:00Z"}}
        class Ist:
            def __init__(self, y): self.y = y
            def execute(self): return self.y
        class Vid:
            def list(self, part, id): return Ist({"items": [{"status": durum[id]}] if id in durum else []})
            def delete(self, id): silinen.append(id); return Ist({})
        class YT:
            def videos(self): return Vid()
        k = {"video_id": "A", "url": "u", "gizlilik": "unlisted"}
        yukle.video_sil(YT(), k)
        self.assertEqual(k, {"silinen_id": "A", "gizlilik": "silindi"})
        for v in "BC":
            with self.assertRaises(RuntimeError):
                yukle.video_sil(YT(), {"video_id": v})
        yukle.video_sil(YT(), {"video_id": "zaten-yok"})
        self.assertEqual(silinen, ["A"])


class BaslikVeDenetim(unittest.TestCase):
    def test_short_basligina_shorts_eklenir_videodan_silinir(self):
        self.assertEqual(yukle.baslik_aciklama(meta())[0], "Deneme #shorts")
        b, a = yukle.baslik_aciklama(meta(tur="video", baslik="Uzun #shorts", aciklama="x #Shorts y"))
        self.assertEqual((b, a), ("Uzun", "x y"))

    def test_denetle(self):
        self.assertEqual(yukle.denetle(meta()), [])
        self.assertTrue(yukle.denetle(meta(baslik="")))
        self.assertTrue(yukle.denetle(meta(baslik="a<b")))
        self.assertTrue(yukle.denetle(meta(baslik="x" * 95)))          # #shorts eklenince 100'ü aşar
        self.assertTrue(yukle.denetle(meta(gizlilik="gizli")))


class KanalKilidi(unittest.TestCase):
    def yt(self, *kanallar):
        class Ist:
            def execute(self): return {"items": [{"id": i, "snippet": {"title": a}} for i, a in kanallar]}
        class Kanal:
            def list(self, part, mine): return Ist()
        class YT:
            def channels(self): return Kanal()
        return YT()

    def test_yalniz_gundem_turco_gecer(self):
        dogru = self.yt((yukle.KANAL_ID, "Gundem Turco"))
        self.assertIs(yukle.kanali_dogrula(dogru), dogru)
        with self.assertRaisesRegex(RuntimeError, "yanlış kanal: KeyfiZar"):
            yukle.kanali_dogrula(self.yt(("UCbaska", "KeyfiZar")))
        with self.assertRaisesRegex(RuntimeError, "kanal yok"):
            yukle.kanali_dogrula(self.yt())


class VerilenIzinler(unittest.TestCase):
    def test_yalniz_izin_adlari_doner(self):
        import io
        from unittest import mock
        yanit = io.BytesIO(b'{"access_token": "GIZLI", "scope": "https://www.googleapis.com/auth/youtube.upload '
                           b'https://www.googleapis.com/auth/yt-analytics.readonly"}')
        ortam = {"YT_REFRESH_TOKEN": "a", "YT_CLIENT_ID": "b", "YT_CLIENT_SECRET": "c"}
        with mock.patch.dict("os.environ", ortam), mock.patch("urllib.request.urlopen", return_value=yanit):
            self.assertEqual(yukle.verilen_izinler(), ["youtube.upload", "yt-analytics.readonly"])


if __name__ == "__main__":
    unittest.main()
