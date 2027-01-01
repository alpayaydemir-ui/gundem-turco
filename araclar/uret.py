#!/usr/bin/env python3
"""Denetimden geçen bölümü videoya çevirir: denetim → ses → video → meta.json (yükleyicinin beklediği klasör).

  python araclar/uret.py --bekleyen                       bugünün yüklenmemiş bölümleri (bulut işi böyle çağırır)
  python araclar/uret.py gunluk/2026-12-27/rakam.json [--ses belgesel|belgesel-mit|edge] [--cikti videolar] [--sessiz-denetim]
Biri hata verirse diğerleri yine üretilir; çıkış kodu 1 olur.
"""
import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
import traceback
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "araclar"))
import denetle  # noqa: E402
import portre  # noqa: E402
import suzgec  # noqa: E402
import topla  # noqa: E402

KAPANIS = "Kaynaklar açıklamada. Gündem Turco."
ARA, SON = 0.32, 0.9        # sahne arası ve kapanış payı (sn)


def meta(b, tarih):
    """YouTube başlığı, kaynaklı açıklama ve hukuki notlar. Riskli konusu olan bölüm gizli yüklenir, Alpay onaylayınca açılır; diğerleri sıradaki yayın saatinde herkese açılır."""
    from video import UYARI, tarih as yaz
    kaynak = "\n".join(f"• {k['ad']}" + (f", {yaz(k['tarih'])}" if not k.get("arka_plan") else "") + f": {k['url']}" for k in b["kaynaklar"])
    notlar = [UYARI[b["dizi"]], *suzgec.notlar(denetle.tum_metin(b))]
    foto = "".join(f"{x}\n" for x in ["Arşiv fotoğrafları (Wikimedia Commons):", *portre.kunyeler(b)]) + "\n" if portre.kisiler(b) else ""
    a = (f"{b['ozet']}\n\nKaynaklar:\n{kaynak}\n\n{foto}{' '.join(notlar)}\nSeslendirme yapay zekâ ile üretilmiştir; grafikler kanalımıza aittir.\n"
         f"Düzeltme ve cevap hakkı için yorumlardan bize yazabilirsiniz.\n\n{denetle.DIZI[b['dizi']]} · {yaz(tarih)}\n#GündemTurco #haber")
    return {"tur": "short", "baslik": b["baslik"], "aciklama": a.replace("<", "‹").replace(">", "›"), "etiketler": ["Gündem Turco", denetle.DIZI[b["dizi"]], *b["etiketler"]],
            "kategori": "spor" if b["dizi"] == "skor" else "haber", "gizlilik": "private" if (onay := denetle.onay_nedeni(b)) else "public", "yayin_zamani": None if onay else "sira", "yapay_icerik": True, "oynatma_listesi": None, "yorum": None}


def bekleyen(kok, bugun, kayit):
    """Bugünün, yükleme kaydında olmayan bölümleri. Eski bölüm üretilmez: bayat haber yayınlanmaz, ortak YouTube kotası dolmaz."""
    return [y for y in sorted((kok / "gunluk").glob("20*-*-*/*.json")) if y.stem in denetle.DIZI and f"{y.parent.name}-{y.stem}" not in kayit and y.parent.name == bugun.isoformat()]


def govde_metni(sayfa):
    """Başlık, bağlantı ve betikler atılmış yazı: editörün kısalttığı başlık, kişinin sözü sayılmaz."""
    return html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style|title|h1|h2|h3|a|nav|header|footer)\b.*?</\1>", " ", sayfa, flags=re.S | re.I)))


def alintilari_dogrula(b, cek):
    """Tırnak içindeki her söz, sahibinin soyadı ve (ilk) unvanı kaynak sayfada kelimesi kelimesine geçmeli. Uydurma ya da değiştirilmiş alıntı böyle durur."""
    hata = []
    for s in b["sahneler"]:
        if s["tip"] != "alinti":
            continue
        k = b["kaynaklar"][s["kaynak"]]
        try:
            ham = cek(k["url"]).decode("utf-8", "replace")
            govde, sayfa = suzgec.harf(govde_metni(ham)), suzgec.harf(html.unescape(re.sub(r"<[^>]+>", " ", ham)))
        except OSError as e:
            hata.append(f"{s['kisi']}: kaynak açılamadı ({k['ad']}: {type(e).__name__})")
            continue
        for ne, x, yer in (("söz", s["alinti"], govde), ("soyadı", s["kisi"].split()[-1], sayfa), ("unvan", s["gorev"].split(",")[0], sayfa)):
            if suzgec.harf(x) not in yer:
                hata.append(f"{s['kisi']}: {ne} kaynakta geçmiyor ({k['ad']}): {x[:60]}")
    return hata


def main():
    p = argparse.ArgumentParser()
    p.add_argument("bolum", type=Path, nargs="*")
    p.add_argument("--bekleyen", action="store_true")
    p.add_argument("--ses", default=json.loads((KOK / "ulkeler" / "tr.json").read_text(encoding="utf-8"))["ses"])
    p.add_argument("--cikti", type=Path, default=Path("videolar"))
    p.add_argument("--sessiz-denetim", action="store_true", help="geri dinleme denetimini atlar (yalnız yerel deneme)")
    a = p.parse_args()
    if a.bekleyen:
        k = KOK / "yuklenenler.json"
        a.bolum = bekleyen(KOK, datetime.now(timezone(timedelta(hours=3))).date(), json.loads(k.read_text(encoding="utf-8")) if k.exists() else {})
        print(f"bekleyen bölüm: {len(a.bolum)}")
    kotu = 0
    for yol in a.bolum:
        try:
            kotu += uret(yol, a)
        except Exception:
            traceback.print_exc()
            kotu += 1
    return 1 if kotu else 0


def uret(yol, a):
    gun = yol.parent.name
    b, v = json.loads(yol.read_text(encoding="utf-8")), yol.parent / "veri.json"
    veri = json.loads(v.read_text(encoding="utf-8")) if v.exists() else {}
    if hata := denetle.denetle(b, veri, date.fromisoformat(gun)) or alintilari_dogrula(b, topla.cek):
        print(f"✗ {yol}\n   - " + "\n   - ".join(hata))
        return 1
    import numpy as np
    import canli
    import ses
    import video
    b |= {"tarih": gun, "kapanis_soz": KAPANIS}
    klasor = a.cikti / f"{gun}-{b['dizi']}"
    klasor.mkdir(parents=True, exist_ok=True)
    parca, sureler = [], []
    for soz in [*(s["soz"] for s in b["sahneler"]), KAPANIS]:
        x, _, kelime = ses.seslendir(soz, a.ses, b.get("okunus"), not a.sessiz_denetim)
        pay = SON if soz is KAPANIS else ARA
        parca += [x, np.zeros(int(pay * ses.HZ), np.float32)]
        sureler.append(((len(x) + len(parca[-1])) / ses.HZ, len(x) / ses.HZ, kelime))
    x = np.concatenate(parca)
    x += canli.efekt(b, sureler, ses.HZ)[: len(x)] * float(np.percentile(np.abs(x), 99.5)) * 1.6      # efekt konuşmanın çok altında kalır
    with tempfile.TemporaryDirectory() as t:
        wav = Path(t) / "ses.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(ses.HZ), "-ac", "1", "-i", "-", "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(ses.HZ), str(wav)],
                       input=x.tobytes(), check=True)
        sure = video.olustur(b, veri, sureler, wav, klasor / "video.mp4")
    if not 15 <= sure <= 60:
        raise RuntimeError(f"süre {sure:.1f} sn; 15–60 olmalı")
    (klasor / "meta.json").write_text(json.dumps(meta(b, gun), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"✓ {klasor}/video.mp4  {sure:.1f} sn, {(klasor / 'video.mp4').stat().st_size / 1e6:.1f} MB, ses: {a.ses}")
    print("  görünürlük: " + (f"GİZLİ, onay bekliyor: {'; '.join(n)}" if (n := denetle.onay_nedeni(b)) else "sıradaki yayın saatinde herkese açılır"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
