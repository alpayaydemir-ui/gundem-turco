# CLAUDE.md — Gündem Turco (@GundemTurco)

Türkçe YouTube kanalı (kanal kimliği `UC0MU-PFyRlFufnW1KyZ1Y6g`). Yükleme düzeni ve kurulum: `README.md`.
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

## Araçlar
Video betikleri buraya kopyalanmaz; gerektiğinde KeyfiZar deposu geçici klasöre klonlanır (`--depth 1 --filter=blob:none`):
`arac_kutuphanesi.md` (önce Bölüm 0), `.claude/skills/cinematic-film`, `hyperframes`, `sablonlar/`.
`marka.py` ve `kalite_kontrol.py` içinde `MARKA = "KeyfiZar"` sabittir: bu kanalda kullanmadan önce değiştirilmelidir.

## Henüz karar verilmedi (Alpay'a sorulur, varsayılmaz)
Konu ve biçim (short/uzun) · yayın sıklığı ve saati · anlatıcı sesi · marka yazımı (YouTube'da `Gundem Turco`, Alpay'ın yazışında `Gündem Turco`) · stil kuralı · haftalık otomatik parti.
Sıklık belli olunca KeyfiZar'daki günlük kontrol (`saglik.py`) ve haftalık analiz (`analiz.py`) eklenir; şimdi eklenirse boş kanal için her gün uyarı açar.
