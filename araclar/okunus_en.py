"""Yazıdaki sayı ve kısaltmaların İngilizce okunuşu ("$3.39" → "three dollars and thirty-nine cents"). Türkçesi: okunus.py"""
import re

BIR = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
ON = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
BUYUK = ["", "thousand", "million", "billion", "trillion"]
SOZLUK = {"U.S.": "United States", "US": "United States", "BLS": "Bureau of Labor Statistics", "EIA": "Energy Information Administration", "CPI": "consumer price index", "vs.": "versus", "&": "and"}
SIRA = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
SAYI = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
CARPAN = r"thousand|million|billion|trillion"


def _uc(n):
    y, n = divmod(n, 100)
    out = [BIR[y], "hundred"] if y else []
    if n >= 20:
        out.append(ON[n // 10] + (f"-{BIR[n % 10]}" if n % 10 else ""))
    elif n:
        out.append(BIR[n])
    return " ".join(out)


def tam(n):
    if n == 0:
        return "zero"
    out, i = [], 0
    while n:
        n, x = divmod(n, 1000)
        if x:
            out.insert(0, f"{_uc(x)} {BUYUK[i]}".strip())
        i += 1
    return " ".join(out)


def sayi(s):
    t, _, k = s.replace(",", "").partition(".")
    return tam(int(t)) + (" point " + " ".join(BIR[int(x)] for x in k) if k else "")


def sirali(n):
    bas, ayrac, son = re.match(r"(.*?)([ -]?)([a-z]+)$", tam(n)).groups()
    return bas + ayrac + (SIRA.get(son) or (son[:-1] + "ieth" if son.endswith("y") else son + "th"))


def yil(n):
    a, b = divmod(n, 100)
    if 2000 <= n < 2010:
        return tam(n)
    return f"{tam(a)} " + ("hundred" if b == 0 else f"oh {BIR[b]}" if b < 10 else tam(b))


def para(s, carpan=None):
    if carpan:
        return f"{sayi(s)} {carpan} dollars"
    t, _, k = s.replace(",", "").partition(".")
    d, c = int(t), int((k + "0")[:2]) if k else 0
    dolar, sent = f"{tam(d)} dollar" + ("" if d == 1 else "s"), f"{tam(c)} cent" + ("" if c == 1 else "s")
    return sent if c and not d else f"{dolar} and {sent}" if c else dolar


def oku(metin, ek=None):
    s = metin
    for a, b in sorted({**SOZLUK, **(ek or {})}.items(), key=lambda x: -len(x[0])):
        s = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", b, s)
    s = re.sub(rf"\$({SAYI})(?: ({CARPAN})\b)?", lambda m: para(m[1], m[2]), s)
    s = re.sub(rf"({SAYI})¢", lambda m: para("0." + f"{int(m[1]):02d}"), s)
    s = re.sub(rf"({SAYI})\s?%", lambda m: f"{sayi(m[1])} percent", s)
    s = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", lambda m: sirali(int(m[1])), s)
    s = re.sub(r"(?<![\d,.])((?:19|20)\d\d)(?![\d,]|\.\d)", lambda m: yil(int(m[1])), s)
    s = re.sub(SAYI, lambda m: sayi(m[0]), s)
    return re.sub(r"\s+", " ", s).strip()
