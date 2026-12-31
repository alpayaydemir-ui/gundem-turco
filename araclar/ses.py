"""Sahne sözlerini seslendirir ve doğru okunduğunu geri dinleyerek (faster-whisper) denetler. Ücretsiz; GitHub'ın sunucusunda çalışır.

  belgesel-mit  Varsayılan: belgesel sesi, Chatterbox Multilingual ile (MIT lisansı, ticari kullanıma açık)
  belgesel      Belgesel sesi, yedek: XTTS v2 ile (KeyfiZar'ın düzeni). XTTS lisansı ticari kullanıma kapalıdır.
  kokoro        Hazır Amerikan anlatıcı sesi (Kokoro-82M, Apache 2.0, ticari kullanıma açık); yalnız İngilizce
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

import dil
import okunus
import ses_duzen
import suzgec

HZ = 48000
ESIK, EN_AZ = 0.97, 0.85     # belgesel sesi ESIK'e ulaşana dek yeniden okur; en iyisi EN_AZ'ın altındaysa bölüm durur
UZAMA = (0.13, 0.26)         # sn/harf sınırı (kısaltma, diğer kelime): hecesi uzayan okuma ("Meheeep") yeniden denenir
TOHUM = (7, 11, 23, 42, 99)
CUMLE_ARASI = 0.28           # sn


def coz(veri=None, yol=None):
    """Herhangi bir ses → 48 kHz tek kanal float32"""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(yol or "-"), "-f", "f32le", "-ac", "1", "-ar", str(HZ), "-"], input=veri, capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def _sinir(x, esik=0.012):
    n = np.flatnonzero(np.abs(x) > esik * max(1e-6, float(np.abs(x).max())) * 4)
    pay = int(0.04 * HZ)
    return (max(0, n[0] - pay), n[-1] + pay) if len(n) else (0, len(x))


def kirp(x):
    """Baştaki ve sondaki sessizliği atar (40 ms pay bırakır)."""
    a, o = _sinir(x)
    return x[a:o]


def edge(metin, deneme):
    import edge_tts

    async def al():
        return b"".join([p["data"] async for p in edge_tts.Communicate(metin, dil.u("edge"), rate="+6%").stream() if p["type"] == "audio"])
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
        x = _xtts().tts(text=metin, speaker_wav=referans(), language=dil.dil(), split_sentences=False, temperature=0.6, repetition_penalty=5.0)
    return _coz_ham(x, 24000)


@lru_cache(1)
def _chatterbox():
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    return ChatterboxMultilingualTTS.from_pretrained("cpu")


def belgesel_mit(metin, deneme):
    import torch
    torch.manual_seed(TOHUM[deneme])
    x = _chatterbox().generate(metin, language_id=dil.dil(), audio_prompt_path=referans(), cfg_weight=0.4, exaggeration=0.62, temperature=0.7)
    return _coz_ham(x.squeeze().numpy(), _chatterbox().sr)


@lru_cache(1)
def _kokoro():
    from kokoro import KPipeline
    return KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")


def kokoro(metin, deneme):
    """Aynı cümleyi hep aynı okur; yeniden denemede hız biraz değişir."""
    hiz = (1.0, 0.97, 1.03, 0.94, 1.06)[deneme]
    return _coz_ham(np.concatenate([np.asarray(p.audio) for p in _kokoro()(metin, voice=dil.u("kokoro"), speed=hiz)]), 24000)


MOTOR = {"belgesel": belgesel, "belgesel-mit": belgesel_mit, "kokoro": kokoro, "edge": edge}


@lru_cache(1)
def _kulak():
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8")


def _harf(metin, ek=None):
    return re.sub(r"[^a-z]", "", suzgec.duz(okunus.oku(re.sub(r"(?<=[A-ZÇĞİÖŞÜ])\.(?=[A-ZÇĞİÖŞÜ])", "", metin), ek)))


def benzerlik(a, b):
    """İki metnin okunuş benzerliği (0–1); noktalama, boşluk ve sayı yazımı farkı sayılmaz."""
    a, b = _harf(a), _harf(b)
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def duy(x):
    """(duyulan metin, [(kelime, başlangıç sn, bitiş sn), ...])"""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(HZ), "-ac", "1", "-i", "-", "-f", "f32le", "-ar", "16000", "-"], input=x.tobytes(), capture_output=True, check=True)
    k = [w for s in _kulak().transcribe(np.frombuffer(p.stdout, np.float32), language=dil.dil(), beam_size=5, word_timestamps=True)[0] for w in (s.words or [])]
    birlesik = []
    for w in k:                                                   # " M", ".H", ".P" → " M.H.P"
        if birlesik and not w.word.startswith(" "):
            birlesik[-1] = (birlesik[-1][0] + w.word, birlesik[-1][1], w.end)
        else:
            birlesik.append((w.word, w.start, w.end))
    return "".join(w.word for w in k), birlesik


def agir_kelime(kelime):
    """En ağır okunan kelime: (sınırın kaç katı, kelime). Cümlenin son kelimesi sayılmaz; oraya sessizlik karışır."""
    def kat(w, sure):
        kisaltma = re.match(r"(?:[A-ZÇĞİÖŞÜ]\.?){2,5}(?![a-zçğıöşü])", w.strip())
        return sure / max(3, len(_harf(w))) / UZAMA[0 if kisaltma else 1]
    return max(((kat(w, o - a), w.strip()) for w, a, o in kelime[:-1]), default=(0.0, ""))


def kelime_zamani(soz, okunan, ek=None):
    """Anlatımın her kelimesinin gerçek zamanı: [(başlangıç, bitiş, kelime)]. okunan: [(harf sayısı, [(kelime, başlangıç, bitiş)]), ...] (anlatım başından sn)."""
    hx, sx, yer = [], [], 0.0
    for harf, kelime in okunan:
        n = [max(1, len(_harf(w))) for w, _, _ in kelime]
        for (_, a, o), k in zip(kelime, n):
            pay = harf * k / sum(n)
            hx += [yer + 0.001, yer + pay - 0.001]
            sx += [a, o]
            yer += pay
    k = soz.split()
    n = [max(1, len(_harf(w, ek))) for w in k]
    u = np.concatenate([[0], np.cumsum(n)]) * (yer / sum(n))
    bas = np.maximum.accumulate(np.interp(u[:-1] + 0.01, hx, sx))
    son = np.interp(u[1:] - 0.01, hx, sx)
    return [(float(a), float(max(a, o)), w) for a, o, w in zip(bas, son, k)]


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
    """En iyi deneme: (ses, benzerlik, duyulan, kelime zamanları, en ağır kelime). İlk tam, kuyruğu temiz ve hecesi uzamamış okumada durur."""
    en_iyi = None
    for i in range(len(TOHUM)):
        x = MOTOR[motor](metin, i)
        duyulan, kelime = duy(x)
        kesik, artik, bulundu = ses_duzen.kuyruk_kes(x, HZ, ses_duzen.son_kelime_basi(metin, [w[:2] for w in kelime]))
        b, temiz = benzerlik(metin, duyulan), bulundu and artik < ses_duzen.ESIK_DB
        ilk = _sinir(x)[0] / HZ + 0.04                             # baştaki sessizlik ilk kelimeye sayılmaz
        agir = agir_kelime([(w, max(p, ilk), max(q, ilk)) for w, p, q in kelime])
        puan = (b >= ESIK, temiz, agir[0] <= 1, b)
        if en_iyi is None or puan > en_iyi[0]:
            kay = _sinir(kesik)[0] / HZ
            son = len(kirp(kesik)) / HZ
            en_iyi = (puan, kirp(kesik), duyulan, [(w, min(son, max(0, p - kay)), min(son, max(0, q - kay))) for w, p, q in kelime], agir)
        if all(puan[:3]):
            break
    return en_iyi[1], en_iyi[0][3], *en_iyi[2:]


def seslendir(soz, motor, ek=None, denet=True):
    """(ses, benzerlik, kelime zamanları ya da None). Anlaşılır okunamayan cümle hata verir."""
    metin = okunus.oku(soz, ek)
    if not denet:
        return kirp(MOTOR[motor](metin, 0)), 1.0, None
    if motor == "edge":      # aynı cümleyi hep aynı okur, yeniden denemek işe yaramaz
        x = kirp(edge(metin, 0))
        duyulan, kelime = duy(x)
        cumle, okunan = [metin], [(x, benzerlik(metin, duyulan), duyulan, kelime, agir_kelime(kelime))]
    else:
        cumle = parcala(metin)
        okunan = [_klonla(c, motor) for c in cumle]
    ara = np.zeros(int(CUMLE_ARASI * HZ), np.float32)
    x = np.concatenate([y for o in okunan for y in (ara, o[0])][1:])
    b = min(o[1] for o in okunan)
    print(f"  ses {b:.2f}  {len(x) / HZ:4.1f} sn  {soz[:60]}" + "".join(f"\n        duyulan: {o[2].strip()}" for o in okunan if o[1] < 0.95)
          + "".join(f"\n        ! ağır okunan kelime: {o[4][1]} (sınırın {o[4][0]:.1f} katı)" for o in okunan if o[4][0] > 1), flush=True)
    if b < EN_AZ:
        raise RuntimeError(f"cümle anlaşılır okunamadı ({b:.2f}): {soz}")
    yer, sira = 0.0, []
    for c, o in zip(cumle, okunan):
        sira.append((len(_harf(c)), [(w, yer + p, yer + q) for w, p, q in o[3]]))
        yer += len(o[0]) / HZ + CUMLE_ARASI
    return x, b, kelime_zamani(soz, sira, ek)
