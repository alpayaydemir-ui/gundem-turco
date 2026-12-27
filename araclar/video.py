"""Bölümü (JSON + sahne sesleri) 1080×1920 dikey videoya çizer. Grafikler kodla çizilir; tek fotoğraf kaynağı lisanslı lider kütüphanesidir (portre.py).
"Kim Ne Dedi?" sahneleri, geçiş ve ses efektleri: canli.py

Yazılar YouTube'un kendi düğmelerinin altında kalmasın diye içerik y 150–1420 arasında, alt yarıda x < 896 tutulur.
"""
import math
import re
import subprocess
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import okunus
import portre

W, H, FPS = 1080, 1920, 30
SOL, GEN, DAR = 64, 952, 824            # sol kenar, üst bölüm genişliği, düğmelerin yanındaki genişlik
YAZI = Path(__file__).resolve().parent.parent / "varliklar" / "yazi"
KOYU, KART, BEYAZ, SOLUK, TURKUAZ, MERCAN, KEHRIBAR, YESIL, KAGIT = "#0A141F", "#13222F", "#F6F3EC", "#8DA3AF", "#1FD1C3", "#FF6257", "#FFC145", "#9BE15D", "#F3EEE2"
RENK = {"dunya": KEHRIBAR, "rakam": TURKUAZ, "skor": YESIL, "karar": "#B8A1FF", "soz": "#8FC7FF"}
DIZI_AD = {"dunya": "DÜNYA TÜRKİYE'Yİ NASIL YAZDI?", "rakam": "RAKAMLA TÜRKİYE", "skor": "SKOR MASASI", "karar": "BUGÜN NE KARAR ALINDI?", "soz": "KİM NE DEDİ?"}
UYARI = {"dunya": "Haberler kısaltılarak aktarılmıştır; görüşler kaynaklara aittir.", "rakam": "Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.", "skor": "Bilgilendirme amaçlıdır; veriler yayın günündeki durumdur.", "karar": "Bilgilendirme amaçlıdır; hukuki danışmanlık değildir.", "soz": "Sözler sahiplerine aittir; kaynaklar açıklamada."}
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def buyut(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def tarih(iso, yil=True):
    d = date.fromisoformat(iso)
    return f"{d.day} {AY[d.month - 1]}" + (f" {d.year}" if yil else "")


def tr(x, k=2):
    return f"{x:,.{k}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


@lru_cache(None)
def font(boy, kalin=True, agirlik=500):
    if kalin:
        return ImageFont.truetype(str(YAZI / "ArchivoBlack-Regular.ttf"), boy)
    f = ImageFont.truetype(str(YAZI / "SpaceGrotesk.ttf"), boy)
    f.set_variation_by_axes([agirlik])
    return f


def sar(metin, f, en):
    satir, out = "", []
    for k in metin.split():
        if satir and f.getlength(f"{satir} {k}") > en:
            out.append(satir)
            satir = k
        else:
            satir = f"{satir} {k}".strip()
    return out + [satir] if satir else out


@lru_cache(4096)
def _sigdir(metin, en, boy_ust, azami, en_kucuk=34, **k):
    """Kutuya sığan en büyük yazı: (font, satırlar)."""
    for b in range(azami, en_kucuk - 1, -4):
        f = font(b, **k)
        s = sar(metin, f, en)
        if len(s) * b * 1.16 <= boy_ust and all(f.getlength(x) <= en for x in s):
            return f, s
    raise ValueError(f"yazı kutuya sığmıyor: {metin[:60]}")


def sigdir(metin, en, boy_ust, azami, en_kucuk=34, **k):
    f, s = _sigdir(metin, en, boy_ust, azami, en_kucuk, **k)
    return f, list(s)


def ease(p):
    p = min(1.0, max(0.0, p))
    return 1 - (1 - p) ** 3


class Sahne:
    """Katmanlar: (görsel, x, y, başlangıç sn, giriş) ve her karede çalışan çizim işlevleri."""

    def __init__(self, sure):
        self.sure, self.konusma, self.katman, self.resim, self.canli = sure, sure, [], [], []

    def koy(self, im, x, y, t=0.0, giris="yukari"):
        self.katman.append((im, int(x), int(y), t, giris))

    def yazi(self, metin, x, y, f, renk=BEYAZ, t=0.0, giris="yukari", hiza="sol"):
        k = f.getbbox(metin)
        im = Image.new("RGBA", (max(1, k[2] + 8), max(1, k[3] + 12)))
        ImageDraw.Draw(im).text((0, 0), metin, font=f, fill=renk)
        en = f.getlength(metin)
        self.koy(im, x - (en if hiza == "sag" else en / 2 if hiza == "orta" else 0), y, t, giris)
        return en

    def blok(self, metin, x, y, en, boy, azami, renk=BEYAZ, t=0.0, adim=0.09, vurgu=None, vurgu_renk=TURKUAZ, **k):
        """Kelime kelime gelen başlık; vurgu geçen kelimeler renkli. Alt sınırı döndürür."""
        f, satirlar = sigdir(metin, en, boy, azami, **k)
        v, i = set((vurgu or "").split()), 0
        for n, s in enumerate(satirlar):
            sx = x
            for w in s.split():
                self.yazi(w, sx, y + n * f.size * 1.14, f, vurgu_renk if w in v else renk, t + i * adim)
                sx += f.getlength(w + " ")
                i += 1
        return y + len(satirlar) * f.size * 1.14

    def ciz(self, kare, t):
        for im, x, y, t0, giris in self.katman:
            if t < t0:
                continue
            p = ease((t - t0) / 0.35)
            if p >= 1:
                kare.paste(im, (x, y), im)
                continue
            if giris == "sil":
                g = im.crop((0, 0, max(1, int(im.width * p)), im.height))
                kare.paste(g, (x, y), g)
                continue
            dx, dy = (int((1 - p) * 90), 0) if giris == "sagdan" else (0, int((1 - p) * 46))
            kare.paste(im, (x + dx, y + dy), im.getchannel("A").point(lambda a, p=p: int(a * p)))
        for f in self.resim:      # kareye görsel yapıştıranlar
            f(kare, t)
        for f in self.canli:
            f(ImageDraw.Draw(kare), t)


def kutu(en, boy, renk=KART, r=28, kenar=None):
    if boy < 8 or en < 12:
        return Image.new("RGBA", (int(en), int(boy)), renk)
    im = Image.new("RGBA", (int(en) * 2, int(boy) * 2))
    ImageDraw.Draw(im).rounded_rectangle((2, 2, en * 2 - 3, boy * 2 - 3), r * 2, fill=renk, outline=kenar, width=4 if kenar else 0)
    return im.resize((int(en), int(boy)), Image.LANCZOS)


# ── sahneler ──
def kapak(S, s, b, veri, renk):
    alt = S.blok(buyut(s["baslik"]), SOL, 300, GEN, 560, 128, t=-0.35, adim=0.07, vurgu=buyut(s.get("vurgu", "")), vurgu_renk=renk)
    if s.get("buyuk"):
        f, _ = sigdir(s["buyuk"], DAR, 260, 220)
        S.yazi(s["buyuk"], SOL - 6, alt + 40, f, renk, 0.45)
        alt += 40 + f.size * 1.15
    if s.get("alt"):
        for n, x in enumerate(sar(s["alt"], font(46, False, 500), DAR)):
            S.yazi(x, SOL, alt + 26 + n * 58, font(46, False, 500), SOLUK, 0.9 + n * 0.1)


# Dizinin çizimi: bütün video boyunca y > 1470'te döner (telefonda YouTube yazılarının arkası, bilgisayarda dolu zemin)
def kure(renk):
    cx, cy, r = 540, 2010, 520

    def ciz(d, t):
        for e in range(-10, 81, 10):
            for a in range(0, 360, 8):
                u, n = math.radians(a + t * 9), math.radians(e)
                x, z = math.cos(n) * math.sin(u), math.cos(n) * math.cos(u)
                if z > 0:
                    k, px, py = 1.5 + 3.5 * z, cx + r * x, cy - r * math.sin(n + 0.25)
                    d.ellipse((px - k, py - k, px + k, py + k), fill="#5F5B43" if z > .6 else "#2C3A40")
        hx, hy = cx + 60, cy - 330
        for i, (x0, y0) in enumerate(((130, 1760), (330, 1590), (905, 1690), (760, 1560))):      # Türkiye'ye gelen yaylar
            p = ease(((t - i * 0.7) % 6) / 1.4)
            n = [(x0 + (hx - x0) * q / 24, y0 + (hy - y0) * q / 24 - 110 * math.sin(math.pi * q / 24)) for q in range(int(24 * p) + 1)]
            if len(n) > 1:
                d.line(n, fill="#A98434", width=4, joint="curve")
        k = 12 + 4 * math.sin(t * 5)
        d.ellipse((hx - k, hy - k, hx + k, hy + k), fill=MERCAN)
    return ciz


def sutunlar(renk):
    def ciz(d, t):
        for i in range(10):
            h = max(24, (70 + 30 * i + 34 * math.sin(i * 1.9 + t * 1.3)) * ease((t - i * 0.07) / 0.8))
            d.rounded_rectangle((SOL + i * 97, 1930 - h, SOL + i * 97 + 72, 1960), 12, fill="#178F88" if i == 9 else "#16303B")
    return ciz


def saha(renk):
    def ciz(d, t):
        c, x0, y0, x1, y1 = "#24402F", SOL, 1500, W - SOL, 1960
        d.rounded_rectangle((x0, y0, x1, y1), 18, outline=c, width=6)
        m, o = W / 2, (y0 + y1) / 2
        d.line((m, y0, m, y1), fill=c, width=6)
        d.ellipse((m - 90, o - 90, m + 90, o + 90), outline=c, width=6)
        d.rectangle((x0, o - 120, x0 + 140, o + 120), outline=c, width=6)
        d.rectangle((x1 - 140, o - 120, x1, o + 120), outline=c, width=6)
        q, yon = (t * 0.3) % 1, int(t * 0.3) % 2
        for i in range(12, -1, -1):                                                   # topun izi
            a = max(0.0, q - i * 0.014)
            a = 1 - a if yon else a
            x, y, k = x0 + 60 + (x1 - x0 - 120) * a, o + 110 - 700 * a * (1 - a), 18 - i * 1.3
            d.ellipse((x - k, y - k, x + k, y + k), fill="#D9DED2" if i == 0 else "#5E8A3C" if i < 5 else "#2F4F2C")
    return ciz


def belge(renk):
    def ciz(d, t):
        x, y = 300, 1500 + (1 - ease(t / 0.7)) * 420
        d.rounded_rectangle((x, y, x + 480, y + 520), 16, fill="#2A3442")
        d.rectangle((x + 160, y + 46, x + 320, y + 58), fill="#5B6779")
        for i in range(9):
            q = ease(((t - 0.4 - i * 0.2) % 9) / 0.6) if t > 0.4 + i * 0.2 else 0
            if q > 0:
                d.rounded_rectangle((x + 50, y + 96 + i * 36, x + 50 + (380 if i % 3 != 2 else 230) * q, y + 106 + i * 36), 5, fill="#465364")
        m = ease((t - 1.6) / 0.25)
        if m > 0:                                                                    # mühür
            r = 64 + 120 * (1 - m)
            d.ellipse((x + 390 - r, y + 250 - r, x + 390 + r, y + 250 + r), outline="#8F7DCB", width=10)
            d.line(((x + 360, y + 250), (x + 383, y + 274), (x + 424, y + 226)), fill="#8F7DCB", width=12, joint="curve")
    return ciz


def balonlar(renk):
    def ciz(d, t):
        for i, (x, y, en, boy, sol) in enumerate(((SOL, 1500, 430, 150, True), (586, 1570, 430, 170, False), (150, 1720, 480, 170, True))):
            p = ease((t - 0.2 - i * 0.5) / 0.5)
            if p <= 0:
                continue
            y += (1 - p) * 120 + 6 * math.sin(t * 1.4 + i * 2)
            c = "#24405A" if i == 1 else "#1B2F42"
            d.rounded_rectangle((x, y, x + en, y + boy), 44, fill=c)
            k = x + 80 if sol else x + en - 80
            d.polygon(((k - 26, y + boy - 4), (k + 26, y + boy - 4), (k - 40 if sol else k + 40, y + boy + 44)), fill=c)
            for n in range(3):                                                       # yazıyor noktaları
                r = 11 + 4 * math.sin(t * 5 - n * 0.9 + i)
                d.ellipse((x + en / 2 - 60 + n * 60 - r, y + boy / 2 - r, x + en / 2 - 60 + n * 60 + r, y + boy / 2 + r), fill="#6C93B5")
    return ciz


RESIM = {"dunya": kure, "rakam": sutunlar, "skor": saha, "karar": belge, "soz": balonlar}


def haber(S, s, b, veri, renk):
    k = b["kaynaklar"][s["kaynak"]]
    kisi = s.get("kisi") if s.get("kisi") in portre.KUNYE else None      # haberin öznesi: gazete fotoğrafı
    f, satir = sigdir(s["baslik"], GEN - 110 - (300 if kisi else 0), 520, 78)
    boy = max(300 + len(satir) * f.size * 1.2, 660 if kisi else 0)
    S.koy(kutu(GEN, boy, KAGIT, 18), SOL, 300, 0, "sagdan")
    fk, _ = sigdir(k["ad"], GEN - 110, 90, 68)
    S.yazi(k["ad"], SOL + 54, 334, fk, "#16212B", 0.12)
    S.yazi(" · ".join(x for x in (k.get("ulke"), tarih(k["tarih"])) if x), SOL + 54, 424, font(34, False, 500), "#5C6B74", 0.25)
    S.koy(kutu(GEN - 108, 5, "#16212B", 1), SOL + 54, 486, 0.3, "sil")
    v = set(s.get("vurgu", "").split())
    for n, x in enumerate(satir):
        sx, y = SOL + 54, 530 + n * f.size * 1.2
        for w in x.split():
            en = f.getlength(w)
            if w.strip(".,:;") in v or w in v:
                S.koy(kutu(en + 16, f.size * 1.02, renk, 6), sx - 8, y + f.size * 0.12, 1.0 + 0.12 * n, "sil")
            S.yazi(w, sx, y, f, "#16212B", 0.4 + 0.1 * n)
            sx += f.getlength(w + " ")
    if kisi:
        import canli
        S.koy(canli.foto(kisi, 270, 350, 0.40).convert("RGBA"), SOL + GEN - 54 - 270, 512, 0.35, "sagdan")
        S.yazi(f"Arşiv · {portre.KUNYE[kisi]['yazar'][:22]}", SOL + GEN - 54 - 270, 868, font(20, False, 500), "#7B878D", 0.6)
    y = 300 + boy
    if k.get("ulke") != "Türkiye":
        S.yazi("Başlık Türkçeye uyarlanmıştır", SOL + 54, y - 62, font(28, False, 500), "#7B878D", 0.6)
    if s.get("not"):
        ff, st = sigdir(s["not"], DAR - 40, 1150 - y, 50, 32, kalin=False, agirlik=600)
        t0 = min(1.6, S.sure * 0.35)
        S.koy(kutu(8, len(st) * ff.size * 1.25, renk, 3), SOL, y + 44, t0, "sil")
        for n, x in enumerate(st):
            S.yazi(x, SOL + 34, y + 38 + n * ff.size * 1.25, ff, BEYAZ, t0 + 0.12 * n)


def alinti(S, s, b, veri, renk):
    """Bütün partilerde aynı kart: renk, amblem ve fotoğraf yok."""
    k = b["kaynaklar"][s["kaynak"]]
    S.yazi("“", SOL - 8, 262, font(230), renk, 0)
    f, st = sigdir(s["alinti"], GEN, 520, 84, 44)
    y, i, adim = 440, 0, min(0.12, S.sure * 0.4 / len(s["alinti"].split()))
    for n, x in enumerate(st):
        sx = SOL
        for w in x.split():
            S.yazi(w, sx, y + n * f.size * 1.2, f, BEYAZ, 0.15 + i * adim)
            sx += f.getlength(w + " ")
            i += 1
    y += len(st) * f.size * 1.2 + 40
    S.koy(kutu(120, 7, renk, 3), SOL, y, 0.1, "sil")
    fk, _ = sigdir(s["kisi"], DAR, 80, 58, 40)
    S.yazi(s["kisi"], SOL, y + 26, fk, renk, 0.15)
    fg, _ = sigdir(s["gorev"], DAR, 56, 40, 28, kalin=False, agirlik=600)
    S.yazi(s["gorev"], SOL, y + 104, fg, BEYAZ, 0.25)
    S.yazi(" · ".join(x for x in (s.get("yer"), tarih(s.get("gun", k["tarih"])), k["ad"]) if x), SOL, y + 158, font(32, False, 500), SOLUK, 0.35)


def sayi(S, s, b, veri, renk):
    S.blok(s["etiket"], SOL, 300, GEN, 180, 62, SOLUK, adim=0.05)
    deger = str(s["deger"])
    f, _ = sigdir(deger, GEN, 340, 300)
    m = [x for x in re.finditer(okunus.SAYI, deger)]
    if len(m) == 1:                                                                   # sayı sıfırdan hedefe sayar
        h, k = float(m[0][0].replace(".", "").replace(",", ".")), len(m[0][0].partition(",")[2])

        def say(d, t):
            x = h * ease(t / 0.9)
            d.text((SOL - 6, 500), deger[:m[0].start()] + (tr(x, k) if "." in m[0][0] or h < 1000 else tr(x, k).replace(".", "")) + deger[m[0].end():], font=f, fill=renk)
        S.canli.append(say)
    else:
        S.yazi(deger, SOL - 6, 500, f, renk, 0.1)
    y = 500 + f.size * 1.25
    if s.get("birim"):
        S.yazi(s["birim"], SOL, y, font(58, False, 700), BEYAZ, 0.6)
        y += 90
    if s.get("alt"):
        ff, st = sigdir(s["alt"], DAR, 1150 - y, 54, 34, kalin=False, agirlik=500)
        for n, x in enumerate(st):
            S.yazi(x, SOL, y + 20 + n * ff.size * 1.25, ff, SOLUK, min(1.3, S.sure * 0.3) + 0.12 * n)


def grafik(S, s, b, veri, renk):
    k = veri["kur"][s["seri"]]
    v = [x for _, x in k["seri"]]
    ad = {"usd": "ABD doları", "eur": "Euro"}[s["seri"]]
    S.blok(s.get("baslik", f"{ad} / TL"), SOL, 290, GEN, 150, 64)
    S.yazi(f"{tarih(k['seri'][0][0])} – {tarih(k['seri'][-1][0])} · TCMB gösterge satış kuru", SOL, 440, font(32, False, 500), SOLUK, 0.2)
    x0, y0, x1, y1 = SOL, 560, SOL + 800, 1090
    lo, hi = min(v), max(v)
    pay = (hi - lo) * 0.12 or 1
    lo, hi = lo - pay, hi + pay
    n = [(x0 + (x1 - x0) * i / (len(v) - 1), y1 - (y1 - y0) * (q - lo) / (hi - lo)) for i, q in enumerate(v)]
    for q in np.linspace(lo + pay, hi - pay, 3):
        y = y1 - (y1 - y0) * (q - lo) / (hi - lo)
        S.koy(kutu(x1 - x0, 2, "#23384A", 1), x0, y, 0.1, "sil")
        S.yazi(tr(q), x1 + 22, y - 20, font(32, False, 500), SOLUK, 0.3)
    sure = max(1.2, min(S.sure * 0.7, 4.5))

    def ciz(d, t):
        p = ease(t / sure) * (len(n) - 1)
        i = int(p)
        uc = n[i] if i >= len(n) - 1 else (n[i][0] + (n[i + 1][0] - n[i][0]) * (p - i), n[i][1] + (n[i + 1][1] - n[i][1]) * (p - i))
        d.line([*n[:i + 1], uc], fill=renk, width=9, joint="curve")
        r = 15 + 3 * math.sin(t * 6)
        d.ellipse((uc[0] - r, uc[1] - r, uc[0] + r, uc[1] + r), fill=BEYAZ)
        yaz, f = f"{tr(v[min(i, len(v) - 1)])} TL", font(54)
        en = f.getlength(yaz)
        d.text((min(max(x0, uc[0] - en / 2), x1 - en), uc[1] - 100), yaz, font=f, fill=BEYAZ)
    S.canli.append(ciz)


def tablo(S, s, b, veri, renk):
    l, adet = veri["lig"], min(int(s.get("adet", 6)), 8)
    vur = set(s.get("vurgu") or [])
    S.blok(s.get("baslik", f"Süper Lig · {l['hafta']}. hafta sonu"), SOL, 290, GEN, 90, 60)
    for x, y in (("O", 660), ("AV", 780), ("P", 920)):
        S.yazi(x, y, 400, font(32, False, 700), SOLUK, 0.1, hiza="orta")
    adim = min(0.45, S.sure * 0.6 / adet)
    for i, p in enumerate(l["puan"][:adet]):
        y, t, one = 452 + i * 92, 0.15 + i * adim, p["takim"] in vur
        S.koy(kutu(GEN, 82, renk if one else KART, 16), SOL, y, t, "sagdan")
        c = KOYU if one else BEYAZ
        S.yazi(str(p["sira"]), SOL + 44, y + 14, font(42), c if one else renk, t + 0.05, hiza="orta")
        S.yazi(p["takim"], SOL + 96, y + 14, font(44, False, 700), c, t + 0.05)
        for d, x in ((p["o"], 660), (f"{p['av']:+d}".replace("-", "–"), 780)):
            S.yazi(str(d), x, y + 18, font(38, False, 500), c, t + 0.05, hiza="orta")
        S.yazi(str(p["p"]), 920, y + 12, font(46), c, t + 0.05, hiza="orta")


def skor(S, s, b, veri, renk):
    gelecek = s.get("hangi") == "siradaki"
    maclar = veri["lig"]["siradaki" if gelecek else "son"]
    if s.get("takimlar"):
        maclar = [m for m in maclar if {m["ev"], m["dep"]} & set(s["takimlar"])]
    maclar = maclar[:9 if len(maclar) > 5 else 5]
    sik = 88 if len(maclar) > 5 else 150
    S.blok(s.get("baslik", "Sıradaki maçlar" if gelecek else f"{veri['lig']['hafta']}. hafta sonuçları"), SOL, 290, GEN, 90, 60)
    adim = min(0.5, S.sure * 0.6 / max(1, len(maclar)))
    for i, m in enumerate(maclar):
        y, t = 410 + i * sik, 0.1 + i * adim
        S.koy(kutu(GEN, sik - 12, KART, 16), SOL, y, t, "sagdan")
        o, b_ = y + (sik - 12) / 2 - 27, font(38, False, 700)
        kazanan = None if gelecek or m["skor"][0] == m["skor"][1] else "ev" if m["skor"][0] > m["skor"][1] else "dep"
        S.yazi(m["ev"], 432, o, b_, BEYAZ if kazanan != "dep" else SOLUK, t + 0.05, hiza="sag")
        S.yazi(m["dep"], 648, o, b_, BEYAZ if kazanan != "ev" else SOLUK, t + 0.05)
        if gelecek:
            S.yazi(tarih(m["gun"], False), 540, o - 16, font(28, False, 700), renk, t + 0.1, hiza="orta")
            S.yazi(m["saat"], 540, o + 20, font(28, False, 500), SOLUK, t + 0.1, hiza="orta")
        else:
            S.yazi(f"{m['skor'][0]}–{m['skor'][1]}", 540, o - 6, font(48), renk, t + 0.1, hiza="orta")


def cubuk(S, s, b, veri, renk):
    S.blok(s["etiket"], SOL, 290, GEN, 160, 60)
    en_buyuk = max(abs(float(r[1])) for r in s["satirlar"]) or 1
    adim, sik = min(0.6, S.sure * 0.5 / len(s["satirlar"])), min(220, 660 // len(s["satirlar"][:5]))
    for i, r in enumerate(s["satirlar"][:5]):
        y, t0, son = 490 + i * sik, 0.2 + i * adim, float(r[1])
        S.yazi(r[0], SOL, y, font(42, False, 600), BEYAZ, t0)

        def ciz(d, t, y=y, t0=t0, son=son, yaz=str(r[2])):
            if t < t0:
                return
            p = ease((t - t0) / 0.8)
            c = MERCAN if son < 0 else renk
            d.rounded_rectangle((SOL, y + 58, SOL + max(14, 600 * abs(son) / en_buyuk * p), y + 104), 12, fill=c)
            d.text((SOL + max(14, 600 * abs(son) / en_buyuk * p) + 22, y + 52), yaz, font=font(44), fill=BEYAZ)
        S.canli.append(ciz)


def baglam(S, s, b, veri, renk):
    S.koy(kutu(330, 64, renk, 14), SOL, 300, 0, "sil")
    S.yazi("NEDEN ÖNEMLİ?", SOL + 165, 313, font(33), KOYU, 0.1, hiza="orta")
    alt = S.blok(s["baslik"], SOL, 400, GEN, 330, 92, t=0.15, vurgu=s.get("vurgu"), vurgu_renk=renk)
    f, st = sigdir(s["metin"], DAR - 40, 1140 - alt, 54, 34, kalin=False, agirlik=500)
    t0 = min(1.1, S.sure * 0.25)
    S.koy(kutu(8, len(st) * f.size * 1.28, renk, 3), SOL, alt + 40, t0, "sil")
    for n, x in enumerate(st):
        S.yazi(x, SOL + 36, alt + 36 + n * f.size * 1.28, f, BEYAZ, t0 + n * 0.25)


def kapanis(S, s, b, veri, renk):
    S.yazi("GÜNDEM", SOL, 330, font(150), BEYAZ, 0)
    S.yazi("TURCO", SOL, 490, font(150), renk, 0.12)
    S.yazi("Kaynaklar", SOL, 720, font(40, False, 700), SOLUK, 0.3)
    for i, a in enumerate(dict.fromkeys(k["ad"] for k in b["kaynaklar"][:6])):
        S.yazi(a, SOL, 780 + i * 60, font(46, False, 600), BEYAZ, 0.35 + i * 0.12)
    S.yazi("Bağlantılar açıklamada", SOL, 1160, font(38, False, 500), SOLUK, 0.8)


CIZ = {"kapak": kapak, "haber": haber, "alinti": alinti, "sayi": sayi, "grafik": grafik, "tablo": tablo, "skor": skor, "cubuk": cubuk, "baglam": baglam, "kapanis": kapanis}


# ── ortak katman ──
@lru_cache(8)
def zemin(renk):
    """Yavaş kayan büyük halkalı zemin (kareden geniş çizilir, her karede farklı yerinden kesilir)."""
    y, x = np.mgrid[0:(H + 200) // 2, 0:(W + 200) // 2].astype(np.float32) * 2
    r = np.hypot(x - 1180, y - 420)
    halka = np.clip(1 - np.abs((r % 190) - 95) / 3.0, 0, 1) * np.clip(1 - r / 1700, 0, 1) * 0.10
    isik = np.clip(1 - np.hypot(x - 1100, y - 250) / 1300, 0, 1) ** 2 * 0.20
    ana, vurgu = (np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32) for c in (KOYU, renk))
    k = (halka + isik)[..., None]
    k += (np.random.default_rng(1).random(k.shape, np.float32) - 0.5) / 128                # bantlaşmayı önler
    return Image.fromarray(np.clip(ana * (1 - k) + vurgu * k, 0, 255).astype(np.uint8)).resize((W + 200, H + 200), Image.BILINEAR)


def altyazi(soz, kelime, azami=26):
    """Sözü kısa parçalara böler. kelime: sözün kelime zamanları → [(başlangıç, bitiş, [(başlangıç, bitiş, kelime)])]"""
    parca = []
    for cumle in re.findall(r".+?(?:[!?:;]|(?<!\d)\.|\d\.(?=\s+[A-ZÇĞİÖŞÜ]|$))(?=\s|$)|.+$", soz):
        kalan = cumle.split()
        for n in range(math.ceil(len(cumle.strip()) / azami), 0, -1):       # eşit uzunlukta parçalar: sona tek kelime kalmaz
            hedef, simdi = len(" ".join(kalan)) / n, []
            while kalan and (not simdi or n == 1 or len(" ".join(simdi + kalan[:1])) <= min(hedef + 4, azami + 4)):
                simdi.append(kalan.pop(0))
            if simdi:
                parca.append(len(simdi))
    out, i = [], 0
    for n in parca:
        k = kelime[i:i + n]
        out.append([k[0][0] if i else 0.0, k[-1][1] + 0.3, k])
        i += n
    for a, b in zip(out, out[1:]):
        a[1] = b[0]
    return [tuple(x) for x in out]


def olustur(b, veri, sureler, ses, cikti, kareler=()):
    """sureler: sahne başına (toplam, konuşma[, kelime zamanları]) sn. kareler: yalnız bu saniyeleri PNG yazar (ön izleme)."""
    import canli
    renk, lider = RENK[b["dizi"]], b["dizi"] == "soz"
    sahneler, zaman, alt, t = [], [], [], 0.0
    for s, sure in zip([*b["sahneler"], {"tip": "kapanis", "soz": b["kapanis_soz"]}], sureler, strict=True):
        S = Sahne(sure[0])
        S.konusma, S.kelime = sure[1], canli.soz_zamani(s["soz"], sure)
        (canli.CIZ if lider and s["tip"] in canli.CIZ else CIZ)[s["tip"]](S, s, b, veri, renk)
        sahneler.append(S)
        zaman.append(t)
        if lider and s["tip"] == "alinti" and (g := canli.giris_sozu(s)) is not None:       # alıntının kendisi balonda okunur
            n = altyazi(g, S.kelime[:len(g.split())]) if g else []
            alt += [(t + a, t + min(o, S.alinti_ani), [(t + x, t + y, w) for x, y, w in k]) for a, o, k in n]
        elif s["tip"] != "kapanis":
            alt += [(t + a, t + o, [(t + x, t + y, w) for x, y, w in k]) for a, o, k in altyazi(s["soz"], S.kelime)]
        t += sure[0]
    toplam, z = t, zemin(renk)
    resim = canli.dalga(renk, canli.zarf(ses, t)) if lider else RESIM[b["dizi"]](renk)
    zeminler = [zemin(canli.PALET[canli.sozler(b).index(s) % 4]) if lider and s["tip"] == "alinti" else z for s in b["sahneler"]] + [z]      # her liderde başka renk
    ust = Sahne(1)
    ust.yazi(DIZI_AD[b["dizi"]], SOL, 196, font(34), renk)
    ust.yazi(tarih(b["tarih"]), SOL, 240, font(30, False, 500), SOLUK)
    ust.yazi(UYARI[b["dizi"]], SOL, 1384, font(26, False, 500), "#6F8591")
    ust.yazi("Seslendirme: yapay zekâ", SOL, 1418, font(26, False, 500), "#6F8591")

    def kare(t):
        i = max(j for j, x in enumerate(zaman) if x <= t + 1e-6)
        ox, oy = int(100 + 90 * math.sin(t * 0.16)), int(100 + 90 * math.cos(t * 0.13))
        k = zeminler[i].crop((ox, oy, ox + W, oy + H))
        resim(ImageDraw.Draw(k), t)
        ust.ciz(k, 9)
        sahneler[i].ciz(k, t - zaman[i])
        d, n = ImageDraw.Draw(k), len(sahneler)
        for j, x in enumerate(zaman[1:], 1):                                          # sahne geçişi: eğik renk perdesi
            u = (t - x + 0.17) / 0.34
            if 0 < u < 1:
                a = W + 100 - u * (W * 2.25 + 300)
                r = canli.PALET[(j - 1) % 4] if lider and j < n - 2 else renk
                for q, c in ((0, r), (60, KOYU), (100, r)):
                    d.polygon(((a + q + 80, 0), (a + W * 1.25 + 80, 0), (a + W * 1.25 - 80, H), (a + q - 80, H)), fill=c)
        en = (GEN - 10 * (n - 1)) / n
        for j in range(n):
            x, p = SOL + j * (en + 10), min(1, max(0, (t - zaman[j]) / sahneler[j].sure))
            d.rounded_rectangle((x, 156, x + en, 164), 4, fill="#2A3B48")
            if p > 0:
                d.rounded_rectangle((x, 156, x + max(8, en * p), 164), 4, fill=BEYAZ)
        for a, o, m in alt:
            if a <= t < o and sahneler[i] is not sahneler[-1]:
                f, st = sigdir(" ".join(w for *_, w in m), DAR - 60, 80, 56, 30, kalin=False, agirlik=700)
                ge = f.getlength(st[0])
                d.rounded_rectangle((SOL, 1262, SOL + ge + 56, 1352), 20, fill=BEYAZ)
                x, y = SOL + 28, 1262 + (90 - f.size * 1.28) / 2
                for a2, o2, w in m:                            # okunan kelime renklenir
                    if a2 <= t < o2:
                        d.rounded_rectangle((x - 7, y + 2, x + f.getlength(w) + 7, y + f.size * 1.24), 10, fill=renk)
                    d.text((x, y), w, font=f, fill=KOYU)
                    x += f.getlength(w + " ")
        return k

    if kareler:
        for q in kareler:
            kare(min(q, toplam - 0.05)).save(f"{cikti}-{q:05.1f}.png")
        return toplam
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(ses),
                          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(cikti)],
                         stdin=subprocess.PIPE)
    for n in range(int(toplam * FPS)):
        p.stdin.write(kare(n / FPS).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg hata verdi")
    return toplam
