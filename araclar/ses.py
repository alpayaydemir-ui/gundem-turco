"""Sahne sözlerini seslendirir ve doğru okunduğunu geri dinleyerek (faster-whisper) denetler. Ücretsiz; GitHub'ın sunucusunda çalışır.

  belgesel      Belgesel sesi, XTTS v2 ile (KeyfiZar'ın düzeni). XTTS lisansı ticari kullanıma kapalıdır.
  belgesel-mit  Belgesel sesi, Chatterbox Multilingual ile (MIT lisansı)
  edge          Microsoft Edge okuma sesi (yedek; saniyeler sürer)

Belgesel sesinin kaydı depoya konmaz: bulutta SES_REF_* gizli anahtarlarından gelir (SES_REF = dosya yolu), bilgisayarda masaüstünden okunur.
"""
import asyncio
import difflib
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

import okunus
import ses_duzen
import suzgec

HZ = 48000
ESIK, EN_AZ = 0.97, 0.85     # belgesel sesi ESIK'e ulaşana dek yeniden okur; en iyisi EN_AZ'ın altındaysa bölüm durur
TOHUM = (7, 11, 23, 42, 99)
CUMLE_ARASI = 0.28           # sn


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


def referans():
    y = Path(os.environ.get("SES_REF") or Path.home() / "Masaüstü" / "BelgeselSesi.wav")
    if not y.is_file():
        raise RuntimeError("belgesel sesinin kaydı bulunamadı (SES_REF)")
    return str(y)


def _coz_ham(x, hz):
    return coz(subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(hz), "-ac", "1", "-i", "-", "-f", "wav", "-"], input=np.asarray(x, np.float32).tobytes(), capture_output=True, check=True).stdout)


@lru_cache(1)
def _xtts():
    from TTS.api import TTS
    return TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")


def belgesel(metin, deneme):
    import torch
    torch.manual_seed(TOHUM[deneme])
    with torch.inference_mode():
        x = _xtts().tts(text=metin, speaker_wav=referans(), language="tr", split_sentences=False, temperature=0.6, repetition_penalty=5.0)
    return _coz_ham(x, 24000)


@lru_cache(1)
def _chatterbox():
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    return ChatterboxMultilingualTTS.from_pretrained("cpu")


def belgesel_mit(metin, deneme):
    import torch
    torch.manual_seed(TOHUM[deneme])
    x = _chatterbox().generate(metin, language_id="tr", audio_prompt_path=referans(), cfg_weight=0.4, exaggeration=0.5, temperature=0.7)
    return _coz_ham(x.squeeze().numpy(), _chatterbox().sr)


MOTOR = {"belgesel": belgesel, "belgesel-mit": belgesel_mit, "edge": edge}


@lru_cache(1)
def _kulak():
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8")


def benzerlik(a, b):
    """İki metnin okunuş benzerliği (0–1); noktalama, boşluk ve sayı yazımı farkı sayılmaz."""
    a, b = (re.sub(r"[^a-z]", "", suzgec.duz(okunus.oku(x))) for x in (a, b))
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def duy(x):
    """(duyulan metin, [(kelime, başlangıç sn), ...])"""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(HZ), "-ac", "1", "-i", "-", "-f", "f32le", "-ar", "16000", "-"], input=x.tobytes(), capture_output=True, check=True)
    k = [w for s in _kulak().transcribe(np.frombuffer(p.stdout, np.float32), language="tr", beam_size=5, word_timestamps=True)[0] for w in (s.words or [])]
    return "".join(w.word for w in k), [(w.word, w.start) for w in k]


def parcala(metin, en_cok=200, en_az=30):
    """Okunuş metnini cümlelere ayırır: uzun cümle virgülden bölünür, tek başına bozuk okunan kısa cümle komşusuna eklenir."""
    out = []
    for c in re.split(r"(?<=[.!?…])\s+", metin.strip()):
        if len(c) > en_cok:
            alt = [""]
            for b in re.split(r"(?<=[,;:])\s+", c):
                if alt[-1] and len(alt[-1]) + len(b) > en_cok:
                    alt.append(b)
                else:
                    alt[-1] = f"{alt[-1]} {b}".strip()
            out += alt
        elif out and min(len(c), len(out[-1])) < en_az and len(out[-1]) + len(c) < en_cok:
            out[-1] += " " + c
        else:
            out.append(c)
    return out


def _klonla(metin, motor):
    """En iyi deneme: (ses, benzerlik, duyulan). İlk tam ve kuyruğu temiz okumada durur."""
    en_iyi = None
    for i in range(len(TOHUM)):
        x = MOTOR[motor](metin, i)
        duyulan, kelime = duy(x)
        kesik, artik, bulundu = ses_duzen.kuyruk_kes(x, HZ, ses_duzen.son_kelime_basi(metin, kelime))
        b, temiz = benzerlik(metin, duyulan), bulundu and artik < ses_duzen.ESIK_DB
        if en_iyi is None or (b >= ESIK, temiz, b) > en_iyi[0]:
            en_iyi = ((b >= ESIK, temiz, b), kirp(kesik), duyulan)
        if b >= ESIK and temiz:
            break
    return en_iyi[1], en_iyi[0][2], en_iyi[2]


def seslendir(soz, motor, ek=None, denet=True):
    """(ses, benzerlik). Anlaşılır okunamayan cümle hata verir."""
    metin = okunus.oku(soz, ek)
    if not denet:
        return kirp(MOTOR[motor](metin, 0)), 1.0
    if motor == "edge":      # aynı cümleyi hep aynı okur, yeniden denemek işe yaramaz
        x = kirp(edge(metin, 0))
        duyulan = duy(x)[0]
        okunan = [(x, benzerlik(metin, duyulan), duyulan)]
    else:
        okunan = [_klonla(c, motor) for c in parcala(metin)]
    ara = np.zeros(int(CUMLE_ARASI * HZ), np.float32)
    x = np.concatenate([y for o in okunan for y in (ara, o[0])][1:])
    b = min(o[1] for o in okunan)
    print(f"  ses {b:.2f}  {len(x) / HZ:4.1f} sn  {soz[:60]}" + "".join(f"\n        duyulan: {o[2].strip()}" for o in okunan if o[1] < 0.95), flush=True)
    if b < EN_AZ:
        raise RuntimeError(f"cümle anlaşılır okunamadı ({b:.2f}): {soz}")
    return x, b
