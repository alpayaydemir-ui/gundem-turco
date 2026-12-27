"""Toplayıcı, süzgeç, okunuş ve denetim testleri (ağ yok, yalnız standart kitaplık)."""
import copy
import re
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import denetle  # noqa: E402
import okunus  # noqa: E402
import suzgec  # noqa: E402
import topla  # noqa: E402


class Suzgec(unittest.TestCase):
    def test_renkler(self):
        for renk, metinler in {
            "kirmizi": ["Yaşasın PKK", "Bu hisse için hedef fiyat 100 lira", "Fırsatı kaçırma, hemen al", "İDDAA kuponu", "Suicide rates", "Canlı bahis sitesi", "Dosyaya yayın yasağı getirildi",
                        "Kazada 15 yaşındaki Ali yaralandı", "9 yaşındaki küçük Ayşe kayboldu"],
            "sari": ["Erdoğan konuştu", "Seçim takvimi açıklandı", "CHP'den açıklama", "Eski başkan hakkında SORUŞTURMA başlatıldı", "Şike davası sürüyor", "ÖLÜ sayısı arttı", "İzmir'de yangın", "In Turkey, insults are no laughing matter", "Terör saldırısı",
                     "Transfer olacağı iddia edildi", "IŞIKLI yolda kaza", "PKK açıklama yaptı", "15 yaşındaki çocuk yaralandı"],
            "yesil": ["Türkiye altın üretiminde 40 tona yaklaşabilir", "Fenerbahçe kazandı, olumlu hava oluştu", "Istanbul tourism courtesy record", "Kazandı, kazanç arttı", "Selçuk'ta kazı",
                      "Merkez Bankası faizi sabit tuttu", "Ordu'da fındık", "Bakan Şimşek asgari ücreti açıkladı", "Turizm Bakanlığı verisi: 60 milyon ziyaretçi", "Milletlerarası seçimli olmayan kurul"[:15]],
        }.items():
            for m in metinler:
                with self.subTest(m):
                    self.assertEqual(suzgec.siniflandir(m)[0], renk, suzgec.siniflandir(m))

    def test_kosullu_konu_haber_olur_suclama_olmaz(self):
        k = lambda m, resmi=False: suzgec.kosullar(m, m, resmi)      # noqa: E731
        self.assertEqual(k("Savcılığın duyurdu: şirket hakkında soruşturma açıldı."), [])
        self.assertEqual(k("İzmir'de yangın söndürüldü."), [])
        self.assertIn("suçlu ilan eden", k("Savcılık duyurdu: hırsız başkan tutuklandı.")[0])
        self.assertEqual(k("Mahkeme açıkladı: kesin karar olmadan kimse suçlu sayılmaz."), [])
        self.assertIn("kime ait", k("Başkan tutuklandı.")[0])
        self.assertEqual(k("Cumhurbaşkanı Erdoğan yeni desteği açıkladı."), [])
        self.assertIn("taraf tutan", k("CHP'nin skandal kararı duyurdu.")[0])
        self.assertIn("resmî kaynak", k("Terör saldırısı, bakanlık duyurdu.")[0])
        self.assertEqual(k("Terör saldırısı, bakanlık duyurdu.", True), [])
        self.assertEqual(suzgec.notlar("Dava sürüyor"), ["Kesinleşmiş mahkeme kararı olmadan kimse suçlu sayılmaz."])


RSS = """<rss><channel><item><title><![CDATA[Türkiye&#39;nin <b>ihracatı</b> arttı]]></title><link>https://a.b/1</link><description>Özet</description>
<pubDate>Sun, 27 Dec 2026 09:00:00 GMT</pubDate></item><item><title>Tarihsiz</title><link>https://a.b/2</link></item></channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>X</title><link href="https://a.b/3"/><updated>2026-12-27T09:00:00Z</updated></entry></feed>"""
SATIR = "".join(f"<tr><td>{i}.TAKIM{'ABCDEFGHIJKLMNOPQR'[i - 1]} A.Ş.</td><td>16</td><td>5</td><td>1</td><td>10</td><td>20</td><td>25</td><td>-5</td><td>16</td></tr>" for i in range(1, 19))
TFF = ("<html>15.01.2027 20:00 GAZİANTEP FUTBOL KULÜBÜ A.Ş. - GALATASARAY A.Ş. Detaylar 18.12.2026 20:00 AMED SPORTİF FAALİYETLER 3 - 0 ÇAYKUR RİZESPOR A.Ş. Detaylar "
       f"Puan Cetveli Genel İç Saha 1. Devre 1 2 3 4 5 6 7 8 9 2. Devre 18 19 20 21 22 23 24 25 26 <table>{SATIR}</table> 1.TAKIMB A.Ş. 8 5 1 2 20 25 -5 16 </html>")


class Topla(unittest.TestCase):
    def test_akis(self):
        a, b = topla.akis_oku(RSS)
        self.assertEqual((a["baslik"], a["url"], b["zaman"]), ("Türkiye'nin ihracatı arttı", "https://a.b/1", None))
        self.assertEqual(topla.akis_oku(ATOM)[0]["url"], "https://a.b/3")

    def test_adaylar_tarih_ulke_ve_risk_eler(self):
        simdi = datetime(2026, 12, 27, 18, tzinfo=topla.TR)
        o = lambda b, saat=1: {"baslik": b, "ozet": "", "url": "https://a.b", "zaman": simdi - timedelta(hours=saat)}      # noqa: E731
        ulke = topla.ayar()["ulke_kalibi"]
        iyi, elenen = topla.adaylar([o("Turkey exports rise"), o("Turkey exports rise", 80), o("No turkey dinner"), o("Turkey suicide rate"), {**o("Turkey x"), "zaman": None}], simdi, 2, ulke)
        self.assertEqual(([x["baslik"] for x in iyi], elenen), (["Turkey exports rise"], 1))
        iyi, _ = topla.adaylar([o("Altın üretimi"), o("Asgari ücret ve emekli maaşı"), o("Cumhurbaşkanı asgari ücreti açıkladı")], simdi, 2, None, topla.ayar()["ilgi"])
        self.assertEqual([(x["ilgi"], x.get("dikkat")) for x in iyi], [(1, None), (3, None), (1, ["siyaset"])])

    def test_ayar_dosyalari(self):
        for yol in (topla.KOK / "ulkeler").glob("*.json"):
            u = topla.ayar(yol.stem)
            self.assertEqual(set(u["akis"]), set(u["gun"]))
            re.compile(u["ulke_kalibi"]), re.compile(u["ilgi"])

    def test_kur(self):
        x = '<T><Currency Kod="USD"><ForexSelling>51.5492</ForexSelling></Currency><Currency Kod="EUR"><ForexSelling/></Currency></T>'
        self.assertEqual(topla.kur_oku(x), {"usd": 51.5492})

    def test_gazete(self):
        h = '<a href="https://www.resmigazete.gov.tr/eskiler/2026/12/20261226-1.pdf">–– İzmir İlinde <b>Karar</b> (12170)</a><a href="https://www.resmigazete.gov.tr/eskiler/2026/12/20261226.pdf">PDF olarak görüntüle</a>'
        self.assertEqual(topla.gazete_oku(h.encode()), [{"baslik": "İzmir İlinde Karar (12170)", "url": "https://www.resmigazete.gov.tr/eskiler/2026/12/20261226-1.pdf"}])

    def test_tff(self):
        mac, puan = topla.tff_oku(TFF.encode("windows-1254"))
        self.assertEqual(mac[0], {"gun": "2027-01-15", "saat": "20:00", "ev": "Gaziantep FK", "dep": "Galatasaray", "skor": None})
        self.assertEqual((mac[1]["ev"], mac[1]["skor"], mac[1]["dep"]), ("Amedspor", [3, 0], "Rizespor"))
        self.assertEqual((len(puan), puan[0]), (18, {"sira": 1, "takim": "Takıma", "o": 16, "g": 5, "b": 1, "m": 10, "ag": 20, "yg": 25, "av": -5, "p": 16}))


class Okunus(unittest.TestCase):
    def test_metin(self):
        for a, b in {"Dolar 51,55 TL": "Dolar elli bir virgül elli beş lira", "%0,08": "yüzde sıfır virgül sıfır sekiz", "1.234,05": "bin iki yüz otuz dört virgül sıfır beş",
                     "2026'da 16. hafta 3-0 bitti": "iki bin yirmi altıda on altıncı hafta üç sıfır bitti", "5,61 trilyon": "beş virgül altmış bir trilyon", "1.000.000": "bir milyon",
                     "40 kaldı. 2 oldu": "kırk kaldı. iki oldu",
                     "MHP Genel Başkanı, CHP'nin TBMM'deki sözü": "Mehepe Genel Başkanı, Cehepenin Tebememedeki sözü", "AK Parti ve İYİ Parti": "Ak Parti ve İyi Parti", "YSK, NATO": "Yeseka, NATO"}.items():
            self.assertEqual(okunus.oku(a), b)

    def test_sira(self):
        self.assertEqual([okunus.sirali(i) for i in (1, 3, 4, 6, 9, 10, 40, 60, 80, 90, 100, 1000)],
                         ["birinci", "üçüncü", "dördüncü", "altıncı", "dokuzuncu", "onuncu", "kırkıncı", "altmışıncı", "sekseninci", "doksanıncı", "yüzüncü", "bininci"])


VERI = {"kur": {"usd": {"son": 51.55, "yillik": 20.32, "seri": [["2026-12-25", 51.5492]]}}, "lig": {"hafta": 16, "puan": [{"takim": "A", "p": 39}, {"takim": "B", "p": 35}]}}
DOLGU = " ".join(["Bu cümle anlatımın uzunluğunu sınırlar içinde tutmak için buraya eklendi."] * 5)
BOLUM = {"dizi": "rakam", "baslik": "Dolar yılı nasıl kapatıyor?", "ozet": "Kısa özet.", "etiketler": ["ekonomi"], "sahneler": [
    {"tip": "kapak", "baslik": "Dolar yılı nasıl kapatıyor?", "soz": "Dolar bir yılda %20,32 arttı."}, {"tip": "sayi", "etiket": "Dolar", "deger": "51,55", "soz": "Son kur 51,55 lira."},
    {"tip": "grafik", "seri": "usd", "soz": DOLGU}, {"tip": "baglam", "baslik": "Ne demek?", "metin": "İthal ürünler pahalanır.", "soz": "Bu, ithal ürünlerin maliyetini etkiler."}],
    "kaynaklar": [{"ad": "Merkez Bankası", "url": "https://www.tcmb.gov.tr/kurlar/today.xml", "tarih": "2026-12-25", "baslik": "Gösterge kurlar", "kanit": "Dolar satış 51,5492"}]}
GUN = date(2026, 12, 27)
SOZ = {"tip": "alinti", "kisi": "Ayşe Yılmaz", "gorev": "A Partisi Genel Başkanı", "parti": "A Partisi", "kaynak": 0, "alinti": "Bu karar rezalettir, sandıkta cevap vereceğiz", "soz": "Yılmaz konuştu."}


class Denetim(unittest.TestCase):
    def hata(self, degis=lambda b: None, veri=VERI):
        b = copy.deepcopy(BOLUM)
        degis(b)
        return " | ".join(denetle.denetle(b, veri, GUN))

    def test_dogru_bolum_gecer(self):
        self.assertEqual(self.hata(), "")

    def test_hatalar_yakalanir(self):
        haber = {"tip": "haber", "kaynak": 0, "baslik": "Altın üretimi artıyor", "soz": "Reuters yazdı."}
        yabanci = {"ad": "Reuters", "url": "https://www.reuters.com/x", "tarih": "2026-12-26", "baslik": "Turkey gold output", "kanit": "40 ton"}
        for ad, degis, beklenen in (
            ("uydurma sayı", lambda b: b["sahneler"][1].update(deger="52,10"), "kaynağı olmayan sayı: 52,1"),
            ("risk", lambda b: b["sahneler"][3].update(metin="Muhalefetin skandal önerisi"), "taraf tutan söz"),
            ("başlıkta risk", lambda b: b.update(baslik="Doları hemen al"), "süzgeç kirmizi"),
            ("suçlama", lambda b: b["sahneler"][3].update(metin="Dolandırıcılık davası: hırsız kim?"), "suçlu ilan eden"),
            ("taklit resmî alan adı", lambda b: b["kaynaklar"][0].update(url="https://www.sahtetff.org/x"), "en az iki ayrı kaynak"),
            ("eski arka plan özel kaynaktan", lambda b: b["kaynaklar"].append({**yabanci, "tarih": "2026-01-01", "arka_plan": True}), "günlük (en çok 14)"),
            ("tek özel kaynak", lambda b: b["kaynaklar"][0].update(url="https://www.ntv.com.tr/x"), "en az iki ayrı kaynak"),
            ("eski kaynak", lambda b: b["kaynaklar"][0].update(tarih="2026-11-01"), "günlük (en çok 14)"),
            ("kanıtsız kaynak", lambda b: b["kaynaklar"][0].pop("kanit"), "kanit zorunlu"),
            ("bağlam yok", lambda b: b["sahneler"][3].update(tip="sayi", etiket="x", deger="51,55"), "'baglam' sahnesi yok"),
            ("kısa anlatım", lambda b: b["sahneler"][2].update(soz="Kısa."), "kelime"),
            ("kaynak adı söylenmiyor", lambda b: b["sahneler"].insert(1, {**haber, "soz": "Bir gazete yazdı."}), "kaynağın adı geçmiyor"),
            ("yabancı değil", lambda b: (b.update(dizi="dunya"), b["sahneler"].insert(1, {**haber, "soz": "Merkez Bankası yazdı."})), "yabancı basın değil"),
            ("kopya", lambda b: b["kaynaklar"].append({**yabanci, "baslik": DOLGU}), "olduğu gibi okunuyor"),
            ("tek parti", lambda b: (b.update(dizi="soz"), b["sahneler"].insert(1, SOZ)), "en az üç ayrı partiden"),
            ("sabit konuk yok", lambda b: (b.update(dizi="soz"), b["sahneler"].insert(1, SOZ)), "konuğu eksik: Ümit Özdağ"),
            ("sahipsiz söz", lambda b: b["sahneler"].insert(1, {**SOZ, "soz": "Bir lider konuştu."}), "sözün sahibi geçmiyor"),
            ("uzun alıntı", lambda b: b["sahneler"].insert(1, {**SOZ, "alinti": "kelime " * 31}), "en çok 30 kelime"),
            ("tırnakta alıntı olmayan söz", lambda b: b["sahneler"][3].update(soz="Bakan “böyle bir şey asla olmaz” dedi."), "bir alıntı sahnesinde yok"),
            ("taraf tutan cümlemiz", lambda b: (b["sahneler"].insert(1, SOZ), b["sahneler"][4].update(metin="CHP'nin skandal kararı")), "taraf tutan söz"),
            ("alıntıda hakaret", lambda b: b["sahneler"].insert(1, {**SOZ, "alinti": "Bu şerefsiz karar"}), "süzgeç kirmizi"),
            ("bilinmeyen konu", lambda b: b["sahneler"].insert(1, {**SOZ, "konu": "uzay"}), "konu şunlardan biri"),
            ("uydurma çarpıcı söz", lambda b: b["sahneler"].insert(1, {**SOZ, "carpici": "hiç söylemedi"}), "çarpıcı söz alıntının içinde geçmiyor"),
            ("fotoğrafı olmayan kişi", lambda b: b["sahneler"].insert(1, {**haber, "kisi": "Ali Veli"}), "fotoğraf kütüphanesinde yok"),
            ("haberde geçmeyen kişi", lambda b: b["sahneler"].insert(1, {**haber, "kisi": "Özgür Özel"}), "kişi haberde geçmiyor"),
            ("yargı haberinde fotoğraf", lambda b: b["sahneler"].insert(1, {**haber, "kisi": "Özgür Özel", "soz": "Reuters'a göre Özel hakkında dava açıldı."}), "haberine kişi fotoğrafı konmaz"),
            ("bilinmeyen tip", lambda b: b["sahneler"][1].update(tip="film"), "bilinmeyen tip"),
            ("bilinmeyen dizi", lambda b: b.update(dizi="siyaset"), "dizi şunlardan biri"),
        ):
            with self.subTest(ad):
                self.assertIn(beklenen, self.hata(degis))

    def test_sabit_konugun_yeni_sozu_yoksa_nedeni_yazilir(self):
        self.assertNotIn("konuğu eksik", self.hata(lambda b: b.update(dizi="soz", konuk_yok={"Ümit Özdağ": "son 14 günde sözü yok"})))
        self.assertIn("konuğu eksik", self.hata(lambda b: b.update(dizi="soz", konuk_yok={"Ümit Özdağ": ""})))

    def test_lider_sert_konusabilir(self):
        self.assertEqual(self.hata(lambda b: b["sahneler"].insert(1, {**SOZ, "soz": f"Yılmaz şöyle dedi: “{SOZ['alinti']}”"})), "")

    def test_veri_yoksa_grafik_gecmez(self):
        self.assertIn("serisi yok", self.hata(veri=None))


if __name__ == "__main__":
    unittest.main()
