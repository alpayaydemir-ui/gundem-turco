"""X (Twitter) için tek tıkla paylaşım linkleri: akşam KeyfiZar e-postasına eklenir (API yok, ücret yok).

  python3 araclar/x_paylasim.py --html          # son 24 saatte açılan videolar + açılmayı bekleyen gizliler; e-posta gövdesi
  python3 araclar/x_paylasim.py --tazele        # YouTube'daki gerçek görünürlüğü kayda işler (Actions; günde 6 kez, 1'er birim kota)

Gizli videonun linki X'te açılmaz: hazır paylaşım linki yalnız herkese açık videoya verilir, gizli olan "önce aç" bağlantısıyla listelenir. Çıkacak bir şey yoksa çıktı boştur.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote

import denetle

KOK = Path(__file__).resolve().parent.parent
KAYIT = KOK / "yuklenenler.json"
TR = timezone(timedelta(hours=3))


def oku(yol):
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}


def bolum(ad):
    return oku(KOK / "gunluk" / ad[:10] / f"{ad[11:]}.json")


def an(metin):
    z = datetime.fromisoformat(metin.replace("Z", "+00:00"))
    return z if z.tzinfo else z.replace(tzinfo=timezone.utc)       # kayıt saati Actions'ın saatidir (UTC)


def gonderi(b, url):
    """Başlık + en çok 3 etiket + link; X linki 23 karakter sayar, sınır 280."""
    etk = ["#" + re.sub(r"\W", "", e[:1].upper() + e[1:]) for e in b.get("etiketler", [])[:2]] + ["#GündemTurco"]
    metin = f"{b['baslik']}\n\n{' '.join(dict.fromkeys(etk))}"
    return f"{metin if len(metin) <= 250 else b['baslik'][:250]}\n\n{url}"


def secim(kayit, simdi, saat=24.0):
    """(açılanlar, gizliler): son `saat` içinde herkese açılmış ve hâlâ gizli bekleyen (3 gün) videolar."""
    acik, gizli = [], []
    for ad, k in sorted(kayit.items()):
        b = bolum(ad)
        if not k.get("url") or not b:
            continue
        z = an(k.get("acilis") or k.get("yayin_zamani") or k["zaman"])
        if (k["gizlilik"] == "public" or k.get("yayin_zamani")) and simdi - timedelta(hours=saat) < z <= simdi:
            acik.append((ad, b, k))
        elif k["gizlilik"] == "private" and not k.get("yayin_zamani") and simdi - timedelta(days=3) < an(k["zaman"]) <= simdi:
            gizli.append((ad, b, k))
    return acik, gizli


def html(acik, gizli):
    if not acik and not gizli:
        return ""
    out = [f"<p>Gündem Turco · {len(acik)} video. Linke tıkla, X açılır, metin hazır gelir; 'Gönder'e bas.</p>"] if acik else ["<p>Gündem Turco · paylaşıma hazır açık video yok.</p>"]
    if acik:
        out.append("<ol>" + "".join(f'<li>{escape(b["baslik"])} — <a href="{escape("https://x.com/intent/post?text=" + quote(gonderi(b, k["url"]), safe=""))}"><b>X\'te paylaş</b></a></li>' for _, b, k in acik) + "</ol>")
    if gizli:
        out.append("<p>Onayını bekleyen gizli videolar (X'te açılmaz; YouTube'da herkese açarsan ertesi akşam hazır linki gelir):</p><ul>" + "".join(
            f'<li>{escape(b["baslik"])} — <a href="https://studio.youtube.com/video/{escape(k["video_id"])}/edit">YouTube Studio\'da aç</a><br><small>Neden gizli: {escape("; ".join(denetle.onay_nedeni(b)) or "elle gizlendi")}</small></li>' for _, b, k in gizli) + "</ul>")
    return "".join(out)


def tazele(yt, kayit, simdi):
    """YouTube Studio'dan elle açılan ya da gizlenen videoyu kayda işler. Dönen: değişen ad listesi."""
    ad = {k["video_id"]: a for a, k in kayit.items() if k.get("video_id") and simdi - an(k["zaman"]) < timedelta(days=30)}
    idler, degisen = list(ad), []
    for i in range(0, len(idler), 50):
        for v in yt.videos().list(part="status", id=",".join(idler[i:i + 50])).execute().get("items", []):
            k, durum = kayit[ad[v["id"]]], v["status"]["privacyStatus"]
            if durum == k["gizlilik"] and (durum != "public" or k.get("acilis")):
                continue
            k["gizlilik"] = durum
            if durum == "public":
                k["acilis"] = simdi.isoformat(timespec="seconds")
                k.pop("yayin_zamani", None)
            else:
                k.pop("acilis", None)
            degisen.append(ad[v["id"]])
    return degisen


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--html", action="store_true")
    g.add_argument("--tazele", action="store_true")
    a, kayit, simdi = p.parse_args(), oku(KAYIT), datetime.now(TR)
    if a.html:
        if metin := html(*secim(kayit, simdi)):
            print(metin)
        return 0
    if not kayit:
        return 0
    import yukle
    d = tazele(yukle.youtube_istemcisi(), kayit, simdi)
    if d:
        KAYIT.write_text(json.dumps(kayit, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"görünürlüğü değişen: {', '.join(d) or 'yok'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
