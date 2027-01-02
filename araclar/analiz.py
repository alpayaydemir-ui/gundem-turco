#!/usr/bin/env python3
"""Gündem Turco haftalık analiz raporu: hangi dizi, yayın saati ve açılış tutuyor (ücretsiz; YouTube ~3 kota birimi).

  python araclar/analiz.py            # istatistik/rapor.md + istatistik/gecmis.jsonl (iş akışı: haftalik-analiz.yml)
  python araclar/analiz.py --kuru     # ağ yok: son kayıttan raporu yeniden yazar

Depo herkese açık: yalnız YouTube'da zaten herkese görünen sayılar (izlenme, beğeni, yorum, abone) ve yalnız yayındaki videolar yazılır.
İzlenme süresi ve izleyici tutma oranı herkese görünmez; Alpay karar verene kadar çekilmez. Yöntem KeyfiZar'ın haftalık analizinden.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import denetle  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
TR = timezone(timedelta(hours=3))
OLGUN_GUN = 3          # yayından sonra bu kadar gün geçmeden video karşılaştırmaya girmez
EN_AZ = 3              # bir grup hakkında yorum için en az video sayısı


def oku(yol, yoksa):
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else yoksa


def bolumler(kayit, kok=KOK):
    """video_id -> {baslik, dizi, acilis}; bölüm dosyası bulunmayan kayıt atlanır."""
    out = {}
    for ad, k in kayit.items():
        b = oku(kok / "gunluk" / ad[:10] / f"{ad[11:]}.json", None)
        if k.get("video_id") and b:
            out[k["video_id"]] = {"baslik": b["baslik"], "dizi": denetle.DIZI.get(b["dizi"], b["dizi"]),
                                  "acilis": "soruyla" if "?" in b["sahneler"][0]["soz"] else "düz cümleyle"}
    return out


def topla(yt, ids):
    """Yayındaki videolar: video_id -> [izlenme, beğeni, yorum, açıldığı an]; kanalın abonesi. Gizli video hiç yazılmaz."""
    v = {}
    for i in range(0, len(ids), 50):
        for x in yt.videos().list(part="snippet,statistics,status", id=",".join(ids[i:i + 50])).execute().get("items", []):
            if x["status"]["privacyStatus"] == "public":
                s = x.get("statistics", {})
                v[x["id"]] = [int(s.get(a, 0)) for a in ("viewCount", "likeCount", "commentCount")] + [x["snippet"]["publishedAt"]]
    k = (yt.channels().list(part="statistics", mine=True).execute().get("items") or [{}])[0].get("statistics", {})
    return {"abone": int(k.get("subscriberCount", 0)), "videolar": v}


def sayi(n):
    return f"{int(n):,}".replace(",", ".")


def fark(n):
    return ("+" if n >= 0 else "-") + sayi(abs(n))


def rapor(bolum, kayitlar):
    """kayitlar: gecmis.jsonl satırları (eskiden yeniye); sonuncusu bu haftadır."""
    bu, once = kayitlar[-1], (kayitlar[-2] if len(kayitlar) > 1 else None)
    simdi = datetime.fromisoformat(bu["zaman"])
    V = []
    for vid, (izl, beg, yor, an) in bu["videolar"].items():
        if vid in bolum:
            t = datetime.fromisoformat(an.replace("Z", "+00:00")).astimezone(TR)
            eski = (once or {"videolar": {}})["videolar"].get(vid, [0])[0]
            V.append({**bolum[vid], "id": vid, "izl": izl, "beg": beg, "yor": yor, "t": t, "hafta": izl - eski, "gun": (simdi - t).days})
    L = [f"## Gündem Turco haftalık analiz: {simdi:%d.%m.%Y}", ""]
    if not V:
        return "\n".join(L + ["Yayında video yok.", ""])
    orta = median(x["izl"] for x in V)
    L += [f"- Yayında {len(V)} video, toplam {sayi(sum(x['izl'] for x in V))} izlenme; ortanca video {sayi(orta)}",
          f"- Abone: {sayi(bu['abone'])}" + (f" ({fark(bu['abone'] - once['abone'])})" if once else "")]
    if once:
        gun = max(1, round((simdi - datetime.fromisoformat(once["zaman"])).total_seconds() / 86400))
        L.append(f"- Son {gun} günde izlenme: **{fark(sum(x['hafta'] for x in V))}**")
    else:
        L.append("- İlk kayıt: haftalık değişim bir sonraki raporda görünür.")
    L += ["", "| Video | Yayın | Dizi | " + ("Bu dönem | " if once else "") + "Toplam | Ortancanın katı | Beğeni | Yorum |", "|---" * (8 if once else 7) + "|"]
    for x in sorted(V, key=lambda x: -(x["hafta"] if once else x["izl"]))[:20]:
        L.append(f"| [{x['baslik'].replace('|', '/')[:70]}](https://youtube.com/shorts/{x['id']}) | {x['t']:%d.%m %H.%M} | {x['dizi']} | "
                 + (f"{sayi(x['hafta'])} | " if once else "") + f"{sayi(x['izl'])} | {f'{x['izl'] / orta:.1f}'.replace('.', ',') if orta else '-'} | {x['beg']} | {x['yor']} |")
    oturmus, ders = [x for x in V if x["gun"] >= OLGUN_GUN], []
    for ad, anahtar in (("Dizi", lambda x: x["dizi"]), ("Yayın saati", lambda x: f"{x['t']:%H.%M}"), ("Açılış", lambda x: x["acilis"])):
        g = {}
        for x in oturmus:
            g.setdefault(anahtar(x), []).append(x["izl"])
        if len(g) < 2:
            continue
        L += ["", f"**{ad}** (en az {OLGUN_GUN} günlük videolar)", "", f"| {ad} | Video | Ortanca | En yüksek |", "|---|---|---|---|"]
        L += [f"| {a} | {len(i)} | {sayi(median(i))} | {sayi(max(i))} |" for a, i in sorted(g.items(), key=lambda a: -median(a[1]))]
        yeter = {a: median(i) for a, i in g.items() if len(i) >= EN_AZ}
        if len(yeter) > 1:
            iyi, kotu = max(yeter, key=yeter.get), min(yeter, key=yeter.get)
            ders.append(f"- {ad}: en iyi **{iyi}** ({sayi(yeter[iyi])}), en düşük **{kotu}** ({sayi(yeter[kotu])}).")
    L += ["", "**İpucu**", ""] + (ders or [f"- Karşılaştırma için her grupta en az {EN_AZ} oturmuş video gerekir; henüz yok."])
    L.append("- Sayılar küçük: ipucudur, kural değil. Doğruluk, denge ve yayın ilkeleri izlenmeden önce gelir.")
    return "\n".join(L) + "\n"


def main(argv=None, klasor=KOK / "istatistik"):
    p = argparse.ArgumentParser()
    p.add_argument("--kuru", action="store_true")
    a = p.parse_args(argv)
    bolum, gec = bolumler(oku(KOK / "yuklenenler.json", {})), klasor / "gecmis.jsonl"
    kayitlar = [json.loads(s) for s in gec.read_text(encoding="utf-8").splitlines() if s.strip()] if gec.exists() else []
    if not a.kuru:
        import yukle
        yeni = {"zaman": datetime.now(TR).isoformat(timespec="minutes"), **topla(yukle.youtube_istemcisi(), list(bolum))}
        if kayitlar and kayitlar[-1]["zaman"][:10] == yeni["zaman"][:10]:
            kayitlar.pop()                            # aynı gün ikinci çalışma günün kaydını yeniler
        kayitlar.append(yeni)
        klasor.mkdir(exist_ok=True)
        gec.write_text("".join(json.dumps(k, ensure_ascii=False, separators=(",", ":")) + "\n" for k in kayitlar), encoding="utf-8")
    if not kayitlar:
        sys.exit("kayıt yok: önce --kuru olmadan çalıştır")
    (klasor / "rapor.md").write_text(rapor(bolum, kayitlar), encoding="utf-8")
    print(f"rapor yazıldı ({len(kayitlar)} kayıt)")


if __name__ == "__main__":
    main()
