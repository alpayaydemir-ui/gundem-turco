#!/usr/bin/env python3
"""topla.py çıktısını herkese açık "veri" dalı için hazırlar: veri.json aynen; adaylar.json yalnız başlık, kaynak ve bağlantı.
Özetler başkasının metnidir, yazılmaz. Yargı, terör ve doğrulanmamış iddia başlıkları da konmaz: bağlamı olmayan suçlama listesi yayınlamış olmayalım
(bu konular yasak değildir; yazan onları kaynağından okuyup koşullarıyla yazar)."""
import json
import sys
from pathlib import Path

HARIC = {"yargı", "terör", "doğrulanmamış"}
AZAMI = 40


def sadelestir(a):
    return {"tarih": a["tarih"], "zaman": a["zaman"], "eksik": a["eksik"], "haber": {
        dizi: [{k: o[k] for k in ("baslik", "kaynak", "url", "zaman", "ilgi", "dikkat") if k in o} for o in liste if not HARIC & set(o.get("dikkat", []))][:AZAMI]
        for dizi, liste in a["haber"].items()}}


if __name__ == "__main__":
    son, hedef = sorted((Path(__file__).resolve().parent.parent / "gunluk").glob("*/adaylar.json"))[-1].parent, Path(sys.argv[1])
    (hedef / "veri.json").write_bytes((son / "veri.json").read_bytes())
    s = sadelestir(json.loads((son / "adaylar.json").read_text(encoding="utf-8")))
    (hedef / "adaylar.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: len(v) for k, v in s["haber"].items()})
