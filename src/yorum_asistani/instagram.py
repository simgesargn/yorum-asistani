# TASLAK: Gerçek hesapla henüz denenmedi, komut satırına bağlı değil.
# Yalnız okuma var. Resmi Graph API: GET /<IG_MEDIA_ID>/comments
# Gerekenler: profesyonel hesap, instagram_basic ve instagram_manage_comments izinleri.

import json
import urllib.parse
import urllib.request
from collections.abc import Callable

from .veritabani import Yorum

ADRES = "https://graph.facebook.com"
ALANLAR = "id,text,timestamp,like_count,from,replies{id,text,timestamp,like_count,from}"


def getir(yol: str, parametreler: dict, token: str) -> dict:
    # token'ı adrese değil başlığa koyuyoruz, adresler loglara yazılabiliyor
    istek = urllib.request.Request(
        f"{ADRES}/{yol}?{urllib.parse.urlencode(parametreler)}",
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(istek, timeout=30) as cevap:
        return json.load(cevap)


def _cevir(oge: dict, medya_id: str, hesap_id: str, ust: str | None = None) -> Yorum:
    yazar = (oge.get("from") or {}).get("id") or oge["id"]
    return Yorum(
        yorum_id=oge["id"],
        video_id=medya_id,
        yazar_id=yazar,
        metin=oge.get("text", ""),
        begeni=oge.get("like_count", 0),
        yayin_tarihi=oge["timestamp"],
        ust_yorum_id=ust,
        sahip_mi=yazar == hesap_id,
    )


def yorumlari_getir(
    medya_id: str, hesap_id: str, token: str, getir: Callable[[str, dict, str], dict] = getir
) -> list[Yorum]:
    sonuc = []
    parametreler = {"fields": ALANLAR, "limit": 50}
    while True:
        sayfa = getir(f"{medya_id}/comments", parametreler, token)
        for oge in sayfa.get("data", []):
            sonuc.append(_cevir(oge, medya_id, hesap_id))
            for cevap in oge.get("replies", {}).get("data", []):
                sonuc.append(_cevir(cevap, medya_id, hesap_id, ust=oge["id"]))
        sayfalama = sayfa.get("paging", {})
        if "next" not in sayfalama:
            return sonuc
        parametreler["after"] = sayfalama["cursors"]["after"]
