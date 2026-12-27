"""Lider fotoğrafları kütüphanesi: yalnız Wikimedia Commons'tan, ticari kullanıma açık lisanslı gerçek fotoğraflar.

Fotoğraf kırpılır ve çerçevelenir; yüz, giysi ya da arka plan değiştirilmez, yapay zekâ yüzü üretilmez. Kişinin kimliği Commons sayfasındaki addan alınır.
varliklar/portre/kunye.json: kişi → dosya, odak (yüzün merkezi x, y ve boyu; 0–1), yazar, lisans, yil, sayfa
"""
import json
from pathlib import Path

KLASOR = Path(__file__).resolve().parent.parent / "varliklar" / "portre"
KUNYE = json.loads((KLASOR / "kunye.json").read_text(encoding="utf-8"))
KONU = {"ev": "Ev", "sandik": "Seçim", "pazar": "Geçim", "baris": "Barış", "para": "Ekonomi", "adalet": "Adalet", "dunya": "Dış politika",
        "guvenlik": "Güvenlik", "saglik": "Sağlık", "okul": "Eğitim", "mikrofon": "Siyaset"}


def kisiler(b):
    return list(dict.fromkeys(s["kisi"] for s in b["sahneler"] if s.get("kisi") in KUNYE))


def kunyeler(b):
    """Açıklamaya yazılan fotoğraf künyeleri (CC lisanslarının şartı)."""
    return [f"• {k}: {(x := KUNYE[k])['yazar']}, {x['yil']}, {x['lisans']}, kırpıldı: {x['sayfa']}" for k in kisiler(b)]
