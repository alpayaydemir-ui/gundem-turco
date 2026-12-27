#!/usr/bin/env python3
"""Kanaldaki gerçek durumu kayıtla karşılaştırır (salt okunur, ~25 kota birimi): tekrar yüklemeler, planlı yayınlar, oynatma listeleri.

  python araclar/kanal_denetimi.py                       # rapor (iş akışı: yukle.yml mod=denetim)
  python araclar/kanal_denetimi.py --tekrar-sil ID …     # yalnız Alpay'ın onayladığı tekrarlar (mod=tekrar-sil)
"""
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import yukle  # noqa: E402

TR = timezone(timedelta(hours=3))


def listeler(yt):
    """{liste adı: [video_id, …]} ve {video_id: başlık}; aynı video iki kez eklenmişse iki kez görünür."""
    ogeler = {p["snippet"]["title"]: list(yukle.sayfala(yt.playlistItems(), part="snippet", playlistId=p["id"])) for p in yukle.sayfala(yt.playlists(), part="snippet", mine=True)}
    return ({a: [o["snippet"]["resourceId"]["videoId"] for o in x] for a, x in ogeler.items()},
            {o["snippet"]["resourceId"]["videoId"]: o["snippet"]["title"] for x in ogeler.values() for o in x})


def tr(z):
    return datetime.fromisoformat(z.replace("Z", "+00:00")).astimezone(TR).strftime("%d.%m.%Y %H:%M") if z else ""


def karsilastir(kanal, liste, kayit, metalar):
    """Bulgular. kanal: yukle.kanal_videolari() çıktısı; metalar: {klasör: meta}."""
    bizim = {k["video_id"]: ad for ad, k in kayit.items() if k.get("video_id")}
    silinen = {k["silinen_id"]: ad for ad, k in kayit.items() if k.get("silinen_id")}
    var = {v["id"]: v for v in kanal}
    b = {"tekrar": [], "kayitsiz": [], "kanalda_yok": [], "silinmemis": [], "plan": [], "ayni_saat": [], "liste": []}
    es = {}
    for v in kanal:
        if v["id"] in bizim:
            es.setdefault((v["baslik"], v["yayin"]), v["id"])
    for v in kanal:
        if v["id"] in bizim:
            continue
        if v["id"] in silinen:
            b["silinmemis"].append({**v, "klasor": silinen[v["id"]]})
        elif (v["baslik"], v["yayin"]) in es:
            kalan = es[(v["baslik"], v["yayin"])]
            b["tekrar"].append({**v, "kalan": kalan, "klasor": bizim[kalan]})
        else:
            b["kayitsiz"].append(v)
    saat = defaultdict(list)
    for vid, ad in bizim.items():
        if vid not in var:
            b["kanalda_yok"].append({"klasor": ad, "id": vid})
            continue
        v, k, m = var[vid], kayit[ad], metalar.get(ad, {})
        if v["yayin"]:
            saat[v["yayin"]].append(ad)
        if v["yayin"] != k.get("yayin_zamani") and (v["yayin"] or v["durum"] != "public"):
            b["plan"].append({"klasor": ad, "id": vid, "kanal": v["yayin"] or v["durum"], "kayit": k.get("yayin_zamani") or k.get("gizlilik")})
        nerede, olmali = [a for a, x in liste.items() if vid in x], m.get("oynatma_listesi")
        if nerede != ([olmali] if olmali else []):
            b["liste"].append({"klasor": ad, "id": vid, "olmali": olmali, "nerede": nerede})
    b["ayni_saat"] = [{"yayin": z, "klasorler": a} for z, a in sorted(saat.items()) if len(a) > 1]
    b["listede_cift"] = [{"liste": a, "id": i, "kez": n} for a, x in liste.items() for i, n in Counter(x).items() if n > 1]
    b["listede_yabanci"] = [{"liste": a, "id": i} for a, x in liste.items() for i in x if i not in bizim]
    return b


def tekrar_sil(yt, idler, kayit):
    """Yalnız gerçekten tekrar olanı siler: kayıtta olmayan, hiç yayınlanmamış, ikizi (aynı başlık ve saat) kayıtta ve kanalda duran video."""
    kanal = yukle.kanal_videolari(yt, [k["video_id"] for k in kayit.values() if k.get("video_id")])
    tekrar = {t["id"]: t for t in karsilastir(kanal, {}, kayit, {})["tekrar"]}
    hata = 0
    for i in idler:
        t = tekrar.get(i)
        if not t or t["durum"] == "public" or t["izlenme"]:
            print(f"✗ {i}: tekrar olduğu doğrulanamadı, silinmedi")
            hata += 1
            continue
        yt.videos().delete(id=i).execute()
        print(f"✓ {i} silindi: «{t['baslik']}» {tr(t['yayin'])}; kalan {t['kalan']} ({t['klasor']})")
    return hata


def main():
    kayit, yt = yukle.oku_json(yukle.KAYIT, {}), yukle.youtube_istemcisi()
    yukle.yaz_json(yukle.SONUC, {"zaman": datetime.now(TR).isoformat(timespec="seconds"), "mod": "denetim", "yuklenen": [], "hata": []})
    if "--tekrar-sil" in sys.argv:
        return 1 if tekrar_sil(yt, sys.argv[sys.argv.index("--tekrar-sil") + 1:], kayit) else 0
    kanal, (liste, adlar) = yukle.kanal_videolari(yt, [k["video_id"] for k in kayit.values() if k.get("video_id")]), listeler(yt)
    b = karsilastir(kanal, liste, kayit, {ad: yukle.oku_json(yukle.VIDEOLAR / ad / "meta.json", {}) for ad in kayit})
    print(f"kanalda {len(kanal)} video, kayıtta {sum(1 for k in kayit.values() if k.get('video_id'))}; listeler: " + ", ".join(f"{a} ({len(x)})" for a, x in liste.items()))
    for ad, x in b.items():
        print(f"\n## {ad}: {len(x)}")
        for o in x:
            print("- " + json.dumps({**o, "baslik": adlar.get(o["id"])} if "liste" in o else o, ensure_ascii=False))
    print("\n## planlı: " + str(sum(1 for v in kanal if v["yayin"])))
    for v in sorted((v for v in kanal if v["yayin"]), key=lambda v: v["yayin"]):
        print(f"- {tr(v['yayin'])} {v['id']} {v['baslik']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
