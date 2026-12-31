"""Yazıdaki sayı ve kısaltmaları seslendirme için Türkçe okunuşa çevirir ("%0,08" → "yüzde sıfır virgül sıfır sekiz")."""
import re

import dil
import okunus_en

BIR = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
ON = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
BUYUK = ["", "bin", "milyon", "milyar", "trilyon"]
# Harf adları bitişik yazılır ("Mehepe"): ayrı yazılınca ("me he pe") ses motoru heceleri uzatıyor.
SOZLUK = {"TL": "lira", "ABD": "Abede", "AB": "Avrupa Birliği", "TCMB": "Merkez Bankası", "TÜİK": "Tüik", "UEFA": "Uefa", "NBA": "Enbiey", "CNN": "Sienen", "NTV": "Enteve",
          "AKP": "Akepe", "AK Parti": "Ak Parti", "İYİ Parti": "İyi Parti", "YENİ Parti": "Yeni Parti", "DEM Parti": "Dem Parti", "TİP": "Tip", "ÖTV": "Öteve", "EYT": "Eyete", "AYM": "Anayasa Mahkemesi",
          "BM": "Birleşmiş Milletler", "THY": "Türk Hava Yolları", "TV": "televizyon", "SMS": "esemes", "DW": "Doyçe Vele", "BBC": "Bibisi", "CNBC": "Sienbisi", "FT": "Faynenşıl Tayms", "Financial Times": "Faynenşıl Tayms", "New York Times": "Nev York Tayms",
          "The Guardian": "Gardiyan", "Guardian": "Gardiyan", "Deutsche Welle": "Doyçe Vele", "Le Monde": "Lö Mond", "Reuters": "Royters",
          "Tagesschau": "Tagesşau", "Al Jazeera": "El Cezire", "Archaeology Magazine": "Arkioloci dergisi", "km": "kilometre", "GWh": "gigavat saat", "kWh": "kilovat saat", "&": "ve"}
SIRA = {"a": "ıncı", "ı": "ıncı", "e": "inci", "i": "inci", "o": "uncu", "u": "uncu", "ö": "üncü", "ü": "üncü"}      # son ünlüye göre


def tam(n):
    if n == 0:
        return "sıfır"
    out, i = [], 0
    while n:
        n, u = divmod(n, 1000)
        if u:
            y, b = divmod(u, 100)
            k = ([] if y == 0 else ["yüz"] if y == 1 else [BIR[y], "yüz"]) + [x for x in (ON[b // 10], BIR[b % 10]) if x]
            out.insert(0, " ".join(([] if u == 1 and i == 1 else k) + ([BUYUK[i]] if i else [])))     # "bin", "bir bin" değil
        i += 1
    return " ".join(out)


def sayi(s):
    """'1.234,05' → 'bin iki yüz otuz dört virgül sıfır beş'"""
    t, _, k = s.replace(".", "").partition(",")
    if not k:
        return tam(int(t))
    sifir = len(k) - len(k.lstrip("0"))
    return f"{tam(int(t))} virgül " + " ".join(["sıfır"] * sifir + ([tam(int(k))] if int(k) else []))


def sirali(n):
    s = tam(n)
    if s.endswith("dört"):
        return s[:-1] + "düncü"
    ek = SIRA[re.findall("[aıoueiöü]", s)[-1]]
    return s + (ek[1:] if s[-1] in SIRA else ek)


HARF = {**{h: h + "e" for h in "BCÇDFGĞHJLMNPRSŞTVYZ"}, "K": "Ka"}


def harf_harf(k):
    """Sessiz harflerden oluşan kısaltma: MHP → Mehepe, TBMM → Tebememe, YSK → Yeseka"""
    return "".join(HARF[h] for h in k).capitalize()


SAYI = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"


def sayi_kalibi():
    return okunus_en.SAYI if dil.dil() == "en" else SAYI


def binlik():
    return "," if dil.dil() == "en" else "."


def deger(s):
    """Yazılı sayı → float: Türkçede '1.234,5', İngilizcede '1,234.5'"""
    return float(s.replace(",", "") if dil.dil() == "en" else s.replace(".", "").replace(",", "."))


def bicim(x, k=2):
    s = f"{x:,.{k}f}"
    return s if dil.dil() == "en" else s.replace(",", " ").replace(".", ",").replace(" ", ".")


def oku(metin, ek=None):
    if dil.dil() == "en":
        return okunus_en.oku(metin, ek)
    s = metin
    for a, b in sorted({**SOZLUK, **(ek or {})}.items(), key=lambda x: -len(x[0])):
        s = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", b, s)
    s = re.sub(r"(?<!\w)[BCÇDFGĞHJKLMNPRSŞTVYZ]{2,5}(?!\w)", lambda m: harf_harf(m[0]), s)
    s = re.sub(rf"%\s?({SAYI})", lambda m: "yüzde " + sayi(m[1]), s)
    s = re.sub(r"(?<![\d,.])(\d{1,2})-(\d{1,2})(?![\d,])", lambda m: f"{tam(int(m[1]))} {tam(int(m[2]))}", s)       # skor
    s = re.sub(r"(?<![\d,.])(\d{1,3})\.(?= [a-zçğıöşü])", lambda m: sirali(int(m[1])), s)                            # 16. hafta
    s = re.sub(SAYI, lambda m: sayi(m[0]), s)
    return re.sub(r"\s+", " ", re.sub(r"(?<=\w)['’](?=\w)", "", s)).strip()                                          # 2026'da → …altıda
