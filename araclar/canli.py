"""Canlı anlatım: "Kim Ne Dedi?" sahneleri, konu çizimleri, sesle oynayan dalga, sahne geçişi ve kodla üretilen ses efektleri.

Düzen: ilk karede yüzler ve soru; her sahnede 2–3 saniyede bir değişim (fotoğraf gelir → küçülür → konu çizimi ve konuşma balonu açılır → vurucu söz işaretlenir);
okunan kelime renklenir; sonda izleyiciye soru. Renkler sıra numarasına göredir, parti rengi ve amblemi kullanılmaz.
"""
import math
import wave
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

import okunus
import portre
import suzgec
import video as v

PALET = ("#1FD1C3", "#FFC145", "#B8A1FF", "#FF8A7A")
MUREKKEP, SILIK = "#16212B", "#A3ABA9"


# ── zamanlama ──
def kelimeler(metin, t0, t1):
    """Okunuş uzunluğuna göre kelime zamanları: [(başlangıç, bitiş, kelime)]"""
    k = metin.split()
    a = [len(okunus.oku(w)) + 2 + (9 if w[-1] in ".!?:;" else 4 if w[-1] == "," else 0) for w in k]
    out, t = [], t0
    for w, x in zip(k, a):
        d = (t1 - t0) * x / sum(a)
        out.append((t, t + d, w))
        t += d
    return out


def giris_sozu(s):
    """Anlatımda alıntıdan önceki söz ("Bahçeli barış çağrısı yaptı:"); alıntı anlatımda aynen geçmiyorsa None."""
    k, hedef = s["soz"].split(), suzgec.harf(s["alinti"])
    for i in range(len(k)):
        if suzgec.harf(" ".join(k[i:])).startswith(hedef):
            return " ".join(k[:i])
    return None


def soz_zamani(soz, sure):
    """Sahnenin kelime zamanları: ses dinlenerek ölçüldüyse o, yoksa okunuş uzunluğundan tahmin. sure: (toplam, konuşma[, kelimeler])"""
    return sure[2] if len(sure) > 2 and sure[2] else kelimeler(soz, 0, sure[1])


def alinti_ani(s, kelime):
    g = giris_sozu(s)
    if g is None:
        return kelime[-1][1] * 0.35
    n = len(g.split())
    return kelime[n][0] if n else 0.0


def zarf(yol, sure):
    """Sesin kare kare yüksekliği (0–1); dosya yoksa ön izleme için salınım."""
    if not yol:
        return lambda t: 0.45 + 0.35 * math.sin(t * 7) * math.sin(t * 2.3)
    with wave.open(str(yol)) as w:
        hz, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    n = hz // v.FPS
    r = np.sqrt((x[: len(x) // n * n].reshape(-1, n) ** 2).mean(1))
    r = np.clip(r / (np.percentile(r, 92) + 1), 0, 1)
    r = np.convolve(r, [0.25, 0.5, 0.25], "same")
    return lambda t: float(r[min(len(r) - 1, max(0, int(t * v.FPS)))])


# ── parçalar ──
def karistir(a, b, p):
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return tuple(int(x + (y - x) * p) for x, y in zip(a, b))


def yay(p):
    """0→1, hedefi biraz aşıp yerine oturur."""
    p = min(1.0, max(0.0, p))
    return 1 + 2.4 * (p - 1) ** 3 + 1.4 * (p - 1) ** 2


@lru_cache(None)
def foto(kisi, en, boy, yakin=0.42, goz=0.42):
    """Yüz, kutunun `yakin` kadarını kaplayacak biçimde kırpılmış fotoğraf; kütüphanede yoksa baş harfli kutu."""
    if kisi not in portre.KUNYE:
        im = Image.new("RGB", (en, boy), v.KART)
        f, h = v.font(int(min(en, boy) * 0.4)), "".join(x[0] for x in kisi.split()[:1] + kisi.split()[-1:])
        ImageDraw.Draw(im).text((en / 2, boy / 2), h, font=f, fill=v.SOLUK, anchor="mm")
        return im
    k = portre.KUNYE[kisi]
    im = Image.open(portre.KLASOR / k["dosya"]).convert("RGB")
    fx, fy, fh = k["odak"]
    h = fh * im.height / yakin
    w = h * en / boy
    o = min(1.0, im.width / w, im.height / h)
    w, h = w * o, h * o
    x, y = min(max(0, fx * im.width - w / 2), im.width - w), min(max(0, fy * im.height - h * goz), im.height - h)
    return im.resize((en, boy), Image.LANCZOS, box=(x, y, x + w, y + h))


def polaroid(im, en, boy, zum, aci, renk, not_=""):
    """Çerçeveli fotoğraf; altında künye. zum: 1 → tamamı."""
    w, h = im.size
    cw, ch = w / zum, h / zum
    x, y = (w - cw) / 2, (h - ch) * 0.42
    k = Image.new("RGBA", (en + 56, boy + 86))
    d = ImageDraw.Draw(k)
    d.rectangle((26, 26, en + 54, boy + 84), fill=renk)
    d.rectangle((2, 2, en + 30, boy + 60), fill=v.BEYAZ)
    k.paste(im.resize((en, boy), Image.BILINEAR, box=(x, y, x + cw, y + ch)), (16, 16))
    if not_:
        d.text((18, boy + 24), not_, font=_not_yazi(not_, en), fill="#53626B")
    return k.rotate(aci, Image.BICUBIC, expand=True)


@lru_cache(None)
def _not_yazi(metin, en):
    return next((f for b in range(24, 11, -1) if (f := v.font(b, False, 600)).getlength(metin) <= en - 4), v.font(12, False, 600))


def yapistir(kare, im, cx, cy):
    kare.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


def kunye_notu(kisi):
    k = portre.KUNYE.get(kisi)
    return f"Arşiv · {k['yazar']}, {k['yil']}" if k else ""


# ── konu çizimleri: 960×840 tuvale çizilir, yarıya indirilir (yumuşak kenar) ──
def _ev(d, t, r):
    d.polygon(((150, 400), (480, 120), (810, 400)), fill="#D8644F")
    d.rectangle((640, 150, 710, 330), fill="#B24E3D")
    d.rectangle((210, 392, 750, 770), fill="#EADFC8")
    p = 0.5 * v.ease((t - 0.3) / 1.8)                                    # duvarın yarısı boyanır
    x = 210 + 540 * p
    d.rectangle((210, 392, x, 770), fill=r)
    for a in (270, 580):
        d.rounded_rectangle((a, 460, a + 110, 570), 10, fill="#23384A")
        d.line((a + 55, 460, a + 55, 570), fill="#EADFC8", width=8)
        d.line((a, 515, a + 110, 515), fill="#EADFC8", width=8)
    d.rounded_rectangle((430, 560, 530, 770), 10, fill="#7A4B32")
    y = 580 + 130 * math.sin(t * 4.5)                                     # boya rulosu
    d.rounded_rectangle((x - 34, y - 80, x + 34, y + 80), 22, fill="#F6F3EC")
    d.line(((x + 34, y), (x + 90, y), (x + 90, y + 90), (x + 60, y + 130)), fill="#8DA3AF", width=16, joint="curve")
    d.line((x + 60, y + 126, x + 40, y + 230), fill="#FFC145", width=34)


def _sandik(d, t, r):
    q = (t % 1.9) / 1.9
    y = 40 + 420 * v.ease(q * 1.5)
    if q < 0.8:                                                           # zarf yuvaya düşer
        d.rounded_rectangle((330, y, 630, y + 200), 12, fill="#F6F3EC")
        d.line(((330, y + 6), (480, y + 110), (630, y + 6)), fill="#B9C2C4", width=10, joint="curve")
        d.ellipse((455, y + 90, 505, y + 140), fill="#FF6257")
    d.rounded_rectangle((200, 440, 760, 780), 26, fill="#24506B")
    d.rounded_rectangle((165, 390, 795, 480), 22, fill="#2F6685")
    d.rounded_rectangle((300, 424, 660, 446), 10, fill="#0A141F")
    b = 1 + 0.12 * math.exp(-((q - 0.62) * 14) ** 2)
    c, h = (480, 630), 92 * b
    d.ellipse((c[0] - h, c[1] - h, c[0] + h, c[1] + h), fill=r)
    d.line(((c[0] - 44 * b, c[1] + 2), (c[0] - 10 * b, c[1] + 38 * b), (c[0] + 48 * b, c[1] - 34 * b)), fill="#0A141F", width=22, joint="curve")


def _pazar(d, t, r):
    z = lambda i: 14 * math.sin(t * 3.2 + i * 1.7) + 260 * (1 - yay((t - 0.1 - i * 0.16) / 0.45))      # noqa: E731
    y = z(0)
    d.rounded_rectangle((250, 190 + y, 330, 560 + y), 40, fill="#4FA85A")                              # salatalık
    for k in range(5):
        d.ellipse((276, 230 + k * 56 + y, 290, 244 + k * 56 + y), fill="#2F7A3D")
    y = z(1)
    d.polygon(((360, 270 + y), (480, 270 + y), (430, 600 + y)), fill="#FF9340")                        # havuç
    for a in (-34, 0, 34):
        d.line((420, 276 + y, 420 + a, 176 + y), fill="#4FA85A", width=20)
    y = z(2)
    d.ellipse((470, 290 + y, 640, 460 + y), fill="#E5483D")                                            # domates
    d.polygon(((555, 320 + y), (510, 286 + y), (548, 296 + y), (555, 262 + y), (566, 296 + y), (604, 286 + y)), fill="#2F7A3D")
    y = z(3)
    d.ellipse((620, 230 + y, 740, 540 + y), fill="#6B3F8F")                                            # patlıcan
    d.rounded_rectangle((655, 190 + y, 705, 262 + y), 14, fill="#4FA85A")
    d.polygon(((170, 470), (790, 470), (710, 790), (250, 790)), fill="#C98B4B")                        # file/sepet
    for k in range(1, 4):
        d.line((170 + 20 * k, 470 + 80 * k, 790 - 20 * k, 470 + 80 * k), fill="#A66E35", width=12)
    for k in range(1, 7):
        d.line((170 + 88 * k, 470, 250 + 65 * k, 790), fill="#A66E35", width=12)
    d.rounded_rectangle((140, 448, 820, 510), 26, fill="#E0A562")
    s, p = 26 * math.sin(t * 2.6), yay((t - 0.9) / 0.4)                                                 # yükselen fiyat etiketi
    if p > 0.05:
        x, y = 800 + s, 250 - 40 * v.ease((t - 1.2) / 2.5)
        d.line((800, 470, x, y + 90), fill="#F6F3EC", width=6)
        d.rounded_rectangle((x - 96 * p, y - 90 * p, x + 96 * p, y + 90 * p), 24, fill=r)
        d.polygon(((x, y - 62 * p), (x + 52 * p, y), (x + 20 * p, y), (x + 20 * p, y + 60 * p), (x - 20 * p, y + 60 * p), (x - 20 * p, y), (x - 52 * p, y)), fill="#0A141F")


def _baris(d, t, r):
    k, y = math.sin(t * 5.5), 26 * math.sin(t * 2.1)
    for i in range(3):                                                    # kanat rüzgârı
        a = (t * 1.1 + i / 3) % 1
        d.arc((60 - 60 * a, 300 + i * 120, 260 - 60 * a, 420 + i * 120), 100, 250, fill="#2E4A5E", width=10)
    d.polygon(((470, 470 + y), (430, 470 + y - 330 * k - 40), (560, 440 + y - 250 * k - 30), (650, 470 + y)), fill="#CBD6DA")
    d.polygon(((340, 520 + y), (120, 430 + y), (150, 540 + y), (110, 620 + y), (350, 600 + y)), fill="#E6ECEC")
    d.ellipse((290, 430 + y, 720, 650 + y), fill="#F6F3EC")
    d.ellipse((620, 340 + y, 780, 500 + y), fill="#F6F3EC")
    d.polygon(((640, 420 + y), (560, 520 + y), (700, 560 + y), (745, 470 + y)), fill="#F6F3EC")
    d.polygon(((770, 400 + y), (836, 424 + y), (770, 446 + y)), fill="#FF9340")
    d.ellipse((706, 392 + y, 730, 416 + y), fill="#16212B")
    d.polygon(((400, 500 + y), (300, 500 + y - 360 * k - 30), (420, 470 + y - 330 * k - 20), (520, 460 + y - 210 * k), (610, 520 + y)), fill="#FFFFFF")
    d.line(((820, 430 + y), (850, 520 + y), (840, 620 + y)), fill="#4FA85A", width=12, joint="curve")
    for i, (a, b) in enumerate(((800, 500), (872, 520), (806, 570), (876, 590), (830, 630))):
        d.ellipse((a - 30, b - 15 + y, a + 30, b + 15 + y), fill=r if i % 2 else "#4FA85A")


def _para(d, t, r):
    for i, n in enumerate((3, 5, 7)):
        for j in range(n):
            p = yay((t - 0.1 * i - 0.09 * j) / 0.35)
            if p > 0.02:
                x, y = 160 + i * 230, 720 - j * 58 - 300 * (1 - p)
                d.ellipse((x, y - 34, x + 200, y + 46), fill="#B8812A")
                d.ellipse((x, y - 50, x + 200, y + 30), fill="#FFC145")
                d.ellipse((x + 34, y - 36, x + 166, y + 16), outline="#B8812A", width=8)
    p = v.ease((t - 0.9) / 1.1)
    if p > 0.02:
        n = [(150, 470), (380, 360), (560, 400), (820, 130)]
        q = [(a[0] + (b[0] - a[0]) * min(1, max(0, p * 3 - i)), a[1] + (b[1] - a[1]) * min(1, max(0, p * 3 - i))) for i, (a, b) in enumerate(zip(n, n[1:]))]
        d.line([n[0], *q], fill=r, width=22, joint="curve")


def _adalet(d, t, r):
    a = 0.16 * math.sin(t * 1.8)
    d.rectangle((468, 170, 492, 720), fill="#D7DEE0")
    d.rounded_rectangle((330, 710, 630, 770), 20, fill="#D7DEE0")
    c, s = math.cos(a) * 290, math.sin(a) * 290
    d.line((480 - c, 220 - s, 480 + c, 220 + s), fill=r, width=26)
    d.ellipse((445, 185, 515, 255), fill="#F6F3EC")
    for k in (-1, 1):
        x, y = 480 + k * c, 220 + k * s
        d.line((x, y, x - 110, y + 260), fill="#8DA3AF", width=8)
        d.line((x, y, x + 110, y + 260), fill="#8DA3AF", width=8)
        d.pieslice((x - 135, y + 150, x + 135, y + 380), 0, 180, fill=r)


def _dunya(d, t, r):
    d.ellipse((190, 130, 770, 710), fill="#1C4A66")
    for i in range(6):
        w = 290 * math.cos((t * 0.7 + i * math.pi / 6) % math.pi)
        d.ellipse((480 - abs(w), 130, 480 + abs(w), 710), outline="#4C8FB0", width=8)
    for y in (-190, -95, 0, 95, 190):
        w = math.sqrt(290 ** 2 - y * y)
        d.line((480 - w, 420 + y, 480 + w, 420 + y), fill="#4C8FB0", width=8)
    a = t * 1.6
    x, y = 480 + 400 * math.cos(a), 420 + 150 * math.sin(a)
    d.arc((80, 270, 880, 570), 0, 360, fill="#8DA3AF", width=6)
    d.ellipse((x - 36, y - 36, x + 36, y + 36), fill=r)


def _guvenlik(d, t, r):
    b = 1 + 0.03 * math.sin(t * 4)
    n = [(480, 110), (770, 210), (750, 500), (480, 780), (210, 500), (190, 210)]
    d.polygon([(480 + (x - 480) * b, 440 + (y - 440) * b) for x, y in n], fill="#24506B")
    d.polygon([(480 + (x - 480) * 0.82, 440 + (y - 440) * 0.82) for x, y in n], fill=r)
    p = v.ease((t - 0.4) / 0.5)
    d.line(((360, 440), (360 + 90 * min(1, p * 2), 440 + 90 * min(1, p * 2))), fill="#0A141F", width=44)
    if p > 0.5:
        d.line(((440, 540), (440 + 180 * (p * 2 - 1), 540 - 210 * (p * 2 - 1))), fill="#0A141F", width=44)


def _saglik(d, t, r):
    b = 1 + 0.09 * max(0, math.sin(t * 6)) ** 3
    f = lambda x, y: (480 + (x - 480) * b, 440 + (y - 440) * b)       # noqa: E731
    d.ellipse((*f(190, 180), *f(500, 490)), fill="#FF6257")
    d.ellipse((*f(460, 180), *f(770, 490)), fill="#FF6257")
    d.polygon([f(218, 420), f(742, 420), f(480, 760)], fill="#FF6257")
    n = [(120, 440), (330, 440), (390, 300), (470, 590), (540, 400), (590, 440), (840, 440)]
    p = (t * 0.9 % 1.3) * 6
    q = [n[0]] + [(a[0] + (c[0] - a[0]) * min(1, max(0, p - i)), a[1] + (c[1] - a[1]) * min(1, max(0, p - i))) for i, (a, c) in enumerate(zip(n, n[1:])) if p > i]
    if len(q) > 1:
        d.line(q, fill="#F6F3EC", width=20, joint="curve")


def _okul(d, t, r):
    y = 14 * math.sin(t * 2.4)
    d.polygon(((290, 400 + y), (670, 400 + y), (670, 590 + y), (480, 670 + y), (290, 590 + y)), fill="#24506B")
    d.polygon(((480, 170 + y), (890, 350 + y), (480, 530 + y), (70, 350 + y)), fill=r)
    x = 800 + 30 * math.sin(t * 2.4)
    d.line(((480, 350 + y), (800, 390 + y), (x, 600 + y)), fill="#F6F3EC", width=12, joint="curve")
    d.ellipse((x - 26, 590 + y, x + 26, 680 + y), fill="#FFC145")


def _mikrofon(d, t, r):
    for i in range(3):
        a = (t * 0.8 + i / 3) % 1
        q = 180 + 260 * a
        d.arc((480 - q, 330 - q, 480 + q, 330 + q), 150, 390, fill=karistir(r, v.KOYU, a), width=14)
    d.rounded_rectangle((370, 120, 590, 520), 110, fill="#D7DEE0")
    for y in range(190, 430, 48):
        d.line((390, y, 570, y), fill="#8DA3AF", width=10)
    d.arc((300, 260, 660, 620), 0, 180, fill=r, width=26)
    d.line((480, 620, 480, 750), fill=r, width=26)
    d.rounded_rectangle((350, 736, 610, 776), 20, fill=r)


CIZIM = {"ev": _ev, "sandik": _sandik, "pazar": _pazar, "baris": _baris, "para": _para, "adalet": _adalet, "dunya": _dunya, "guvenlik": _guvenlik, "saglik": _saglik, "okul": _okul, "mikrofon": _mikrofon}


def konu(ad, t, renk, en=480):
    im = Image.new("RGBA", (960, 840))
    d = ImageDraw.Draw(im)
    if t > 0:
        d.ellipse((100, 40, 860, 800), fill=karistir(v.KOYU, renk, 0.20))
        CIZIM[ad if ad in CIZIM else "mikrofon"](d, t, renk)
    return im.resize((int(en), int(en * 0.875)), Image.LANCZOS)


# ── sahneler ──
def sozler(b):
    return [s for s in b["sahneler"] if s["tip"] == "alinti"]


def kapak(S, s, b, veri, renk):
    """İlk karede liderler yan yana: eğik şeritler sırayla yukarıdan ve aşağıdan girer."""
    S.blok(v.buyut(s["baslik"]), v.SOL, 292, v.GEN, 250, 104, t=-0.35, adim=0.05, vurgu=v.buyut(s.get("vurgu", "")), vurgu_renk=renk)
    L = sozler(b)[:5]
    ust, boy, egim = 580, 650, 46
    en = (v.DAR + 40 - 14 * (len(L) - 1)) / len(L)
    w = int(en + egim)
    maske = Image.new("L", (w * 2, boy * 2))
    ImageDraw.Draw(maske).polygon(((egim * 2, 0), (w * 2, 0), (w * 2 - egim * 2, boy * 2), (0, boy * 2)), fill=255)
    maske = maske.resize((w, boy), Image.LANCZOS)
    golge = Image.new("L", (1, boy))
    golge.putdata([int(235 * max(0, (y - boy * 0.60) / (boy * 0.40)) ** 0.8) for y in range(boy)])
    golge = golge.resize((w, boy))
    serit = []
    for i, x in enumerate(L):
        im = foto(x["kisi"], w + 60, boy + 60, 0.27, 0.38).copy()
        serit.append((im, PALET[i % 4], x))
    adim = min(0.55, (S.konusma - 0.6) / (len(L) + 1))

    def ciz(kare, t):
        for i, (im, r, x) in enumerate(serit):
            p = yay((t + 0.40 - i * 0.05) / 0.38)                         # ilk karede bütün yüzler görünür
            k = 10 + 24 * v.ease(t / S.sure)
            g = im.resize((w, boy), Image.BILINEAR, box=(k, k, im.width - k, im.height - k))
            g.paste(Image.new("RGB", (w, boy), v.KOYU), (0, 0), golge)
            d = ImageDraw.Draw(g)
            yanan = v.ease((t - 0.5 - i * adim) / 0.18) * (1 - v.ease((t - 0.5 - (i + 1) * adim) / 0.3))
            d.rectangle((0, boy - 14 - 10 * yanan, w, boy), fill=r)
            ad = v.buyut(x["kisi"].split()[-1])
            f, _ = v.sigdir(ad, en - 34, 60, 42, 18)
            d.text((w / 2 - egim * 0.42, boy - 64), ad, font=f, fill=karistir(v.BEYAZ, r, yanan), anchor="mm")
            x0 = int(v.SOL - 24 + i * (en + 14))
            y0 = int(ust - 16 * yanan + (1 - p) * (420 if i % 2 else -420))
            kare.paste(g, (x0, y0), maske)
    S.resim.append(ciz)


def alinti(S, s, b, veri, renk):
    k, i = b["kaynaklar"][s["kaynak"]], sozler(b).index(s)
    r, sol = PALET[i % 4], i % 2 == 0
    ta = alinti_ani(s, S.kelime)
    S.alinti_ani = ta
    im = foto(s["kisi"], 640, 700)
    knt = kunye_notu(s["kisi"])
    # ad levhası
    fk, _ = v.sigdir(s["kisi"], v.DAR - 60, 80, 58, 34)
    fg, _ = v.sigdir(s["gorev"], v.DAR - 60, 56, 36, 24, kalin=False, agirlik=600)
    levha = Image.new("RGBA", (v.DAR, 186))
    d = ImageDraw.Draw(levha)
    d.rounded_rectangle((0, 0, fk.getlength(s["kisi"]) + 52, 82), 14, fill=r)
    d.text((26, 41), s["kisi"], font=fk, fill=v.KOYU, anchor="lm")
    d.rounded_rectangle((0, 88, fg.getlength(s["gorev"]) + 48, 140), 12, fill="#1D3242")
    d.text((24, 114), s["gorev"], font=fg, fill=v.BEYAZ, anchor="lm")
    d.text((4, 166), " · ".join(x for x in (s.get("yer"), v.tarih(s.get("gun", k["tarih"])), k["ad"]) if x), font=v.font(27, False, 500), fill=v.SOLUK, anchor="lm")
    # balon
    f, st = v.sigdir(s["alinti"], v.DAR - 96, 316, 62, 34)
    ara = f.size * 1.24
    boy = int(len(st) * ara + 76)
    olculen = S.kelime[len((giris_sozu(s) or s["soz"]).split()):]
    zaman = [(a, o, w) for (a, o, _), w in zip(olculen, s["alinti"].split())] if len(olculen) == len(s["alinti"].split()) else kelimeler(s["alinti"], ta, S.konusma)
    zaman = [(a, max(o, zaman[n + 1][0]) if n + 1 < len(zaman) and zaman[n + 1][0] - o < 0.25 else o, w) for n, (a, o, w) in enumerate(zaman)]
    vurucu = suzgec.harf(s.get("carpici", ""))
    kume = set()
    if vurucu:
        w = s["alinti"].split()
        for a in range(len(w)):
            for c in range(a + 1, len(w) + 1):
                if suzgec.harf(" ".join(w[a:c])) == vurucu:
                    kume = set(range(a, c))
    tv = zaman[min(kume)][0] if kume else (ta + S.konusma) / 2
    ust = 976

    def ciz(kare, t):
        g, p = yay(t / 0.45), v.ease((t - ta + 0.30) / 0.5)              # g: giriş, p: küçülme
        en, by = int(620 - 270 * p), int(660 - 270 * p)
        cx, cy = 540 + ((264 if sol else 700) - 540) * p, 676 + (524 - 676) * p
        zum = 1 + 0.10 * min(1, t / max(0.1, ta)) * (1 - p) + 0.05 * p + 0.16 * p * v.ease((t - tv) / 0.22)
        kon = t - ta + 0.12
        if kon > 0:                                                       # konu çizimi karşı tarafta patlar
            q = yay(kon / 0.4) * (1 + 0.10 * math.exp(-((t - tv - 0.12) * 7) ** 2))
            if q > 0.05:
                yapistir(kare, konu(s.get("konu"), kon, r, 440 * q), 690 if sol else 270, 522)
        yapistir(kare, polaroid(im, en, by, zum, (1 - g) * (14 if sol else -14) + (-3 if sol else 3) * (1 - 0.4 * p), r, knt), cx + (1 - g) * (-900 if sol else 900), cy)
        kare.paste(levha, (v.SOL + int((1 - v.ease((t - 0.18) / 0.4)) * -900), int(1046 - 268 * p)), levha)
        q = yay((t - ta + 0.10) / 0.35)
        if q <= 0.05:
            return
        d, kk = ImageDraw.Draw(kare), min(1.0, q)
        x0, x1, y0, y1 = v.SOL, v.SOL + v.DAR, ust, ust + boy * kk
        uc = 230 if sol else 690
        d.polygon(((uc - 34, y0 + 6), (uc + 34, y0 + 6), (uc + (-14 if sol else 14), y0 - 26)), fill=v.KAGIT)
        d.rounded_rectangle((x0, y0, x1, y1), 34, fill=v.KAGIT)
        if q < 0.95:
            return
        j = 0
        for n, satir in enumerate(st):
            x, y = x0 + 48, y0 + 36 + n * ara
            for w in satir.split():
                a, o, _ = zaman[j]
                en_ = f.getlength(w)
                if a <= t < o or (j in kume and t >= a):
                    d.rounded_rectangle((x - 8, y + f.size * 0.06, x + en_ + 8, y + f.size * 1.14), 10, fill=r)
                d.text((x, y), w, font=f, fill=MUREKKEP if t >= a else SILIK)
                x += f.getlength(w + " ")
                j += 1
    S.resim.append(ciz)


def anket(S, s, b, veri, renk):
    """Kapanış sorusu: her liderin gündemi bir kart; izleyici seçer."""
    S.blok(s["baslik"], v.SOL, 292, v.GEN, 230, 88, t=-0.3, adim=0.05, vurgu=s.get("vurgu"), vurgu_renk=renk)
    L, kart = sozler(b)[:4], []
    en, boy, ust = (v.DAR - 24) // 2, 250, 540
    for i, x in enumerate(L):
        im = Image.new("RGBA", (en, boy))
        d, r = ImageDraw.Draw(im), PALET[i % 4]
        d.rounded_rectangle((0, 0, en - 1, boy - 1), 28, fill=v.KART, outline=r, width=5)
        m = Image.new("L", (232, 232))
        ImageDraw.Draw(m).ellipse((2, 2, 229, 229), fill=255)
        im.paste(foto(x["kisi"], 116, 116, 0.62, 0.46), (20, 20), m.resize((116, 116), Image.LANCZOS))
        ad = portre.KONU.get(x.get("konu"), portre.KONU["mikrofon"])
        f, _ = v.sigdir(ad, en - 48, 60, 46, 26)
        d.text((24, 184), ad, font=f, fill=r, anchor="lm")
        d.text((24, 222), x["kisi"].split()[-1], font=v.font(28, False, 600), fill=v.SOLUK, anchor="lm")
        kart.append((im, r, x.get("konu")))
    f, st = v.sigdir(s["metin"], v.DAR, 130, 36, 26, kalin=False, agirlik=500)
    for n, x in enumerate(st):
        S.yazi(x, v.SOL, ust + 2 * boy + 44 + n * f.size * 1.25, f, v.SOLUK, 0.9 + n * 0.1)
    adim = max(0.35, S.konusma * 0.62 / max(1, len(L)))

    def ciz(kare, t):
        for i, (im, r, ko) in enumerate(kart):
            p = yay((t - 0.05 - i * 0.09) / 0.4)
            if p <= 0.05:
                continue
            on = v.ease((t - 0.25 - i * adim) / 0.15) * (1 - v.ease((t - 0.25 - (i + 1) * adim) / 0.25))
            x, y = v.SOL + (i % 2) * (en + 24), ust + (i // 2) * (boy + 20)
            y0 = int(y + (1 - p) * 500 - 14 * on)
            kare.paste(im, (x, y0), im)
            c = konu(ko, t + i, r, 214 + 26 * on)
            kare.paste(c, (int(x + en - 112 - c.width / 2), int(y0 + 104 - c.height / 2)), c)
    S.resim.append(ciz)


CIZ = {"kapak": kapak, "alinti": alinti, "baglam": anket}


def dalga(renk, ses):
    """Altta, anlatanın sesiyle oynayan dalga."""
    def ciz(d, t):
        n = 33
        for i in range(n):
            u = abs(i - n // 2) / (n // 2)
            h = 14 + 230 * ses(t - u * 0.22) * (1 - u ** 1.6) * (0.72 + 0.28 * math.sin(i * 2.1 + t * 9))
            x = v.SOL + i * (v.GEN - 16) / (n - 1)
            d.rounded_rectangle((x, 1690 - h, x + 16, 1690 + h), 8, fill=karistir("#1B3245", renk, 0.45 * (1 - u)))
    return ciz


# ── ses efektleri (kodla üretilir, telifsiz) ──
def _supurme(hz, sure=0.42):
    n = int(sure * hz)
    g, y, a = np.random.default_rng(7).standard_normal(n), np.zeros(n), 0.0
    f = 0.02 + 0.22 * np.sin(np.linspace(0, math.pi, n)) ** 2             # süzgeç açılıp kapanır
    for i in range(n):
        a += f[i] * (g[i] - a)
        y[i] = a
    y *= np.sin(np.linspace(0, math.pi, n)) ** 2
    return (y / np.abs(y).max()).astype(np.float32)


def _damla(hz, alt=380, ust=820, sure=0.11):
    t = np.arange(int(sure * hz)) / hz
    return (np.sin(2 * math.pi * (alt * t + (ust - alt) * t * t / (2 * sure))) * np.exp(-t * 34) * np.minimum(1, t * 900)).astype(np.float32)


def efekt(b, sureler, hz):
    """Konuşmanın altına serilen efekt izi: sahne geçişinde süpürme, fotoğraf ve balon açılırken damla."""
    x = np.zeros(int(sum(s[0] for s in sureler) * hz) + hz, np.float32)

    def koy(y, t, g):
        i = max(0, int(t * hz))
        x[i:i + len(y)] += y[: len(x) - i] * g
    sup, dam, t = _supurme(hz), _damla(hz), 0.0
    for i, (s, sure) in enumerate(zip([*b["sahneler"], {"tip": "kapanis"}], sureler)):
        if i:
            koy(sup, t - 0.22, 0.10)
        if b["dizi"] == "soz" and s["tip"] == "alinti":
            koy(dam, t + alinti_ani(s, soz_zamani(s["soz"], sure)) - 0.08, 0.10)
        if b["dizi"] == "soz" and s["tip"] in ("kapak", "baglam"):
            for n in range(len(sozler(b)[:4])):
                koy(_damla(hz, 300 + 70 * n, 620 + 120 * n), t + 0.12 + n * 0.10, 0.07)
        t += sure[0]
    return x
