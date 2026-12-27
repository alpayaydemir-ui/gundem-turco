#!/usr/bin/env python3
"""Gündem Turco için YouTube yetkisini bir kez alır ve GitHub Secrets'a yazar (Alpay'ın bilgisayarında, tarayıcıyla).

  ~/SonyBraviaVH1/.venv/bin/python araclar/yetki_al.py

OmniFacts'in Google projesindeki istemci dosyası kullanılır. Tarayıcıda hesap/kanal sorulunca "Gundem Turco" seçilir;
başka kanal seçilirse hiçbir şey kaydedilmez. Gizli değerler ekrana ya da dosyaya yazılmaz.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import yukle  # noqa: E402

ISTEMCI = Path.home() / ".config/omnifacts/client_secret.json"
IZINLER = [f"https://www.googleapis.com/auth/{i}" for i in ("youtube.upload", "youtube.force-ssl", "yt-analytics.readonly")]


def gh(*a, girdi=None):
    r = subprocess.run(["gh", *a], input=girdi, capture_output=True, text=True, cwd=yukle.KOK)
    if r.returncode:
        raise RuntimeError(f"gh {a[0]} {a[1]}: {r.stderr.strip()[-300:]}")
    return r.stdout.strip()


def secretlar(istemci, yenileme):
    """GitHub'a yazılacak üç değer; biri boşsa hata (yarım kayıt olmasın)."""
    ic = istemci.get("installed") or istemci.get("web") or {}
    s = {"YT_CLIENT_ID": ic.get("client_id"), "YT_CLIENT_SECRET": ic.get("client_secret"), "YT_REFRESH_TOKEN": yenileme}
    if bos := [a for a, v in s.items() if not v]:
        raise RuntimeError(f"eksik değer: {', '.join(bos)}")
    return s


def main():
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    depo = json.loads(gh("repo", "view", "--json", "nameWithOwner,visibility"))       # tarayıcıdan önce: depo hazır mı?
    if depo["visibility"] != "PRIVATE":
        raise RuntimeError(f"{depo['nameWithOwner']} özel değil; anahtar yazılmadı")
    kimlik = InstalledAppFlow.from_client_secrets_file(str(ISTEMCI), IZINLER).run_local_server(
        port=0, prompt="consent select_account", access_type="offline")
    yukle.kanali_dogrula(build("youtube", "v3", credentials=kimlik, cache_discovery=False))
    for ad, deger in secretlar(json.loads(ISTEMCI.read_text(encoding="utf-8")), kimlik.refresh_token).items():
        gh("secret", "set", ad, "-R", depo["nameWithOwner"], girdi=deger)
    print(f"✓ @GundemTurco yetkisi {depo['nameWithOwner']} deposuna kaydedildi")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit(f"✗ {type(e).__name__}: {e}")
