# gundem-turco

**Gündem Turco** (@GundemTurco) kanalının videolarını YouTube'a otomatik yükleyen depo.

**Bu depo herkese açıktır** (Alpay kararı 27.12.2026: Actions ücretsiz çalışsın diye). Gönderilen video yayın saatinden önce de
görülebilir, depodan çıkarılsa bile git geçmişinde kalır (günlük haber videoları depoya hiç girmez). YouTube anahtarları GitHub Secrets'tadır, görünmez.

## Nasıl çalışır?
1. Her video kendi klasörüne konur: `videolar/<sıra>-<ad>/video.mp4` + `meta.json` (şablon: `araclar/ornek-meta.json`).
2. `main`'e gönderilince **YouTube'a yükle** iş akışı testleri çalıştırır, videoyu yükler, sonucu `yuklenenler.json`'a yazar ve `video.mp4`'ü depodan çıkarır.
3. `yayin_zamani` gelecekteyse video gizli yüklenir, YouTube o saatte kendisi açar.

**Kanal kilidi:** anahtar @GundemTurco'ya ait değilse hiçbir işlem yapılmaz (`yukle.py` → `KANAL_ID`).

## Günlük haber hattı
| İş | Ne yapar |
|---|---|
| **Haber topla** (`topla.yml`, günde 6 kez) | kur, lig, Resmî Gazete ve başlıklar → `veri` dalı; elle açılan videonun görünürlüğü → `yuklenenler.json` (akşam X e-postası: `araclar/x_paylasim.py`) |
| Claude'un günlük bulut görevi | `araclar/YAZIM.md`'ye göre `gunluk/<tarih>/<dizi>.json` yazar |
| **Bölümleri üret ve yükle** (`uret.yml`) | denetim → alıntı doğrulama → ses → video → YouTube (riskli konu gizli, diğeri sıradaki yayın saatine planlı) |
| **Haftalık analiz** (`haftalik-analiz.yml`, Pazartesi 07.41) | izlenme, beğeni, yorum → `istatistik/rapor.md` + issue; hangi dizi, yayın saati ve açılış tutuyor |

Bir bölüm yüklenemezse iş kırmızı biter, nedeni koşunun özetinde yazar ve video 3 gün **yuklenemeyen** dosyasında durur (`araclar/yuklenemeyen.py`).

Örnek üretmek: Actions → **Bölümleri üret ve yükle** → bölüm yolu ve ses seçilir, `yukle` kapalı bırakılır; video 1 gün dosya olarak durur.

## meta.json alanları
| Alan | Zorunlu | Açıklama |
|---|---|---|
| `baslik` | ✓ | En çok 100 karakter; `<` `>` olamaz. `short`'ta `#shorts` kendiliğinden eklenir. |
| `aciklama` | ✓ | En çok 5000 bayt. |
| `tur` | | `short` (varsayılan; dikey, ≤60 sn) ya da `video` (yatay; `kapak.jpg` konabilir). |
| `etiketler` | | Liste; toplam 500 karakter. |
| `kategori` | | `egitim` (varsayılan), `haber`, `spor`, `eglence`, `insanlar`, `komedi` |
| `gizlilik` | | `public` (varsayılan), `unlisted`, `private` |
| `yapay_icerik` | | Varsayılan `true`. |
| `oynatma_listesi` | | Adı; yoksa oluşturulur. |
| `yorum` | | İlk yorum; zamanlı videoda yayından sonra yazılır. |
| `yayin_zamani` | | ISO zaman, ör. `2027-01-01T19:00:00+03:00`. Boşsa hemen yayınlanır. |
| `eskiyi_gizle` | | Eski sürümün klasör adı; yenisi yüklenince liste dışı yapılır. |

## Bir kerelik kurulum
1. ✅ GitHub deposu açıldı (27.12.2026).
2. YouTube yetkisini al (tarayıcı açılır, **Gundem Turco** seçilir; değerler ekrana yazılmaz):

   ```bash
   ~/SonyBraviaVH1/.venv/bin/python araclar/yetki_al.py
   ```
3. Actions → **YouTube'a yükle** → `dogrula`: kanal adı ve izinler görünmeli.

## Bilinen sınırlar
- Google projesi OmniFacts ile ortaktır: günlük kota (10.000 birim, yükleme ≈ 1.600) iki kanal arasında paylaşılır.
- Google denetiminden geçmemiş projede YouTube videoyu gizli kilitleyebilir; ilk zamanlı yayın elle kontrol edilir.
- 100 MB'tan büyük dosya parçalı konur: `split -b 90M video.mp4 video.mp4.part-`.
- Ağsız denetim: `python araclar/yukle.py --kuru`.
