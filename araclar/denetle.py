#!/usr/bin/env python3
"""Yazılan bölümü yayından önce denetler (kurallar: YAYIN_ILKELERI.md). Tek hata varsa video üretilmez; ağ gerekmez.

  python araclar/denetle.py gunluk/2026-12-27/dunya.json […]

Biçim: {"dizi", "baslik", "ozet", "etiketler", "sahneler": [{"tip", "soz", …}], "kaynaklar": [{"ad", "url", "tarih", "baslik", "kanit"}], "okunus": {…}}
kanit = kaynaktaki bilginin kısa notu; videodaki her sayı ya burada ya da aynı klasördeki veri.json'da bulunmalıdır.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import okunus  # noqa: E402
import portre  # noqa: E402
import suzgec  # noqa: E402

SABIT_KONUK = json.loads((Path(__file__).resolve().parent.parent / "ulkeler" / "tr.json").read_text(encoding="utf-8")).get("sabit_konuk", [])
DIZI = {"dunya": "Dünya Türkiye'yi Nasıl Yazdı?", "rakam": "Rakamla Türkiye", "skor": "Skor Masası", "karar": "Bugün Ne Karar Alındı?", "soz": "Kim Ne Dedi?"}
RESMI = ("gov.tr", "tff.org", "uefa.com", "fifa.com", "tvf.org.tr", "tbf.org.tr", "koeri.boun.edu.tr", "europa.eu", "un.org", "worldbank.org", "imf.org", "oecd.org")
TURK = ("tr", "aa.com.tr", "trthaber.com", "bloomberght.com", "hurriyetdailynews.com", "dailysabah.com", "turkishminute.com", "duvarenglish.com", "bianet.org")
TIP = {"kapak": ("baslik",), "haber": ("kaynak", "baslik"), "sayi": ("etiket", "deger"), "grafik": ("seri",), "tablo": (), "skor": (), "cubuk": ("etiket", "satirlar"),
       "baglam": ("baslik", "metin"), "alinti": ("kisi", "gorev", "parti", "alinti", "kaynak")}
KELIME = (55, 115)      # ≈25–50 sn
AZAMI_ALINTI = 30       # kelime; uzun söz kısaltılmaz, başka cümle seçilir
AZAMI_AYNI = 7          # kaynak başlığından art arda bu kadar kelime alınırsa kopya sayılır


def alanda(alan, liste):
    return any(alan == x or alan.endswith("." + x) for x in liste)


def sayilar(metin):
    return {abs(float(s.replace(".", "").replace(",", "."))) for s in re.findall(okunus.SAYI, metin or "")}


def veri_sayilari(v):
    """veri.json'daki bütün sayılar, yuvarlanmış hâlleri ve lig puan farkları."""
    out = set()

    def gez(x):
        if isinstance(x, dict):
            [gez(y) for y in x.values()]
        elif isinstance(x, list):
            [gez(y) for y in x]
        elif isinstance(x, (int, float)):
            out.update({abs(float(x)), abs(round(float(x), 1)), abs(round(float(x), 2))})
    gez({k: ({a: b for a, b in y.items()} if isinstance(y, dict) else y) for k, y in v.items()})
    p = [t["p"] for t in v.get("lig", {}).get("puan", [])]
    return out | {float(abs(a - b)) for a in p for b in p}


def ekran_metni(s):
    return " ".join(str(x) for k, v in s.items() if k not in ("tip", "soz", "kaynak", "seri") for x in ([v] if isinstance(v, (str, int, float)) else [y for r in v for y in (r if isinstance(r, list) else [r])] if isinstance(v, list) else []))


def tum_metin(b):
    return " ".join([b["baslik"], b.get("ozet", ""), *(f"{s['soz']} {ekran_metni(s)}" for s in b["sahneler"]), *b.get("etiketler", [])])


def onay_nedeni(b):
    """Herkese açılmadan önce Alpay'ın onayını gerektiren nedenler. Boşsa bölüm doğrudan yayınlanır, doluysa gizli yüklenir (Alpay 01.01.2027)."""
    out = [f"{g} ({x})" for g, x in suzgec.siniflandir(tum_metin(b))[1].items()]
    if any(s["tip"] == "alinti" for s in b["sahneler"]):
        out.append("siyasetçi sözü")
    return out + ([str(b["onay"])] if b.get("onay") else [])


def alintisiz(metin, sahneler):
    for s in sahneler:
        metin = metin.replace(s["alinti"], " ")
    return metin


def denetle(b, veri=None, gun=None):
    """Hata listesi (boşsa geçti)."""
    h = []
    if b.get("dizi") not in DIZI:
        return [f"dizi şunlardan biri olmalı: {', '.join(DIZI)}"]
    sahne, kaynak = b.get("sahneler") or [], b.get("kaynaklar") or []
    if not 4 <= len(sahne) <= 9:
        h.append(f"sahne sayısı 4–9 olmalı ({len(sahne)})")
    if not sahne or sahne[0].get("tip") != "kapak":
        h.append("ilk sahne kapak olmalı")
    if "baglam" not in [s.get("tip") for s in sahne]:
        h.append("'baglam' sahnesi yok (özgün katkı: bu neyi değiştiriyor?)")
    for i, s in enumerate(sahne, 1):
        eksik = [a for a in ("soz", *TIP.get(s.get("tip"), ())) if s.get(a) in (None, "", [])] if s.get("tip") in TIP else [f"bilinmeyen tip {s.get('tip')}"]
        if eksik:
            h.append(f"{i}. sahne: eksik ya da hatalı: {', '.join(eksik)}")
    if h:
        return h
    if not 10 <= len(b.get("baslik", "")) <= 90:
        h.append("başlık 10–90 karakter olmalı")
    soz = " ".join(s["soz"] for s in sahne)
    n = len(okunus.oku(soz).split())
    if not KELIME[0] <= n <= KELIME[1]:
        h.append(f"anlatım {n} kelime (sayılar yazıyla); {KELIME[0]}–{KELIME[1]} olmalı")
    # kaynaklar
    alan = set()
    for i, k in enumerate(kaynak):
        u = urlparse(k.get("url", ""))
        if u.scheme != "https" or not all(k.get(a) for a in ("ad", "tarih", "kanit")):
            h.append(f"kaynak {i}: https url, ad, tarih ve kanit zorunlu")
            continue
        alan.add(u.netloc.removeprefix("www."))
        try:
            yas = ((gun or date.today()) - date.fromisoformat(k["tarih"])).days
            if not -1 <= yas <= 14 and not (k.get("arka_plan") and alanda(u.netloc, RESMI)):      # arka plan bilgisi yalnız resmî kaynaktan eski olabilir
                h.append(f"kaynak {i}: {yas} günlük (en çok 14)")
        except ValueError:
            h.append(f"kaynak {i}: tarih YYYY-AA-GG olmalı")
    resmi = any(alanda(a, RESMI) for a in alan)
    if not kaynak or (len(alan) < 2 and not resmi):
        h.append("en az iki ayrı kaynak ya da bir resmî kaynak gerekir")
    for i, s in enumerate(sahne, 1):
        if s["tip"] == "haber":
            if not isinstance(s["kaynak"], int) or not 0 <= s["kaynak"] < len(kaynak):
                h.append(f"{i}. sahne: kaynak numarası yok")
                continue
            k = kaynak[s["kaynak"]]
            if suzgec.duz(k["ad"]) not in suzgec.duz(s["soz"]):
                h.append(f"{i}. sahne: anlatımda kaynağın adı geçmiyor ({k['ad']})")
            if b["dizi"] == "dunya" and alanda(urlparse(k["url"]).netloc, TURK):
                h.append(f"{i}. sahne: {k['ad']} yabancı basın değil")
        if s["tip"] == "alinti":
            if not isinstance(s["kaynak"], int) or not 0 <= s["kaynak"] < len(kaynak):
                h.append(f"{i}. sahne: kaynak numarası yok")
            if len(s["alinti"].split()) > AZAMI_ALINTI:
                h.append(f"{i}. sahne: alıntı en çok {AZAMI_ALINTI} kelime")
            if s["parti"] not in s["gorev"]:
                h.append(f"{i}. sahne: görevde parti adı geçmiyor ({s['parti']})")
            if suzgec.duz(s["kisi"]).split()[-1] not in suzgec.duz(s["soz"]):
                h.append(f"{i}. sahne: anlatımda sözün sahibi geçmiyor ({s['kisi']})")
        if s["tip"] in ("grafik",) and not (veri or {}).get("kur", {}).get(s["seri"]):
            h.append(f"{i}. sahne: veri.json'da {s['seri']} serisi yok")
        if s["tip"] in ("tablo", "skor") and not (veri or {}).get("lig"):
            h.append(f"{i}. sahne: veri.json'da lig yok")
        if s.get("konu") and s["konu"] not in portre.KONU:
            h.append(f"{i}. sahne: konu şunlardan biri olmalı: {', '.join(portre.KONU)}")
        if s.get("carpici") and suzgec.harf(s["carpici"]) not in suzgec.harf(s.get("alinti", "")):
            h.append(f"{i}. sahne: çarpıcı söz alıntının içinde geçmiyor")
        if s.get("kisi") and s["tip"] != "alinti":                         # haberin yanındaki fotoğraf
            if s["kisi"] not in portre.KUNYE:
                h.append(f"{i}. sahne: fotoğraf kütüphanesinde yok ({s['kisi']}); kisi alanını sil")
            if suzgec.duz(s["kisi"]).split()[-1] not in suzgec.duz(f"{s['soz']} {s.get('baslik', '')}"):
                h.append(f"{i}. sahne: fotoğraftaki kişi haberde geçmiyor ({s['kisi']})")
            if n := {"yargı", "terör"} & set(suzgec.siniflandir(f"{s['soz']} {ekran_metni(s)}")[1]):
                h.append(f"{i}. sahne: {'/'.join(sorted(n))} haberine kişi fotoğrafı konmaz")
    alinti = [s for s in sahne if s["tip"] == "alinti"]
    if b["dizi"] == "soz":
        if len({s["parti"] for s in alinti}) < 3:
            h.append("en az üç ayrı partiden söz olmalı")
        h += [f"her sayının konuğu eksik: {k} (yeni sözü yoksa konuk_yok alanına nedeni yazılır)" for k in SABIT_KONUK if k not in [s["kisi"] for s in alinti] and not (b.get("konuk_yok") or {}).get(k)]
    for x in re.findall(r"[“\"]([^”\"]{12,})[”\"]", soz):
        if not any(suzgec.harf(x) in suzgec.harf(s["alinti"]) for s in alinti):
            h.append(f"tırnak içindeki söz bir alıntı sahnesinde yok: {x[:50]}")
    # risk
    metin = tum_metin(b)
    renk, neden = suzgec.siniflandir(metin)
    if renk == "kirmizi":
        h.append(f"süzgeç {renk}: " + "; ".join(f"{a}: {x}" for a, x in neden.items()))
    h += suzgec.kosullar(metin, soz + (" dedi." if alinti else ""), any(alanda(a, ("gov.tr",)) for a in alan), alintisiz(metin, alinti))
    # sayılar
    izin = veri_sayilari(veri or {}) | {x for k in kaynak for x in sayilar(k.get("kanit", ""))}
    izin |= {float(x) for k in kaynak for x in re.findall(r"\d+", k.get("tarih", ""))} | {float((gun or date.today()).year + i) for i in (-1, 0, 1)}
    if fazla := sorted(x for x in sayilar(metin) if x not in izin):
        h.append("kaynağı olmayan sayı: " + ", ".join(f"{x:g}".replace(".", ",") for x in fazla))
    # kopya
    kelime = suzgec.duz(soz).split()
    pencere = {tuple(kelime[i:i + AZAMI_AYNI]) for i in range(len(kelime) - AZAMI_AYNI + 1)}
    for i, k in enumerate(kaynak):
        t = suzgec.duz(f"{k.get('baslik', '')}").split()
        if any(tuple(t[j:j + AZAMI_AYNI]) in pencere for j in range(len(t) - AZAMI_AYNI + 1)):
            h.append(f"kaynak {i} başlığı olduğu gibi okunuyor")
    return h


def main():
    kotu = 0
    for yol in map(Path, sys.argv[1:]):
        v = yol.parent / "veri.json"
        try:
            gun = date.fromisoformat(yol.parent.name)
            hata = denetle(json.loads(yol.read_text(encoding="utf-8")), json.loads(v.read_text(encoding="utf-8")) if v.exists() else None, gun)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            hata = [f"okunamadı: {type(e).__name__}: {e}"]
        print(f"{'✗' if hata else '✓'} {yol}" + "".join(f"\n   - {x}" for x in hata))
        kotu += bool(hata)
    return 1 if kotu or len(sys.argv) < 2 else 0


if __name__ == "__main__":
    sys.exit(main())
