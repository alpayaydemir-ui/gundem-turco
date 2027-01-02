"""Gündem Turco otomatik YouTube yükleyicisi (kaynak: keyfizar-cell/icerik-uretim 99ff54a; ek: kanal kilidi, "haber" kategorisi).

videolar/<klasör>/ altında video.mp4 + meta.json olan ve henüz yüklenmemiş her videoyu
YouTube'a yükler (yayin_zamani gelecekteyse gizli + publishAt ile zamanlanır); oynatma listesine ekler, yorum yazar; sonucu yuklenenler.json'a işler.

Ortam değişkenleri (GitHub Secrets): YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
Kullanım:
  python araclar/yukle.py           # bekleyenleri yükle
  python araclar/yukle.py --kuru    # yalnız denetle, yükleme yapma (anahtar gerekmez)
  python araclar/yukle.py --dogrula # anahtarları denetle: kanal adını okur, yükleme yapmaz

Her durumda sonuc.json yazar ve exit(0) ile biter; hata ayrıntısı sonuc.json ve günlükte.
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
VIDEOLAR = KOK / "videolar"
KAYIT = KOK / "yuklenenler.json"
SONUC = KOK / "sonuc.json"

ZORUNLU = ("baslik", "aciklama")
KANAL_ID = "UC0MU-PFyRlFufnW1KyZ1Y6g"   # @GundemTurco: anahtar başka bir kanala aitse hiçbir işlem yapılmaz
KATEGORI = {"haber": "25", "spor": "17", "egitim": "27", "eglence": "24", "insanlar": "22", "komedi": "23"}
GIZLILIK = ("public", "private", "unlisted")
TURLER = ("short", "video")   # short: dikey ≤60 sn · video: yatay 16:9, 60 sn üstü


def oku_json(yol, varsayilan):
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return varsayilan


def yaz_json(yol, veri):
    Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def denetle(meta):
    """meta.json'daki hataların listesini döner (boşsa geçerli)."""
    hatalar = [f"'{a}' eksik" for a in ZORUNLU if not str(meta.get(a, "")).strip()]
    if len(meta.get("baslik", "")) > 100:
        hatalar.append("başlık 100 karakteri aşıyor")
    if len(meta.get("aciklama", "").encode("utf-8")) > 5000:
        hatalar.append("açıklama 5000 baytı aşıyor")
    if any(c in meta.get("baslik", "") + meta.get("aciklama", "") for c in "<>"):
        hatalar.append("başlık/açıklamada < veya > olamaz (YouTube reddeder)")
    if sum(len(e) + 2 for e in meta.get("etiketler", [])) > 500:
        hatalar.append("etiketlerin toplamı 500 karakteri aşıyor")
    if meta.get("kategori", "egitim") not in KATEGORI:
        hatalar.append(f"kategori şunlardan biri olmalı: {', '.join(KATEGORI)}")
    if meta.get("tur", "short") not in TURLER:
        hatalar.append(f"tur şunlardan biri olmalı: {', '.join(TURLER)}")
    if meta.get("tur", "short") == "short" and len(meta.get("baslik", "")) + len(" #shorts") > 100 and "#shorts" not in meta.get("baslik", "").lower():
        hatalar.append("short başlığına #shorts eklenince 100 karakteri aşıyor")
    if meta.get("gizlilik", "public") not in GIZLILIK:
        hatalar.append(f"gizlilik şunlardan biri olmalı: {', '.join(GIZLILIK)}")
    return hatalar


CALISMA_SINIRI = 5   # YouTube günlük kotası 10.000 birim, yükleme 1.600: çalışma başına en çok 5 video, kalanı sonraki çalışmaya
PLAN_ESIK_DK = 15   # yayın zamanına bundan az kalmışsa zamanlamadan hemen yayınlanır


YAYIN_SAATLERI = ("08:30", "11:30", "14:30", "17:30", "20:30")      # Türkiye saati, 3 saat arayla (Alpay 01.01.2027)


def siradaki_saat(kayit, simdi=None):
    """Sıradaki boş yayın saati (UTC). Başka videonun planlandığı saate ikinci video konmaz."""
    from datetime import datetime, timedelta, timezone
    tr, simdi = timezone(timedelta(hours=3)), simdi or datetime.now(timezone.utc)
    dolu = {datetime.fromisoformat(k["yayin_zamani"].replace("Z", "+00:00")) for k in (kayit or {}).values() if k.get("yayin_zamani")}
    gun = simdi.astimezone(tr).date()
    while True:
        for s in YAYIN_SAATLERI:
            z = datetime.fromisoformat(f"{gun}T{s}").replace(tzinfo=tr).astimezone(timezone.utc)
            if z > simdi + timedelta(minutes=PLAN_ESIK_DK) and z not in dolu:
                return z
        gun += timedelta(days=1)


def yayin_plani(meta, simdi=None, kayit=None):
    """yayin_zamani gelecekteyse (ve gizlilik public ise) UTC hedefi, değilse None döner.
    Video hemen gizli yüklenir; YouTube onu publishAt saatinde kendisi herkese açar
    (GitHub cron'u saatlerce gecikebildiği için bekletmek yerine bu yol). Biçim hatası ValueError."""
    from datetime import datetime, timedelta, timezone
    z = meta.get("yayin_zamani")
    if not z:
        return None
    if z == "sira":                                   # sıradaki boş yayın saati, yükleme anında seçilir
        return siradaki_saat(kayit, simdi) if meta.get("gizlilik", "public") == "public" else None
    hedef = datetime.fromisoformat(z)
    if hedef.tzinfo is None:
        hedef = hedef.replace(tzinfo=timezone(timedelta(hours=3)))      # saat dilimi yoksa TR
    hedef = hedef.astimezone(timezone.utc)
    simdi = simdi or datetime.now(timezone.utc)
    if meta.get("gizlilik", "public") != "public" or hedef <= simdi + timedelta(minutes=PLAN_ESIK_DK):
        return None
    return hedef


def video_dosyasi(klasor):
    """video.mp4; yoksa parçaları (video.mp4.part-aa, -ab…; GitHub'ın 100 MB sınırı için bölünmüş uzun video) geçici klasörde birleştirilir."""
    tek, parca = klasor / "video.mp4", sorted(klasor.glob("video.mp4.part-*"))
    if tek.exists() or not parca:
        return tek
    tum = Path(tempfile.mkdtemp()) / "video.mp4"
    with tum.open("wb") as hedef:
        for p in parca:
            with p.open("rb") as kaynak:
                shutil.copyfileobj(kaynak, hedef)
    return tum


def bekleyenler(kayit):
    if not VIDEOLAR.exists():
        return []
    sonuc = []
    for klasor in sorted(p for p in VIDEOLAR.iterdir() if p.is_dir()):
        if klasor.name in kayit:
            continue
        video, meta = video_dosyasi(klasor), klasor / "meta.json"
        if video.exists() and meta.exists():
            sonuc.append((klasor.name, video, oku_json(meta, {})))
    return sonuc


def baslik_aciklama(meta):
    """Short'larda #shorts başlıkta yoksa eklenir; uzun videoda #shorts kaldırılır."""
    b, a = meta["baslik"].strip(), meta["aciklama"].strip()
    if meta.get("tur", "short") == "short":
        if "#shorts" not in b.lower():
            b = f"{b} #shorts"
    else:
        b = " ".join(w for w in b.split() if w.lower() != "#shorts")
        a = "\n".join(" ".join(w for w in satir.split(" ") if w.lower() != "#shorts") for satir in a.split("\n"))
    return b, a


def video_url(meta, vid):
    return f"https://youtube.com/shorts/{vid}" if meta.get("tur", "short") == "short" else f"https://youtu.be/{vid}"


# status güncellenirken gönderilmeyen alan sıfırlanır (02.01.2027: yerleştirme izni kapanmıştı); hepsi her seferinde gönderilir
BEYAN = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True, "publicStatsViewable": True, "license": "youtube"}


def govde(meta, plan=None):
    durum = {
        "privacyStatus": "private" if plan else meta.get("gizlilik", "public"),
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": bool(meta.get("yapay_icerik", True)),
    }
    if plan:
        durum["publishAt"] = plan.strftime("%Y-%m-%dT%H:%M:%SZ")   # YouTube bu saatte public yapar
    return {
        "snippet": {
            "title": baslik_aciklama(meta)[0],
            "description": baslik_aciklama(meta)[1],
            "tags": meta.get("etiketler", []),
            "categoryId": KATEGORI[meta.get("kategori", "egitim")],
            "defaultLanguage": "tr",
            "defaultAudioLanguage": "tr",
        },
        "status": durum,
    }


def kanali_dogrula(yt):
    """Anahtar Gündem Turco'ya ait değilse durur (aynı Google hesabında birden çok kanal var)."""
    kanallar = {k["id"]: k["snippet"]["title"] for k in yt.channels().list(part="snippet", mine=True).execute().get("items", [])}
    if KANAL_ID not in kanallar:
        raise RuntimeError(f"yanlış kanal: {', '.join(kanallar.values()) or 'kanal yok'}; beklenen @GundemTurco ({KANAL_ID}). Hiçbir işlem yapılmadı")
    return yt


def youtube_istemcisi():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    kimlik = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"].strip(),
        client_id=os.environ["YT_CLIENT_ID"].strip(),
        client_secret=os.environ["YT_CLIENT_SECRET"].strip(),
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"],
    )
    return kanali_dogrula(build("youtube", "v3", credentials=kimlik, cache_discovery=False))


def sayfala(kaynak, **k):
    """YouTube'un sayfa sayfa döndürdüğü listenin bütün öğeleri."""
    while True:
        r = kaynak.list(maxResults=50, **k).execute()
        yield from r.get("items", [])
        if not r.get("nextPageToken"):
            return
        k["pageToken"] = r["nextPageToken"]


def kanal_videolari(yt, ek=()):
    """Kanaldaki bütün videolar (gizli ve planlı olanlar dahil). Yüklemeler listesi bazen eksik döner; `ek` kimlikler ayrıca tek tek sorulur: [{id, baslik, durum, yayin, sure, izlenme, yuklendi}]."""
    kanal = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    idler = [o["contentDetails"]["videoId"] for _ in range(2)      # iki kez: liste arada bir eksik ve tekrarlı geliyor
             for o in sayfala(yt.playlistItems(), part="contentDetails", playlistId=kanal["contentDetails"]["relatedPlaylists"]["uploads"])]
    idler = list(dict.fromkeys([*idler, *ek]))
    out = []
    for i in range(0, len(idler), 50):
        for v in yt.videos().list(part="snippet,status,contentDetails,statistics", id=",".join(idler[i:i + 50])).execute().get("items", []):
            out.append({"id": v["id"], "baslik": v["snippet"]["title"], "durum": v["status"]["privacyStatus"], "yayin": v["status"].get("publishAt"),
                        "sure": v.get("contentDetails", {}).get("duration"), "izlenme": int(v.get("statistics", {}).get("viewCount", 0)), "yuklendi": v["snippet"]["publishedAt"]})
    return out


def kayitsiz_es(kanal, kayit, meta, plan):
    """Kanalda aynı başlıklı ama kayıtta olmayan video: önceki koşu yüklemiş, kaydı gönderememiştir. Yayın saati farklıysa hata: elle bakılmalı."""
    bilinen = {k.get(a) for k in kayit.values() for a in ("video_id", "silinen_id")}
    ayni = [v for v in kanal if v["id"] not in bilinen and v["baslik"] == baslik_aciklama(meta)[0]]
    saat = plan.strftime("%Y-%m-%dT%H:%M:%SZ") if plan else None
    es = next((v for v in ayni if v["yayin"] == saat), None)
    if ayni and not es:
        raise RuntimeError(f"kanalda aynı başlıklı kayıtsız video var ({ayni[0]['id']}, {ayni[0]['yayin'] or ayni[0]['durum']}); tekrar yüklenmedi")
    return es


def yukle_video(yt, video, meta, plan=None):
    from googleapiclient.http import MediaFileUpload

    istek = yt.videos().insert(part="snippet,status", body=govde(meta, plan),
                               media_body=MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True))
    yanit, deneme = None, 0
    while yanit is None:
        try:
            _, yanit = istek.next_chunk()
        except Exception as e:                        # geçici ağ hatası: birkaç kez yeniden dene
            deneme += 1
            if deneme > 5:
                raise
            print(f"  geçici hata, yeniden deneniyor ({deneme}): {e}")
            time.sleep(2 ** deneme)
    return yanit["id"], yanit.get("status", {}).get("privacyStatus")


def listeye_ekle(yt, vid, ad):
    """Adı verilen oynatma listesini bulur (yoksa oluşturur) ve videoyu ekler."""
    liste_id, sayfa = None, None
    while liste_id is None:
        r = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=sayfa).execute()
        liste_id = next((p["id"] for p in r.get("items", []) if p["snippet"]["title"] == ad), None)
        sayfa = r.get("nextPageToken")
        if not sayfa:
            break
    if liste_id is None:
        liste_id = yt.playlists().insert(part="snippet,status", body={
            "snippet": {"title": ad, "defaultLanguage": "tr"}, "status": {"privacyStatus": "public"}}).execute()["id"]
        time.sleep(10)                      # yeni liste hemen eklemeye hazır olmayabiliyor (409 SERVICE_UNAVAILABLE)
    # video zaten listedeyse tekrar ekleme
    r = yt.playlistItems().list(part="snippet", playlistId=liste_id, videoId=vid, maxResults=1).execute()
    if r.get("items"):
        return
    for deneme in range(6):                 # 409/5xx geçici hatalarında artan beklemeyle yeniden dene
        try:
            yt.playlistItems().insert(part="snippet", body={
                "snippet": {"playlistId": liste_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            return
        except Exception as e:
            kod = getattr(getattr(e, "resp", None), "status", None)
            if kod not in (409, 500, 502, 503, 504) or deneme == 5:
                raise
            print(f"  oynatma listesi geçici hata ({kod}), {5 * 2 ** deneme} sn sonra yeniden deneniyor")
            time.sleep(5 * 2 ** deneme)


def listeleri_onar():
    """Daha önce oynatma listesine eklenemeyen videoları (ek_hatalar) yeniden ekler."""
    kayit = oku_json(KAYIT, {})
    sonuc = {"zaman": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "mod": "liste", "yuklenen": [], "hata": []}
    yt = youtube_istemcisi()
    for ad, k in kayit.items():
        if not any(h.startswith("oynatma listesi") for h in k.get("ek_hatalar", [])):
            continue
        meta = oku_json(VIDEOLAR / ad / "meta.json", {})
        if not meta.get("oynatma_listesi"):
            continue
        try:
            listeye_ekle(yt, k["video_id"], meta["oynatma_listesi"])
            k["ek_hatalar"] = [h for h in k["ek_hatalar"] if not h.startswith("oynatma listesi")]
            sonuc["yuklenen"].append({"video": ad, "url": k["url"], "gizlilik": f"«{meta['oynatma_listesi']}» listesine eklendi"})
            print(f"✓ {ad} → {meta['oynatma_listesi']}")
        except Exception as e:
            sonuc["hata"].append({"video": ad, "neden": [f"oynatma listesi: {e}"]})
            print(f"✗ {ad}: {e}")
    yaz_json(KAYIT, kayit)
    yaz_json(SONUC, sonuc)
    sys.exit(0)


def tasinacaklar(kayit, hedef, icerik):
    """Hangi video hangi listeye girecek / hangisinden çıkacak. hedef: {klasör: liste adı}; icerik: {liste adı: {video_id: öge_id}}.
    Yalnız kendi yüklediğimiz videolar ve meta'larda geçen + listemizdeki eski yerleri; başka videoya dokunulmaz."""
    ekle, cikar = [], []
    for ad, liste in hedef.items():
        vid = kayit.get(ad, {}).get("video_id")
        if not vid:
            continue
        if vid not in icerik.get(liste, {}):
            ekle.append((ad, vid, liste))
        cikar += [(ad, icerik[l][vid], l, liste) for l in icerik if l != liste and vid in icerik[l]]
    return ekle, cikar


def listeleri_esitle():
    """Videoları meta.json'daki oynatma_listesi'ne taşır: önce yeni listeye ekler, başarılıysa eskisinden çıkarır. Video silinmez."""
    kayit = oku_json(KAYIT, {})
    sonuc = {"zaman": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "mod": "esitle", "yuklenen": [], "hata": [], "gizlilik": []}
    hedef = {ad: m["oynatma_listesi"] for ad in kayit if (m := oku_json(VIDEOLAR / ad / "meta.json", {})).get("oynatma_listesi")}
    for vid, liste in oku_json(VIDEOLAR / "eski_listeler.json", {}).items():      # sistemden önce elle yüklenenler: {video_id: liste}
        kayit[f"eski {vid}"], hedef[f"eski {vid}"] = {"video_id": vid}, liste
    yt, icerik, bos = youtube_istemcisi(), {}, []
    for p in sayfala(yt.playlists(), part="snippet", mine=True):
        ogeler = list(sayfala(yt.playlistItems(), part="snippet", playlistId=p["id"]))
        icerik[p["snippet"]["title"]] = {o["snippet"]["resourceId"]["videoId"]: o["id"] for o in ogeler}
        bos += [(o["snippet"]["resourceId"]["videoId"], o["id"], p["snippet"]["title"]) for o in ogeler if o["snippet"]["title"] == "Deleted video"]
    ekle, cikar = tasinacaklar(kayit, hedef, icerik)
    silinen = {k["silinen_id"]: ad for ad, k in kayit.items() if k.get("silinen_id")}      # silinen videoların listede kalan boş yerleri
    cikar += [(silinen[v], oge, l, None) for l, ogeler in icerik.items() for v, oge in ogeler.items() if v in silinen]
    cikar += [(f"silinmiş {v}", oge, l, None) for v, oge, l in bos if v not in silinen]
    olmadi = set()
    for ad, vid, liste in ekle:
        try:
            listeye_ekle(yt, vid, liste)
            sonuc["gizlilik"].append(f"{ad} → «{liste}» listesi")
        except Exception as e:
            olmadi.add(ad)
            sonuc["hata"].append({"video": ad, "neden": [f"oynatma listesi: {e}"]})
    for ad, oge, eski, _ in cikar:
        if ad not in olmadi:
            try:
                yt.playlistItems().delete(id=oge).execute()
            except Exception as e:
                sonuc["hata"].append({"video": ad, "neden": [f"«{eski}» listesinden çıkarılamadı: {e}"]})
    for h in sonuc["hata"]:
        print(f"✗ {h['video']}: {h['neden'][0][:300]}")
    print(f"eklenen {len(ekle) - len(olmadi)}, eski listeden çıkarılan {len(cikar)}, listeler: " + ", ".join(f"{a} ({len(b)})" for a, b in icerik.items()))
    yaz_json(SONUC, sonuc)
    sys.exit(0)


def kapak_yukle(yt, vid, yol):
    """Uzun videoya özel kapak (JPG/PNG, ≤2 MB, 1280x720). Kanal telefonla doğrulanmamışsa YouTube reddeder."""
    from googleapiclient.http import MediaFileUpload
    yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(yol))).execute()


def eskiyi_gizle(yt, kayit, eski):
    """Yeni sürüm yüklenince eski videoyu liste dışı yapar (silmez). meta: "eskiyi_gizle": "<klasör>"."""
    if eski not in kayit:
        raise RuntimeError(f"{eski} yuklenenler.json'da yok")
    yt.videos().update(part="status", body={"id": kayit[eski]["video_id"], "status": {
        "privacyStatus": "unlisted", **BEYAN}}).execute()
    kayit[eski]["gizlilik"] = "unlisted"
    return True


def yorum_yaz(yt, vid, metin):
    yt.commentThreads().insert(part="snippet", body={
        "snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": metin}}}}).execute()


def yorum_zamani_geldi(k, simdi=None):
    """Zamanlanmış videonun yorumu yayın saatinden sonra yazılır (gizli videoya yorum yazılamaz)."""
    from datetime import datetime, timezone
    if not k.get("bekleyen_yorum"):
        return False
    z = k.get("yayin_zamani")
    return not z or (simdi or datetime.now(timezone.utc)) >= datetime.fromisoformat(z.replace("Z", "+00:00"))


def ertelenen_yorumlar(kayit, sonuc):
    """Yayın saati geçmiş videoların bekleyen yorumlarını yazar; istemciyi (ya da None) döner."""
    yt = None
    for ad, k in kayit.items():
        if not yorum_zamani_geldi(k):
            continue
        try:
            yt = yt or youtube_istemcisi()
            yorum_yaz(yt, k["video_id"], k["bekleyen_yorum"])
            del k["bekleyen_yorum"]
            print(f"✓ {ad}: ertelenen yorum yazıldı")
            sonuc.setdefault("yorum", []).append(ad)
        except Exception as e:                        # yorum bir sonraki çalışmada yeniden denenir
            print(f"  ! {ad}: ertelenen yorum yazılamadı: {e}")
        yaz_json(KAYIT, kayit)
    return yt


def bicim_denetimi():
    """Gizli değerleri GÖSTERMEDEN biçimlerini denetler (uzunluk, beklenen önek/sonek, fazla karakter)."""
    beklenen = {"YT_CLIENT_ID": ("", ".apps.googleusercontent.com"), "YT_CLIENT_SECRET": ("GOCSPX-", ""), "YT_REFRESH_TOKEN": ("1//", "")}
    satirlar = []
    for ad, (onek, sonek) in beklenen.items():
        ham = os.environ.get(ad, "")
        sorun = []
        if ham != ham.strip():
            sorun.append("başında/sonunda boşluk veya satır sonu var")
        v = ham.strip()
        if any(c in v for c in "\"' =:"):
            sorun.append("tırnak, boşluk, '=' veya ':' içeriyor (etiketle birlikte kopyalanmış olabilir)")
        if onek and not v.startswith(onek):
            sorun.append(f"'{onek}' ile başlamıyor")
        if sonek and not v.endswith(sonek):
            sorun.append(f"'{sonek}' ile bitmiyor")
        satirlar.append(f"{ad}: {len(v)} karakter — " + ("; ".join(sorun) if sorun else "biçim uygun"))
    return satirlar


def verilen_izinler():
    """Anahtara verilmiş izin adları (gizli değildir): kapsam istemeden yeniler, Google'ın döndürdüğü listeyi okur."""
    import urllib.parse
    import urllib.request
    veri = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(),
                                   "client_id": os.environ["YT_CLIENT_ID"].strip(),
                                   "client_secret": os.environ["YT_CLIENT_SECRET"].strip()}).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=veri, timeout=30) as y:
        return sorted(i.rsplit("/", 1)[-1] for i in json.load(y).get("scope", "").split())


def dogrula():
    """Anahtarları denetler: kanal bilgisini okur (1 kota birimi), hiçbir şey yüklemez."""
    sonuc = {"zaman": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "mod": "dogrula", "yuklenen": [], "hata": []}
    eksik = [a for a in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if not os.environ.get(a, "").strip()]
    try:
        if eksik:
            raise RuntimeError(f"Secrets eksik veya boş: {', '.join(eksik)}")
        for satir in bicim_denetimi():
            print("  biçim:", satir)
        # İstemci kimliği gizli değildir; doğru Google projesini seçebilmek için yalnız ilk 4 hanesi yazılır.
        print("  istemci:", os.environ["YT_CLIENT_ID"].strip()[:4] + "… (Client ID'nin ilk 4 hanesi)")
        try:
            sonuc["izinler"] = verilen_izinler()
            print("  izinler:", ", ".join(sonuc["izinler"]) or "okunamadı")
        except Exception as e:  # yalnız bilgi satırı; asıl denetim aşağıda
            print("  izinler: okunamadı —", type(e).__name__)
        r = youtube_istemcisi().channels().list(part="snippet,status", mine=True).execute()
        kanallar = [{"kanal": k["snippet"]["title"], "kanal_id": k["id"],
                     "uzun_video_izni": k.get("status", {}).get("longUploadsStatus")} for k in r.get("items", [])]
        if not kanallar:
            raise RuntimeError("Anahtar geçerli ama bu hesapta YouTube kanalı yok (yanlış hesap/marka hesabı seçilmiş olabilir)")
        sonuc["kanal"] = kanallar
        for k in kanallar:
            print(f"✓ anahtarlar geçerli — kanal: «{k['kanal']}» ({k['kanal_id']})")
    except Exception as e:
        ipucu = ""
        if "invalid_client" in str(e):
            ipucu = " → YT_CLIENT_ID veya YT_CLIENT_SECRET yanlış"
        elif "invalid_grant" in str(e):
            ipucu = " → YT_REFRESH_TOKEN yanlış, süresi dolmuş ya da başka bir istemciyle alınmış"
        elif "insufficient" in str(e).lower() or "403" in str(e):
            ipucu = " → izin kapsamı eksik veya YouTube Data API v3 etkin değil"
        sonuc["hata"].append({"video": None, "neden": [f"{type(e).__name__}: {e}{ipucu}"]})
        print(f"✗ doğrulama başarısız: {type(e).__name__}: {e}{ipucu}")
    yaz_json(SONUC, sonuc)
    sys.exit(0)


GIZLILIK_IS = VIDEOLAR / "gizlilik.json"     # {"<klasör>": "unlisted" | "public" | "private" | "sira" (sıradaki boş yayın saati) | "<ISO yayın zamanı>" | "sil"}


def video_sil(yt, k):
    """Eski sürümü YouTube'dan kalıcı siler. Yayında ya da yayına planlı videoya dokunmaz (kayda değil YouTube'daki duruma bakar)."""
    bulunan = yt.videos().list(part="status", id=k["video_id"]).execute().get("items", [])
    if bulunan:                                       # yoksa zaten silinmiştir
        d = bulunan[0]["status"]
        if d["privacyStatus"] == "public" or d.get("publishAt"):
            raise RuntimeError("yayında ya da yayına planlı video silinmez; önce liste dışı yapılmalı")
        yt.videos().delete(id=k["video_id"]).execute()
    k["silinen_id"] = k.pop("video_id")               # satır kalır: klasör yeniden yüklenmez, numara dolu görünür
    for a in ("url", "bekleyen_yorum", "yayin_zamani"):
        k.pop(a, None)
    k["gizlilik"] = "silindi"


def gizlilik_uygula(yt, kayit, sonuc):
    """Yüklenmiş videoların görünürlüğünü değiştirir; ISO zaman verilirse o saatte yayına planlar. İşlenen satır dosyadan silinir."""
    isler = oku_json(GIZLILIK_IS, {})
    kalan = {}
    for ad, deger in isler.items():
        try:
            if ad not in kayit:
                raise RuntimeError("yuklenenler.json'da yok")
            if deger == "sil":
                yt = yt or youtube_istemcisi()
                video_sil(yt, kayit[ad])
                yaz_json(KAYIT, kayit)
                print(f"✓ {ad}: YouTube'dan silindi")
                sonuc.setdefault("gizlilik", []).append(f"{ad} → silindi")
                continue
            if deger in GIZLILIK:
                durum = {"privacyStatus": deger}
            else:
                plan = yayin_plani({"yayin_zamani": deger, "gizlilik": "public"}, kayit=kayit)
                if not plan:
                    raise RuntimeError("yayın zamanı geçmiş ya da çok yakın")
                durum = {"privacyStatus": "private", "publishAt": plan.strftime("%Y-%m-%dT%H:%M:%SZ")}
            yt = yt or youtube_istemcisi()
            yt.videos().update(part="status", body={"id": kayit[ad]["video_id"],
                                                    "status": {**durum, **BEYAN}}).execute()
            kayit[ad]["gizlilik"] = durum["privacyStatus"]
            if "publishAt" in durum:
                kayit[ad]["yayin_zamani"] = durum["publishAt"]
            yaz_json(KAYIT, kayit)
            print(f"✓ {ad}: görünürlük → {deger}")
            sonuc.setdefault("gizlilik", []).append(f"{ad} → {deger}")
        except Exception as e:
            kalan[ad] = deger
            sonuc["hata"].append({"video": ad, "neden": [f"görünürlük: {e}"]})
            print(f"✗ {ad}: görünürlük değişmedi: {e}")
    if isler:
        if kalan:
            yaz_json(GIZLILIK_IS, kalan)
        else:
            GIZLILIK_IS.unlink()
    return yt


def main():
    if "--dogrula" in sys.argv:
        dogrula()
    if "--liste" in sys.argv:
        listeleri_onar()
    if "--esitle" in sys.argv:
        listeleri_esitle()
    kuru = "--kuru" in sys.argv
    kayit = oku_json(KAYIT, {})
    sonuc = {"zaman": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "kuru": kuru, "yuklenen": [], "hata": []}
    try:
        isler = bekleyenler(kayit)
        print(f"bekleyen video: {len(isler)}")
        yt = kanal = None
        if not kuru:
            yt = ertelenen_yorumlar(kayit, sonuc)
            yt = gizlilik_uygula(yt, kayit, sonuc)
        for ad, video, meta in isler:
            hatalar, plan = denetle(meta), None
            if not hatalar:
                try:
                    plan = yayin_plani(meta, kayit=kayit)
                except ValueError:
                    hatalar = ["yayin_zamani ISO biçiminde olmalı (ör. 2026-11-17T19:00:00+03:00)"]
            if hatalar:
                sonuc["hata"].append({"video": ad, "neden": hatalar})
                print(f"✗ {ad}: {'; '.join(hatalar)}")
                continue
            if len(sonuc["yuklenen"]) >= CALISMA_SINIRI:
                print(f"… {ad}: kota sınırı ({CALISMA_SINIRI}/çalışma), sonraki çalışmaya kaldı")
                sonuc.setdefault("sirada", []).append(ad)
                continue
            boyut = video.stat().st_size / 1e6
            print(f"→ {ad}: «{meta['baslik']}» ({boyut:.1f} MB)")
            if kuru:
                continue
            try:
                yt = yt or youtube_istemcisi()
                kanal = kanal_videolari(yt) if kanal is None else kanal
                if es := kayitsiz_es(kanal, kayit, meta, plan):
                    vid, gizlilik = es["id"], es["durum"]
                    print(f"  bu video kanalda zaten var ({vid}); yeniden yüklenmedi, kaydı tamamlandı")
                else:
                    vid, gizlilik = yukle_video(yt, video, meta, plan)
                kayit[ad] = {"video_id": vid, "url": video_url(meta, vid), "tur": meta.get("tur", "short"),
                             "gizlilik": gizlilik, "zaman": time.strftime("%Y-%m-%d %H:%M")}
                if plan:
                    kayit[ad]["yayin_zamani"] = plan.strftime("%Y-%m-%dT%H:%M:%SZ")
                yaz_json(KAYIT, kayit)
                print(f"✓ yüklendi: {video_url(meta, vid)}  (durum: {gizlilik}"
                      + (f", {kayit[ad]['yayin_zamani']} UTC'de yayınlanacak)" if plan else ")"))
                ek = []
                kapak = next((VIDEOLAR / ad / k for k in ("kapak.jpg", "kapak.png") if (VIDEOLAR / ad / k).exists()), None)
                for adim, is_ in (("kapak", lambda: kapak and meta.get("tur", "short") == "video" and kapak_yukle(yt, vid, kapak)),
                                  ("oynatma listesi", lambda: meta.get("oynatma_listesi") and listeye_ekle(yt, vid, meta["oynatma_listesi"])),
                                  ("yorum", lambda: meta.get("yorum") and not plan and yorum_yaz(yt, vid, meta["yorum"])),
                                  ("eskiyi gizle", lambda: meta.get("eskiyi_gizle") and eskiyi_gizle(yt, kayit, meta["eskiyi_gizle"]))):
                    try:
                        is_()
                    except Exception as e:            # yükleme başarılı; ek adım hatası videoyu düşürmez
                        ek.append(f"{adim}: {e}")
                        print(f"  ! {adim} eklenemedi: {e}")
                kayit[ad]["ek_hatalar"] = ek
                if plan and meta.get("yorum"):
                    kayit[ad]["bekleyen_yorum"] = meta["yorum"]   # yayından sonraki ilk çalışmada yazılır
                yaz_json(KAYIT, kayit)
                sonuc["yuklenen"].append({"video": ad, **kayit[ad]})
            except Exception as e:
                sonuc["hata"].append({"video": ad, "neden": [f"{type(e).__name__}: {e}"]})
                print(f"✗ {ad} yüklenemedi: {type(e).__name__}: {e}")
                if "quotaExceeded" in str(e) or "uploadLimitExceeded" in str(e):
                    break                             # kota bitti: kalanları denemek boşuna

    except Exception as e:
        sonuc["hata"].append({"video": None, "neden": [f"{type(e).__name__}: {e}"]})
        print(f"✗ genel hata: {e}")
    yaz_json(SONUC, sonuc)
    print(f"bitti: {len(sonuc['yuklenen'])} yüklendi, {len(sonuc['hata'])} hata")
    sys.exit(0)


if __name__ == "__main__":
    main()
