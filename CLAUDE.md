# CLAUDE.md — Gündem Turco (@GundemTurco)

Türkçe YouTube kanalı (kanal kimliği `UC0MU-PFyRlFufnW1KyZ1Y6g`). Yükleme düzeni ve kurulum: `README.md`. Yayın kuralları: `YAYIN_ILKELERI.md`. Günlük yazım: `araclar/YAZIM.md`.
Düzen 27.12.2026'da KeyfiZar (`keyfizar-cell/icerik-uretim`) ve OmniFacts (`alpayaydemir-ui/SonyBraviaVH1`) depolarından alındı.

## Temel kurallar (iki kanaldan ortak)
- Videolar ve bütün yazışma Türkçe; yanıtlar kısa: ne yapıldı, nasıl doğrulandı, kalan risk.
- **Ücretli araç:** ücretli ya da kullanıma göre faturalanan hiçbir servis, API, model veya paket Alpay'ın açık onayı olmadan eklenmez; ücretsiz yol varsa o seçilir.
- **Depo herkese açık (Alpay kararı 27.12.2026):** dosyalar, commit mesajları ve Actions günlükleri herkesçe okunur; git geçmişi silinmez. Yayın öncesi gizli kalması gereken hiçbir şey gönderilmez.
- **Gizlilik:** anahtar, e-posta, Drive kimliği ve referans ses depoya, `meta.json`'a, commit mesajına ya da sohbete yazılmaz.
- **Doğruluk:** her bilgi web'de doğrulanır, kaynağı yazılır. Doğrulanamayan iddia çıkarılır ya da "iddia / rivayet" diye etiketlenir.
- **Görsel hakkı:** yalnız ticari yayına açık kaynak (kamu malı, CC0, CC BY/BY-SA); künye açıklamaya yazılır. Gerçek kişinin yapay zekâ yüzü üretilmez.
- Hassas konuda (din, etnik köken, trajedi) içerik yayından önce gözden geçirilir.
- `python -m unittest discover -s testler` geçmeden push yok. Test atlanmaz, gevşetilmez.
- `videolar/**` içeren her push yüklemeyi başlatır: parti tek commit, tek push.
- Yüklenmiş klasörün adı değiştirilmez (kayıt klasör adıyla tutulur). Numara seçmeden önce `git pull`.

## Ortak yetenekler (Alpay, 01.01.2027)
Bütün kanalların şablon, beceri ve betikleri burada da **ayrıca onay sormadan** kullanılır; bu depoda kazanılan yetenek de ötekilere açılır.
- **Liste:** özel `keyfizar-cell/icerik-uretim` deposunda `YETENEKLER.md` (oturumda yoksa `add_repo` read ile eklenip geçici klasöre klonlanır). Yeni içerikte önce Bölüm 1'e bakılır; dış araç işaretleri aynı depoda `arac_kutuphanesi.md` Bölüm 0.
- **Yeni yetenek** kazanıldığı gün: klasörüne `README.md` ve içine `**Ne için:** …` satırı (betikte ilk açıklama satırı). Liste her sabah kendiliğinden yenilenir.
- **Yöntem ortak, görünüm kanala uyarlanır:** başka kanalın şablonu alınırsa çizim, renk ve yazı baştan yapılır; aynı nesne ve aynı hafta aynı stil iki kanalda kullanılmaz. `**Kanal:** yalnız …` yazan görünüm o kanalda kalır.
- **Kanala özgü kalanlar:** dil, ses, marka, yükleme hattı. Dosya kopyalanmaz; ücretli araç onayı ve kalite tabanı aynıdır.
- `marka.py` ve `kalite_kontrol.py` içinde `MARKA = "KeyfiZar"` sabittir: bu kanalda kullanmadan önce değiştirilir.

## Günlük akış (hepsi bulutta, bilgisayar kapalıyken de çalışır)
1. `topla.yml` günde 6 kez resmî verileri ve başlıkları `veri` dalına koyar.
2. Claude'un günlük bulut görevi `araclar/YAZIM.md`'ye göre `gunluk/<tarih>/*.json` yazar ve gönderir.
3. `uret.yml` denetler, seslendirir, videoyu çizer ve YouTube'a yükler: doğruluğu kesin bölüm sıradaki yayın saatine planlanır, riskli konu **gizli**. Video depoya girmez.
- **Ses:** belgesel sesi, Chatterbox motoruyla (`belgesel-mit`, MIT lisansı; Alpay 27.12.2026). Kaydı yalnız GitHub Secrets'ta (`SES_REF_1`–`SES_REF_8`, tek FLAC'ın base64 parçaları) durur; depoya, çıktıya ya da günlüğe yazılmaz. Motorlar ve lisansları: `araclar/ses.py`. Kayıt bulunamazsa başka sese geçilmez, bölüm durur.
- **Görünürlük (Alpay 01.01.2027):** doğruluğundan emin olunan bölüm sıradaki boş yayın saatinde kendiliğinden herkese açılır: 08.30, 11.30, 14.30, 17.30, 20.30 (`yukle.YAYIN_SAATLERI`). Sorun olabilecek bölüm gizli yüklenir ve yalnız Alpay onaylayınca açılır (`videolar/gizlilik.json`: `{"<video>": "sira"}`). Ayrım `denetle.onay_nedeni`'nde: süzgecin sarı konuları, siyasetçi sözü ve yazanın `onay` alanı. Bu kural onsuz gevşetilmez.
- **Haftalık analiz (Alpay 02.01.2027):** `haftalik-analiz.yml` her Pazartesi sabahı `istatistik/rapor.md` yazar ve issue açar (`araclar/analiz.py`). Depo herkese açık olduğu için yalnız herkese görünen sayılar yazılır; izleyici tutma oranı Alpay karar verene kadar eklenmez.
- Yeni ülke: `ulkeler/<kod>.json`; konular o ülkede yaşayanın merakına göre (`ilgi`). İngilizce yayınlar ayrı kanalda olacak (karar bekliyor).
- Aşırı sansür yok (Alpay 27.12.2026): zor konu atlanmaz, koşuluyla yazılır.

## Henüz karar verilmedi (Alpay'a sorulur, varsayılmaz)
Marka yazımı (YouTube'da `Gundem Turco`, videolarda `Gündem Turco`) · düzeltme talepleri için iletişim adresi · haftalık uzun video.
