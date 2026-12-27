#!/usr/bin/env python3
"""Günün resmî verilerini ve aday haberlerini toplar (ücretsiz, anahtarsız, yalnız standart kitaplık).

  python araclar/topla.py [--tarih 2026-12-27] [--ulke tr]

gunluk/<tarih>/veri.json    kur, lig ve Resmî Gazete listesi; depoya girer, denetle.py videodaki sayıları bununla karşılaştırır
gunluk/<tarih>/adaylar.json süzgeçten geçen başlıklar (ülke insanını ilgilendirenler önde); depoya GİRMEZ (.gitignore): başkalarının metni herkese açık depoda durmaz
Bir kaynak düşerse diğerleri sürer; düşen kaynağın adı "eksik" listesine yazılır.
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suzgec  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
TR = timezone(timedelta(hours=3))
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc?mode=artlist&maxrecords=60&timespan=2d&format=json&sort=hybridrel&query="


def ayar(kod="tr"):
    """ulkeler/<kod>.json: ülkenin akışları, ülke adı kalıbı ve o ülkede yaşayanın merak ettiği konular (ilgi)."""
    return json.loads((KOK / "ulkeler" / f"{kod}.json").read_text(encoding="utf-8"))


def cek(url, deneme=2):
    for i in range(deneme):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (GundemTurco)"}), timeout=20) as y:
                return y.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == deneme - 1:
                raise
        except OSError:
            if i == deneme - 1:
                raise
        time.sleep(6)


# ── ayrıştırıcılar (ağ yok; testler/test_topla.py) ──
def temiz(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def zaman(s):
    try:
        t = parsedate_to_datetime(s) if re.match(r"[A-Za-z]{3},", s) else datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=TR)


def akis_oku(ham):
    """RSS / RDF / Atom → [{baslik, ozet, url, zaman}]"""
    out = []
    for o in ElementTree.fromstring(ham).iter():
        if o.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        a = {}
        for c in o:
            ad = c.tag.rsplit("}", 1)[-1]
            a.setdefault(ad, (c.get("href") or "") if ad == "link" and c.get("href") else "".join(c.itertext()))
        t = zaman((a.get("pubDate") or a.get("date") or a.get("updated") or a.get("published") or "").strip())
        out.append({"baslik": temiz(a.get("title")), "ozet": temiz(a.get("description") or a.get("summary"))[:300], "url": (a.get("link") or "").strip(), "zaman": t})
    return out


def kur_oku(ham):
    k = {c.get("Kod"): c for c in ElementTree.fromstring(ham).iter("Currency")}
    return {kod.lower(): float(k[kod].findtext("ForexSelling")) for kod in ("USD", "EUR") if kod in k and k[kod].findtext("ForexSelling")}


def tff_oku(ham):
    """TFF lig sayfası → (maçlar [{gun, saat, ev, dep, skor|None}], puan [{sira, takim, o, g, b, m, ag, yg, av, p}])"""
    s = ham.decode("windows-1254", "replace")
    s = re.sub(r"\s+", " ", html.unescape(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", s, flags=re.S)))
    mac = [{"gun": f"{y}-{a}-{g}", "saat": st, "ev": ad(e), "dep": ad(d), "skor": [int(x), int(z)] if x else None}
           for g, a, y, st, e, x, z, d in re.findall(r"(\d\d)\.(\d\d)\.(20\d\d) (\d\d:\d\d) ([^\d]+?) (?:(\d+) )?- (?:(\d+) )?([^\d]+?) Detaylar", s)]
    puan = [dict(zip(("sira", "takim", "o", "g", "b", "m", "ag", "yg", "av", "p"), [int(r[0]), ad(r[1]), *map(int, r[2:])]))
            for r in re.findall(r"(?<!\d)(\d{1,2})\.(?=\S)([^\d]+?) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (-?\d+) (\d+)(?= )", s[s.rfind("Puan Cetveli Genel"):])]
    tek = []
    for p in puan:                      # sayfada iç saha / dış saha tabloları da var: yalnız ilk (genel) tablo
        if p["sira"] != len(tek) + 1:
            break
        tek.append(p)
    return mac, tek


def gazete_oku(ham):
    """Resmî Gazete günlük sayfası → [{baslik, url}] (ilanlar hariç)"""
    s = ham.decode("utf-8", "replace")
    return [{"baslik": b, "url": u} for u, a in re.findall(r'<a[^>]+href="(https://www\.resmigazete\.gov\.tr/eskiler/[^"]+-\d+\.(?:htm|pdf))"[^>]*>(.*?)</a>', s, re.S)
            if len(b := temiz(a).lstrip("–- ")) > 15]


EK = re.compile(r"\s+(A\.Ş\.|FK|SPORTİF FAALİYETLER|FUTBOL KULÜBÜ( A\.Ş\.)?)$")
SPONSOR = re.compile(r"^(TÜMOSAN|ÇAYKUR|CORENDON|ARCA|HESAP\.COM|RAMS|ZECORNER|İKAS|NATURA DÜNYASI)\s+")
OZEL = {"İSTANBUL BAŞAKŞEHİR": "Başakşehir", "AMED": "Amedspor", "GAZİANTEP": "Gaziantep FK"}


def ad(t):
    """'ÇAYKUR RİZESPOR A.Ş.' → 'Rizespor' (sponsor ve şirket eki atılır, Türkçe baş harf)."""
    t = t.strip()
    while EK.search(t):
        t = EK.sub("", t)
    t = SPONSOR.sub("", t)
    return OZEL.get(t) or " ".join(k[0] + k[1:].replace("İ", "i").replace("I", "ı").lower() for k in t.split())


def adaylar(ogeler, simdi, gun, ulke=None, ilgi=None):
    """Taze ve yayınlanabilir olanlar (sarıların koşulu "dikkat"te) + elenen sayısı."""
    iyi, elenen = [], 0
    for o in ogeler:
        metin = f"{o['baslik']} {o['ozet']}"
        if not o["baslik"] or not o["url"].startswith("http") or not o["zaman"] or not timedelta(0) <= simdi - o["zaman"] + timedelta(hours=1) <= timedelta(days=gun):
            continue
        if ulke and not re.search(ulke, metin):
            continue
        renk, neden = suzgec.siniflandir(metin)
        if renk == "kirmizi":
            elenen += 1
            continue
        iyi.append({**o, "zaman": o["zaman"].astimezone(TR).isoformat(timespec="minutes"), "ilgi": len({m[0] for m in re.finditer(rf"\b(?:{ilgi})", suzgec.duz(metin))}) if ilgi else 0,
                    **({"dikkat": sorted(neden)} if neden else {})})
    return iyi, elenen


# ── ağ ──
def kurlar(gun):
    """Son 45 günün ve bir yıl öncesinin TCMB gösterge satış kuru (iş günleri)."""
    def bir(d):
        try:
            return d.isoformat(), kur_oku(cek(f"https://www.tcmb.gov.tr/kurlar/{d:%Y%m}/{d:%d%m%Y}.xml"))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            return d.isoformat(), None          # hafta sonu ve tatil
    yil = gun.replace(year=gun.year - 1, day=min(gun.day, 28))
    with ThreadPoolExecutor(6) as h:
        seri = [x for x in h.map(bir, [g for g in (gun - timedelta(days=i) for i in range(45, -1, -1)) if g.weekday() < 5]) if x[1]]
        eski = [x for x in h.map(bir, [g for g in (yil - timedelta(days=i) for i in range(7, -1, -1)) if g.weekday() < 5]) if x[1]]
    if len(seri) < 6 or not eski:
        raise RuntimeError("kur serisi eksik")
    out = {"kaynak": "TCMB", "url": "https://www.tcmb.gov.tr/kurlar/today.xml", "tur": "gösterge döviz satış", "gun": seri[-1][0]}
    for k in ("usd", "eur"):
        s = [(g, v[k]) for g, v in seri]
        deg = lambda once: round((s[-1][1] / once - 1) * 100, 2)      # noqa: E731
        out[k] = {"son": round(s[-1][1], 2), "gunluk": deg(s[-2][1]), "haftalik": deg(s[-6][1]), "aylik": deg(s[max(0, len(s) - 22)][1]),
                  "yillik": deg(eski[-1][1][k]), "yil_once": round(eski[-1][1][k], 2), "seri": [[g, round(v, 4)] for g, v in s]}
    return out


def gazete(gun):
    """Resmî Gazete'nin o günkü ve bir önceki sayısı."""
    out = []
    for g in (gun, gun - timedelta(days=1)):
        out += [{"gun": g.isoformat(), **k} for k in gazete_oku(cek(f"https://www.resmigazete.gov.tr/{g:%d.%m.%Y}"))]
    if not out:
        raise RuntimeError("karar listesi okunamadı")
    return out


def lig(gun):
    """Süper Lig puan durumu, son oynanan ve sıradaki hafta."""
    kok = "https://www.tff.org/default.aspx?pageID=198"
    mac, puan = tff_oku(cek(kok))
    if len(puan) < 16:
        raise RuntimeError("puan durumu okunamadı")
    hafta = max(p["o"] for p in puan)
    son = [m for m in tff_oku(cek(f"{kok}&hafta={hafta}"))[0] if m["skor"]]
    return {"kaynak": "TFF", "url": kok, "hafta": hafta, "puan": puan, "son": son,
            "siradaki": sorted((m for m in mac if not m["skor"] and m["gun"] >= gun.isoformat()), key=lambda m: (m["gun"], m["saat"]))}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--tarih", default=datetime.now(TR).date().isoformat())
    p.add_argument("--ulke", default="tr")
    a = p.parse_args(argv)
    gun, u = date.fromisoformat(a.tarih), ayar(a.ulke)
    gdelt = GDELT + urllib.parse.quote(u["gdelt"])
    simdi = datetime.now(TR)
    out, eksik = {"tarih": gun.isoformat(), "zaman": simdi.isoformat(timespec="minutes"), "haber": {}, "elenen": {}}, []
    with ThreadPoolExecutor(10) as h:                # hepsi paralel iner; düşen kaynak kendi satırında yakalanır
        resmi = {"kur": h.submit(kurlar, gun), "lig": h.submit(lig, gun), "gazete": h.submit(gazete, gun)}
        ham = {url: h.submit(cek, url) for akislar in u["akis"].values() for _, url, _ in akislar}
        ham[gdelt] = h.submit(cek, gdelt)
    for ad_, is_ in resmi.items():
        try:
            out[ad_] = is_.result()
        except Exception as e:
            eksik.append(f"{ad_}: {type(e).__name__}")
    for dizi, akislar in u["akis"].items():
        liste, elenen = [], 0
        for kaynak, url, yalniz in akislar:
            try:
                iyi, el = adaylar(akis_oku(ham[url].result()), simdi, u["gun"][dizi], u["ulke_kalibi"] if yalniz else None, u["ilgi"])
                liste += [{"kaynak": kaynak, **o} for o in iyi]
                elenen += el
            except Exception as e:
                eksik.append(f"{kaynak} ({dizi}): {type(e).__name__}")
        out["haber"][dizi], out["elenen"][dizi] = liste, elenen
    try:
        g = [{"baslik": temiz(a["title"]), "ozet": "", "url": a["url"], "kaynak": a["domain"],
              "zaman": datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)} for a in json.loads(ham[gdelt].result())["articles"]]
        iyi, el = adaylar(g, simdi, u["gun"]["dunya"], u["ulke_kalibi"], u["ilgi"])
        out["haber"]["dunya"] += iyi
        out["elenen"]["dunya"] += el
    except Exception as e:
        eksik.append(f"GDELT: {type(e).__name__}")
    for liste in out["haber"].values():
        liste.sort(key=lambda o: (o["ilgi"], o["zaman"]), reverse=True)
    out["eksik"] = eksik
    yol = KOK / "gunluk" / gun.isoformat()
    yol.mkdir(parents=True, exist_ok=True)
    for dosya, veri in (("veri.json", {k: out[k] for k in ("tarih", "zaman", "kur", "lig", "gazete") if k in out}), ("adaylar.json", {k: v for k, v in out.items() if k not in ("kur", "lig", "gazete")})):
        (yol / dosya).write_text(json.dumps(veri, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{yol.relative_to(KOK)}: " + ", ".join(f"{k} {len(v)} (elenen {out['elenen'][k]})" for k, v in out["haber"].items()) + (f"; eksik: {', '.join(eksik)}" if eksik else ""))
    return 0 if "kur" in out or "lig" in out or any(out["haber"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
