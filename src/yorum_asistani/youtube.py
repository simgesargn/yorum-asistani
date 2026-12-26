# Yorum okumak için API anahtarı yetiyor, cevap yazmak için hesapla giriş (OAuth) gerekiyor.

import os
from collections.abc import Iterator
from pathlib import Path

from .taslak import GonderimHatasi
from .veritabani import Video, Yorum

YAZMA_IZNI = ["https://www.googleapis.com/auth/youtube.force-ssl"]


class YouTubeHatasi(Exception):
    def __init__(self, mesaj, kod=None):
        super().__init__(mesaj)
        self.kod = kod


def _kutuphane():
    try:
        from googleapiclient import discovery, errors
    except ImportError as hata:
        raise YouTubeHatasi('Önce şunu çalıştır: pip install -e ".[youtube]"') from hata
    return discovery, errors


def okuma_servisi(api_anahtari: str):
    discovery, _ = _kutuphane()
    return discovery.build("youtube", "v3", developerKey=api_anahtari, cache_discovery=False)


def yazma_servisi(istemci_dosyasi: str, token_dosyasi: str):
    discovery, _ = _kutuphane()
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token = Path(token_dosyasi)
    kimlik = (
        Credentials.from_authorized_user_file(str(token), YAZMA_IZNI) if token.exists() else None
    )
    if not kimlik or not kimlik.valid:
        if kimlik and kimlik.expired and kimlik.refresh_token:
            kimlik.refresh(Request())
        else:
            if not Path(istemci_dosyasi).exists():
                raise YouTubeHatasi(f"OAuth istemci dosyası bulunamadı: {istemci_dosyasi}")
            akis = InstalledAppFlow.from_client_secrets_file(istemci_dosyasi, YAZMA_IZNI)
            kimlik = akis.run_local_server(port=0)
        # token dosyasını benden başkası okuyamasın (0600)
        with os.fdopen(os.open(token, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(kimlik.to_json())
    return discovery.build("youtube", "v3", credentials=kimlik, cache_discovery=False)


def _calistir(istek):
    _, errors = _kutuphane()
    try:
        return istek.execute()
    except errors.HttpError as hata:
        ayrinti = getattr(hata, "error_details", None)
        neden = ayrinti[0].get("reason", "") if isinstance(ayrinti, list) and ayrinti else ""
        # orijinal hatada adresle birlikte API anahtarı da yazıyor, ekrana basmıyoruz
        kod = int(hata.resp.status)
        raise YouTubeHatasi(f"YouTube API hatası {kod} {neden}".strip(), kod) from None


def _sayfalar(kaynak, **parametreler) -> Iterator[dict]:
    while True:
        cevap = _calistir(kaynak.list(**parametreler))
        yield from cevap.get("items", [])
        if not cevap.get("nextPageToken"):
            return
        parametreler["pageToken"] = cevap["nextPageToken"]


def son_videolar(servis, kanal_id: str, adet: int) -> list[str]:
    kanallar = _calistir(servis.channels().list(part="contentDetails", id=kanal_id)).get("items")
    if not kanallar:
        raise YouTubeHatasi("Kanal bulunamadı, KANAL_ID değerini kontrol et.")
    liste = kanallar[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    kimlikler = []
    for oge in _sayfalar(
        servis.playlistItems(), part="contentDetails", playlistId=liste, maxResults=50
    ):
        kimlikler.append(oge["contentDetails"]["videoId"])
        if len(kimlikler) >= adet:
            break
    return kimlikler


def video_bilgisi(servis, video_id: str, kanal_id: str) -> Video:
    ogeler = _calistir(servis.videos().list(part="snippet", id=video_id)).get("items")
    if not ogeler:
        raise YouTubeHatasi(f"Video bulunamadı: {video_id}")
    bilgi = ogeler[0]["snippet"]
    if bilgi["channelId"] != kanal_id:
        raise YouTubeHatasi(f"{video_id} senin kanalına ait değil, atlandı.")
    return Video(video_id, bilgi["title"], bilgi["publishedAt"])


def _yorum(oge: dict, video_id: str, kanal_id: str, ust: str | None) -> Yorum:
    s = oge["snippet"]
    # kanal kimliği gelmezse yorumun kimliğini kullan
    yazar = (s.get("authorChannelId") or {}).get("value") or oge["id"]
    return Yorum(
        yorum_id=oge["id"],
        video_id=video_id,
        yazar_id=yazar,
        metin=s.get("textOriginal") or s.get("textDisplay", ""),
        begeni=s.get("likeCount", 0),
        yayin_tarihi=s["publishedAt"],
        ust_yorum_id=ust,
        sahip_mi=yazar == kanal_id,
    )


def yorumlari_getir(servis, video_id: str, kanal_id: str) -> list[Yorum]:
    sonuc = []
    for dizi in _sayfalar(
        servis.commentThreads(),
        part="snippet,replies",
        videoId=video_id,
        maxResults=100,
        textFormat="plainText",
    ):
        ust = dizi["snippet"]["topLevelComment"]
        sonuc.append(_yorum(ust, video_id, kanal_id, None))
        cevaplar = dizi.get("replies", {}).get("comments", [])
        # ilk istekte cevapların hepsi gelmeyebiliyor, eksikse ayrıca çekiyoruz
        if dizi["snippet"].get("totalReplyCount", 0) > len(cevaplar):
            cevaplar = _sayfalar(
                servis.comments(),
                part="snippet",
                parentId=ust["id"],
                maxResults=100,
                textFormat="plainText",
            )
        sonuc.extend(_yorum(c, video_id, kanal_id, ust["id"]) for c in cevaplar)
    return sonuc


def sahipligi_dogrula(servis, kanal_id: str) -> None:
    # yanlış hesapla giriş yapıldıysa hiçbir şey gönderme
    kanallar = _calistir(servis.channels().list(part="id", mine=True)).get("items", [])
    if kanal_id not in {k["id"] for k in kanallar}:
        raise YouTubeHatasi("Giriş yapılan hesap KANAL_ID ile eşleşmiyor, gönderim durduruldu.")


def cevap_gonderici(servis):
    def cevapla(yorum_id: str, metin: str) -> None:
        govde = {"snippet": {"parentId": yorum_id, "textOriginal": metin}}
        try:
            _calistir(servis.comments().insert(part="snippet", body=govde))
        except YouTubeHatasi as hata:
            # 4xx ise cevap kesin gitmedi. 5xx ise belli değil, tekrar denemiyoruz
            if hata.kod and 400 <= hata.kod < 500:
                raise GonderimHatasi(str(hata)) from None
            raise

    return cevapla
