"""Haber süzgeci. Amaç konu yasaklamak değil, hukuka aykırı anlatımı durdurmaktır.

yesil    koşulsuz
sari     haber olur, koşulları var (KOSUL): denetle.py arar; NOT varsa videoya ve açıklamaya kendiliğinden eklenir
kirmizi  yayınlanmaz: örgüt övgüsü, çocuk/mağdur kimliği, intihar, hakaret, bahis, yatırım tavsiyesi, yayın yasağı

Metin küçük harfe ve Türkçe işaretsiz harflere indirilir; kalıplar o biçimde, kelime başından eşleşir.
"""
import re
import sys

import dil
import suzgec_en

HARF = str.maketrans("ıİiğĞşŞçÇöÖüÜâÂîÎûÛ", "iiiggssccoouuaaiiuu")
ORGUT = r"pkk|kck\b|ypg|pyd\b|dhkp|isid\b|deas\b|daes\b|isis\b|feto\b|el kaide|al.?qaeda"

KIRMIZI = {
    "örgüt övgüsü": rf"(yasasin|selam olsun|sanli|kahraman) (\w+ )?({ORGUT}|gerilla)|({ORGUT})\w*('\w+)? (kahraman|sanli|mucadelesi)|gerilla",
    "çocuk ve cinsel suç": r"(cinsel (saldir|istismar|taciz)|tecavuz|sexual (assault|abuse)|child abuse)",
    "intihar": r"intihar|suicid",
    "bahis": r"iddaa\b|bahis (siteleri|oran|kupon)|canli bahis|kumar|casino|betting|gambling|kupon\b",
    "yatırım tavsiyesi": r"hedef fiyat|al tavsiyesi|sat tavsiyesi|kesin kazan|firsati kacirma|(simdi|hemen) (al|sat)(in|malisiniz)?\b|price target",
    "hakaret": r"serefsiz|namussuz|ahlaksiz|alcak\b|vatan haini|geri zekali|aptal",
    "yayın yasağı": r"yayin yasagi",
}
COCUK = re.compile(r"\b(?:1[0-7]|[1-9]) yaşındaki(?: [a-zçğıöşü]+)? [A-ZÇĞİÖŞÜ][a-zçğıöşü]+")      # "15 yaşındaki Ali": 18 yaş altının adı
SARI = {
    "terör": rf"teror|hizbullah|hezbollah|hamas\b|islamic state|{ORGUT}",
    "yargı": r"sorusturma|gozalti|tutuk|dava(si|lar\w*|ci\w*|li\w*|da|ya|nin)?\b|mahkeme|savci|iddianame|sanik|supheli|hapis|hapse|cezaevi"
             r"|dolandir|rusvet|yolsuz|kacakci|sike\b|courts?\b|trial|arrest|detain|jail|prison|prosecut|lawsuit|indict|fraud|corrupt|insult|hakaret",
    "savaş ve güvenlik": r"savas|asker|ordu(su|nun|ya)?\b(?!['’])|fuze|silah|saldir(i|gan)|catisma|suikast|casus|wars?\b|militar|missile|weapon|attack|troops|soldier|hostage",
    "can kaybı ve afet": r"deprem|hayatini kaybet|yasamini yitir|olu(ler|m|mu|mcul|su)?\b|oldur|yaral|kaza(da|si|lar|yi|nin)?\b|yangin|sel\b|heyelan|patlama"
                         r"|earthquake|dead\b|death|killed|injur|wildfire|flood|explosion|crash",
    "inanç, köken, göç": r"mezhep|alevi|sunni|kurtler|kurtce|kurd|ermeni|armenian|genocide|soykirim|suriyeli|gocmen|multeci|migrant|refugee|asylum",
    "doğrulanmamış": r"iddia (edil|et|ol)|one surul|sizdir|alleged|reportedly|rumou?r|soylenti",
}
SARI["siyaset"] = (
    r"cumhurbaskan|erdogan|milletvekil|secim(ler|i|de|in)?\b|sandik|referandum|muhalefet|iktidar|ak parti|akp\b|chp\b|mhp\b|dem parti|iyi parti"
    r"|imamoglu|ozgur ozel|bahceli|protesto|miting|darbe|president|parliament|election|opposition|protest|coup\b|trump|putin|netanyahu")
YANLI = r"skandal|rezalet|rezil|diktator|yandas|hezimet|ihanet|sozde\b|kukla|algi operasyonu|zulum|fasist|bozgun|haddini bildir|tokat gibi|ezdi gecti"
NOT = {"yargı": "Kesinleşmiş mahkeme kararı olmadan kimse suçlu sayılmaz.", "doğrulanmamış": "İddialar, haberi yapan kaynağa aittir."}
SUCLAMA = r"suclu(dur|lar)?\b(?! (sayil|bulun|degil|ilan))|katil\b|hirsiz\b|rusvetci|yolsuzluk yapti|sapik\b|cani\b"
ATIF = r"\b(gore|dedi|yazdi|aktardi|acikladi|duyurdu|bildirdi|haberine|yer verdi)\b"


def duz(metin):
    return re.sub(r"\s+", " ", (metin or "").translate(HARF).lower())


def harf(metin):
    """Yalnız harf ve rakam: tırnak, kesme işareti ve boşluk farkı alıntı karşılaştırmasını bozmasın."""
    return re.sub(r"[^a-z0-9]", "", duz(metin))


def _k():
    """Etkin dilin kalıpları."""
    return suzgec_en if dil.dil() == "en" else sys.modules[__name__]


def _bul(gruplar, s):
    return {ad: m.group(0) for ad, k in gruplar.items() if (m := re.search(rf"\b(?:{k})", s))}


def siniflandir(metin):
    """(renk, {grup: eşleşen kelime})"""
    s = duz(metin)
    if n := _bul(_k().KIRMIZI, s) | ({"çocuk kimliği": m[0]} if (m := _k().COCUK.search(metin or "")) else {}):
        return "kirmizi", n
    n = _bul(_k().SARI, s)
    return ("sari" if n else "yesil"), n


def kosullar(metin, soz, resmi, bizim=None):
    """Sarı konularda eksik kalan koşullar (boşsa haber olur). En az iki kaynak ya da bir resmî kaynak kuralını denetle.py her bölümde ayrıca arar.

    bizim: alıntılar çıkarılmış metin. Taraf tutan söz yalnız bizim cümlemizde yasaktır; siyasetçi tırnak içinde söyleyebilir."""
    s, n, out = duz(metin), siniflandir(metin)[1], []
    if "terör" in n and not resmi:
        out.append("terör haberi resmî kaynak ister (gov.tr)")
    if "yargı" in n and (m := re.search(rf"\b(?:{_k().SUCLAMA})", s)):
        out.append(f"kişiyi suçlu ilan eden söz: {m[0]}")
    if {"yargı", "siyaset", "savaş ve güvenlik"} & set(n) and (m := re.search(rf"\b(?:{_k().YANLI})", duz(metin if bizim is None else bizim))):
        out.append(f"taraf tutan söz: {m[0]}")
    if {"yargı", "doğrulanmamış", "terör", "siyaset"} & set(n) and not re.search(_k().ATIF, duz(soz)):
        out.append("bilginin kime ait olduğu söylenmiyor (…'a göre, açıkladı, duyurdu)")
    return out


def notlar(metin):
    return [_k().NOT[g] for g in siniflandir(metin)[1] if g in _k().NOT]
