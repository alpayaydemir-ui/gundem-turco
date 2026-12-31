#!/usr/bin/env python3
"""YouTube'a gidemeyen bölümü görünür yapar (uret.yml): videoyu verilen klasöre kopyalar, nedenini özete yazar, işin kırmızı bitmesini sağlar.
Günlük video depoya girmez ve yukle.py hatada da 0 ile çıkar; bu denetim olmasa video sessizce kaybolurdu.

  python araclar/yuklenemeyen.py <kurtarma klasörü>
"""
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import yukle  # noqa: E402


def topla(kayit, sonuc, hedef):
    """(kurtarılan bölüm adları, özet satırları) döner; satır yoksa her şey yüklenmiştir. sonuc None ise yükleme hiç çalışmamıştır."""
    neden = {h["video"]: "; ".join(h["neden"]) for h in (sonuc or {}).get("hata", [])}
    neden |= {ad: "çalışma başına yükleme sınırı doldu" for ad in (sonuc or {}).get("sirada", [])}
    genel = neden.pop(None, None) or ("yükleme adımı çalışmadı" if sonuc is None else None)
    adlar, satir = [], []
    for ad, video, _ in yukle.bekleyenler(kayit):
        (hedef / ad).mkdir(parents=True, exist_ok=True)
        shutil.copy2(video, hedef / ad / "video.mp4")
        shutil.copy2(yukle.VIDEOLAR / ad / "meta.json", hedef / ad / "meta.json")
        adlar.append(ad)
        satir.append(f"- ❌ **{ad}**: {neden.pop(ad, None) or genel or 'neden bilinmiyor, günlüğe bakın'}")
    satir += [f"- ❌ **{ad}**: {n}" for ad, n in neden.items()]
    if genel and sonuc is not None and not adlar:
        satir.append(f"- ❌ {genel}")
    return adlar, satir


def main():
    sonuc = yukle.oku_json(yukle.SONUC, {}) if yukle.SONUC.exists() else None
    adlar, satir = topla(yukle.oku_json(yukle.KAYIT, {}), sonuc, Path(sys.argv[1]))
    if adlar:
        satir += ["", "Videolar bu sayfanın altındaki **yuklenemeyen** dosyasında 3 gün durur. Yeniden yüklemek için: Run workflow → `yukle` açık → bölüm:",
                  *(f"`gunluk/{ad[:10]}/{ad[11:]}.json`" for ad in adlar)]
    if satir:
        print("\n".join(satir))
    for degisken, metin in (("GITHUB_STEP_SUMMARY", "## YouTube'a yüklenemeyenler\n" + "\n".join(satir) + "\n" if satir else ""),
                            ("GITHUB_OUTPUT", f"sorun={str(bool(satir)).lower()}\nkurtarilan={len(adlar)}\n")):
        if os.environ.get(degisken):
            with open(os.environ[degisken], "a", encoding="utf-8") as f:
                f.write(metin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
