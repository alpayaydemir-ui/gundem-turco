# Gündem Turco yayın ilkeleri

Kaynaklı, kısa ve taraf tutmayan günlük özet. Hedef izleyici Türkiye'de yaşayan insandır: önce onun cebini, işini, okulunu, sağlığını ve merakını ilgilendiren konu seçilir.

## Diziler
| Dizi | Dosya | Konu |
|---|---|---|
| Rakamla Türkiye | `rakam.json` | kur, maaş, zam, fatura, kira, vergi, fiyat |
| Bugün Ne Karar Alındı? | `karar.json` | Resmî Gazete, Meclis, bakanlık ve mahkeme kararları; siyaset gündemi |
| Kim Ne Dedi? | `soz.json` | parti genel başkanlarının o günkü açıklamaları, kendi sözleriyle |
| Dünya Türkiye'yi Nasıl Yazdı? | `dunya.json` | yabancı basında Türkiye |
| Skor Masası | `skor.json` | puan durumu, sonuçlar, sıradaki maçlar |

## Haber özgürlüğü ve sınırı
Zor konu atlanmaz, doğru anlatılır. Yargı, afet, savaş, siyaset, inanç ve göç haber olur; koşulları şunlardır:
- En az iki ayrı kaynak ya da bir resmî kaynak. Terör haberinde resmî kaynak zorunludur.
- Bilginin kime ait olduğu söylenir ("…'a göre", "bakanlık duyurdu").
- Kesinleşmiş karar yoksa kimse suçlu ilan edilmez; varsa kendi açıklaması da verilir.
- İktidar ve muhalefet aynı ölçüyle verilir; sıfat, alay ve yorum yoktur.
- Parti liderlerinin sözü tırnak içinde, değiştirilmeden, yeri ve tarihiyle verilir. Her videoda en az üç parti bulunur, Zafer Partisi Genel Başkanı Ümit Özdağ her sayıda yer alır (yayıncı kararı); hafta içinde Meclis'teki partilere dengeli yer ayrılır. Unvan ve parti adı o günkü haberden alınır. Söz, kaynak sayfada kelimesi kelimesine bulunmazsa video üretilmez. Lider sesi ya da görüntüsü taklit edilmez.
- Afette kesinleşmemiş can kaybı sayısı verilmez; ölen ve yaralananın adı yazılmaz.

Yayınlanmaz: terör örgütü övgüsü ya da açıklaması, 18 yaşından küçüklerin ve cinsel suç mağdurlarının kimliği, intihar, hakaret, özel hayat, bahis, "al/sat" önerisi, yayın yasağı olan konu.

## Kaynak kullanımı
- Haber kendi cümlemizle özetlenir; ekranda kaynağın adı ve tarihi, açıklamada bağlantısı durur. Başlık olduğu gibi okunmaz.
- Köşe yazısında yazarın adı da verilir.
- Ajans fotoğrafı, video ve maç görüntüsü kullanılmaz; grafikler kodla çizilir. Tek istisna liderlerin `varliklar/portre/` içindeki arşiv fotoğraflarıdır: Wikimedia Commons'tan, ticari kullanıma ve kırpmaya açık lisanslı; "Arşiv", çeken ve yıl ekranda, künye açıklamada.
- Fotoğraf yalnız kırpılır ve çerçevelenir; yüz, ifade, giysi değiştirilmez. Her lidere aynı boy, aynı süre; renkler sıraya göredir, parti rengi ve amblemi kullanılmaz. Yargı ve terör haberine kişi fotoğrafı konmaz.
- Her videoda özgün bir bağlam bölümü vardır: "Neden önemli?"
- Ses yapay zekâdır ve bu hem ekranda hem açıklamada yazar.

## Düzeltme
Hata bildirilirse aynı gün incelenir; yanlışsa video kaldırılır ya da düzeltilir ve düzeltme açıklamaya yazılır.

Kuralların kodu: `araclar/suzgec.py` (konu ve dil), `araclar/denetle.py` (kaynak, sayı, kopya, uzunluk). Kod "geçti" demeden video üretilmez.
