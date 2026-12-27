#!/usr/bin/env python3
"""Yükleme kaydını main'e çakışmadan gönderir (yukle.yml): her denemede en güncel main'in üstüne yalnız bu koşunun değişikliğini yeniden uygular.
Kayıt gönderilemezse sonraki koşu aynı videoyu yeniden yüklerdi (27.12.2026'da 14 tekrar böyle oluştu)."""
import json
import subprocess
import sys
import time
from pathlib import Path


def git(*a, kontrol=True):
    r = subprocess.run(["git", *a], capture_output=True, text=True)
    if kontrol and r.returncode:
        raise RuntimeError(f"git {a[0]}: {r.stderr.strip()[-300:]}")
    return r


def eski(yol):
    r = git("show", f"HEAD:{yol}", kontrol=False)
    return json.loads(r.stdout) if r.returncode == 0 else {}


def oku(yol):
    return json.loads(Path(yol).read_text(encoding="utf-8")) if Path(yol).exists() else {}


def yaz(yol, veri):
    Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def gonder(deneme=6, bekle=time.sleep):
    K, G = "yuklenenler.json", "videolar/gizlilik.json"
    k0, g0, k1, g1 = eski(K), eski(G), oku(K), oku(G)
    degisen = {a: v for a, v in k1.items() if k0.get(a) != v}
    biten = {a: v for a, v in g0.items() if a not in g1}
    for i in range(deneme):
        git("fetch", "-q", "origin", "main")
        git("reset", "-q", "--hard", "origin/main")
        kayit = {**oku(K), **degisen}
        if degisen:
            yaz(K, kayit)
        for ad in kayit:
            for v in (Path("videolar") / ad).glob("video.mp4*"):
                v.unlink()                       # meta.json kalır; depo şişmez
        g = oku(G)
        kalan = {a: v for a, v in g.items() if biten.get(a) != v}
        if kalan != g:
            yaz(G, kalan) if kalan else Path(G).unlink()
        git("add", "-u", "--", "videolar")       # yalnız izlenen dosyalar: kodla üretilen video depoya girmez
        if Path(K).exists():
            git("add", "--", K)
        if git("diff", "--cached", "--quiet", kontrol=False).returncode == 0:
            print("kayıtta değişiklik yok")
            return 0
        git("commit", "-q", "-m", "Yükleme kaydı güncellendi")
        if git("push", "-q", "origin", "HEAD:main", kontrol=False).returncode == 0:
            print(f"kayıt gönderildi ({len(degisen)} satır)")
            return 0
        bekle((i + 1) * 5)
    print("HATA: kayıt gönderilemedi:", json.dumps(degisen, ensure_ascii=False))
    return 1


if __name__ == "__main__":
    sys.exit(gonder())
