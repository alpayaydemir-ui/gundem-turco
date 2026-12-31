"""Ülke ve dil ayarı. Aynı hat her ülkede çalışır; değişen her şey ulkeler/<kod>.json'da (ülke) ve YAZI'da (dil) durur.

sec("us") etkin ülkeyi değiştirir. Türkiye varsayılandır: bölümleri gunluk/ altındadır, diğerleri gunluk-<kod>/ altında (Türkçe kanala karışmasın diye).
"""
import json
from functools import lru_cache
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
YAZI = {
    "tr": {"ay": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
           "neden": "NEDEN ÖNEMLİ?", "kaynaklar": "Kaynaklar", "baglanti": "Bağlantılar açıklamada", "ses": "Seslendirme: yapay zekâ", "uyarlama": "Başlık Türkçeye uyarlanmıştır",
           "aciklama": "Seslendirme yapay zekâ ile üretilmiştir; grafikler kanalımıza aittir.\nDüzeltme ve cevap hakkı için yorumlardan bize yazabilirsiniz.",
           "uyari": {"dunya": "Haberler kısaltılarak aktarılmıştır; görüşler kaynaklara aittir.", "rakam": "Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.",
                     "skor": "Bilgilendirme amaçlıdır; veriler yayın günündeki durumdur.", "karar": "Bilgilendirme amaçlıdır; hukuki danışmanlık değildir.", "soz": "Sözler sahiplerine aittir; kaynaklar açıklamada."}},
    "en": {"ay": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
           "neden": "WHY IT MATTERS", "kaynaklar": "Sources", "baglanti": "Links in the description", "ses": "Narration: AI voice", "uyarlama": None,
           "aciklama": "The narration is AI-generated; all graphics are our own.\nSpotted an error? Tell us in the comments and we will correct it.",
           "uyari": {"rakam": "For information only. Not financial advice."}},
}
_etkin = "tr"


@lru_cache(None)
def ayar(kod="tr"):
    """ulkeler/<kod>.json: ülkenin akışları, dizi adları, resmî alan adları ve orada yaşayanın merak ettiği konular (ilgi)."""
    return json.loads((KOK / "ulkeler" / f"{kod}.json").read_text(encoding="utf-8"))


def sec(kod="tr"):
    global _etkin
    ayar(kod)
    _etkin = kod


def kod():
    return _etkin


def u(ad, yoksa=None):
    """Etkin ülkenin ayarı."""
    return ayar(_etkin).get(ad, yoksa)


def dil():
    return u("dil")


def t(ad):
    """Etkin dilin sabit yazısı."""
    return YAZI[dil()][ad]


def klasor(kod="tr"):
    return "gunluk" if kod == "tr" else f"gunluk-{kod}"


def yoldan(yol):
    """gunluk/2026-12-27/rakam.json → tr, gunluk-us/2026-12-31/rakam.json → us"""
    return Path(yol).resolve().parent.parent.name.partition("-")[2] or "tr"


def bolum_adi(kod, gun, dizi):
    """Video klasörünün ve yükleme kaydının adı."""
    return f"{gun}-{dizi}" if kod == "tr" else f"{gun}-{kod}-{dizi}"


def buyut(s):
    return s.replace("i", "İ").replace("ı", "I").upper() if dil() == "tr" else s.upper()


def tarih(iso, yil=True):
    y, a, g = map(int, iso.split("-"))
    if dil() == "en":
        return f"{t('ay')[a - 1]} {g}" + (f", {y}" if yil else "")
    return f"{g} {t('ay')[a - 1]}" + (f" {y}" if yil else "")
