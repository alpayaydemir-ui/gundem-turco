"""Sahne sözlerini seslendirir ve doğru okunduğunu geri dinleyerek (faster-whisper) denetler. Ücretsiz; GitHub'ın sunucusunda çalışır.

  edge        Microsoft Edge okuma sesi (tr-TR-AhmetNeural / EmelNeural), saniyeler sürer
  chatterbox  Chatterbox Multilingual (MIT lisansı), işlemcide dakikalar sürer
"""
import asyncio
import difflib
import re
import subprocess
from functools import lru_cache

import numpy as np

import okunus
import suzgec

HZ = 48000
ESIK, DENEME = 0.90, 3      # 0,81 alan kapanışta kanal adı yanlış okunmuştu


def coz(veri=None, yol=None):
    """Herhangi bir ses → 48 kHz tek kanal float32"""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(yol or "-"), "-f", "f32le", "-ac", "1", "-ar", str(HZ), "-"], input=veri, capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def kirp(x, esik=0.012):
    """Baştaki ve sondaki sessizliği atar (40 ms pay bırakır)."""
    n = np.flatnonzero(np.abs(x) > esik * max(1e-6, float(np.abs(x).max())) * 4)
    pay = int(0.04 * HZ)
    return x[max(0, n[0] - pay): n[-1] + pay] if len(n) else x


def edge(metin, deneme, ses="tr-TR-AhmetNeural"):
    import edge_tts

    async def al():
        return b"".join([p["data"] async for p in edge_tts.Communicate(metin, ses, rate="+6%").stream() if p["type"] == "audio"])
    return coz(asyncio.run(al()))


@lru_cache(1)
def _model():
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    return ChatterboxMultilingualTTS.from_pretrained("cpu")


def chatterbox(metin, deneme):
    import torch
    torch.manual_seed(1907 + deneme)
    x = _model().generate(metin, language_id="tr", cfg_weight=0.3, exaggeration=0.5, temperature=0.7).squeeze().numpy().astype(np.float32)
    return coz(subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(_model().sr), "-ac", "1", "-i", "-", "-f", "wav", "-"], input=x.tobytes(), capture_output=True, check=True).stdout)


MOTOR = {"edge": edge, "emel": lambda m, d: edge(m, d, "tr-TR-EmelNeural"), "chatterbox": chatterbox}


@lru_cache(1)
def _kulak():
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8")


def benzerlik(a, b):
    """İki metnin okunuş benzerliği (0–1); noktalama, boşluk ve sayı yazımı farkı sayılmaz."""
    a, b = (re.sub(r"[^a-z]", "", suzgec.duz(okunus.oku(x))) for x in (a, b))
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def duy(x):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(HZ), "-ac", "1", "-i", "-", "-f", "f32le", "-ar", "16000", "-"], input=x.tobytes(), capture_output=True, check=True)
    return " ".join(s.text for s in _kulak().transcribe(np.frombuffer(p.stdout, np.float32), language="tr", beam_size=5)[0])


def seslendir(soz, motor, ek=None, denet=True):
    """(ses, benzerlik). Yanlış okunan cümle en çok DENEME kez yeniden üretilir; yine olmazsa hata verir."""
    metin, en_iyi = okunus.oku(soz, ek), (None, -1.0, "")
    for i in range(DENEME):
        x = kirp(MOTOR[motor](metin, i))
        if not denet:
            return x, 1.0
        duyulan = duy(x)
        b = benzerlik(metin, duyulan)
        if b > en_iyi[1]:
            en_iyi = (x, b, duyulan)
        if b >= ESIK or motor != "chatterbox":        # Edge aynı cümleyi hep aynı okur
            break
    x, b, duyulan = en_iyi
    print(f"  ses {b:.2f}  {len(x) / HZ:4.1f} sn  {soz[:60]}" + (f"\n        duyulan: {duyulan}" if b < 0.9 else ""), flush=True)
    if b < ESIK - 0.05:
        raise RuntimeError(f"cümle anlaşılır okunamadı ({b:.2f}): {soz}")
    return x, b
