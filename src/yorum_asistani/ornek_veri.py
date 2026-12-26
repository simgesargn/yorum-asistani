# Demo için uydurma videolar ve yorumlar. Hiçbiri gerçek bir izleyiciye ait değil.

import csv
import sqlite3
from importlib.resources import files

import pandas as pd

from .siniflandirma import KATEGORILER, siniflandir
from .veritabani import Video, Yorum, video_kaydet, yorumlari_esitle

VIDEOLAR = [
    (Video("ornek-1", "Bölüm 1: Kayıp Anahtar", "2026-01-05T17:00:00Z"), "A,B,C"),
    (Video("ornek-2", "Bölüm 2: Gece Treni", "2026-01-12T17:00:00Z"), "A,B,C"),
    (Video("ornek-3", "Bölüm 3: İki Kapı", "2026-01-19T17:00:00Z"), "A,B"),
]


def satirlari_oku() -> list[dict]:
    dosya = files("yorum_asistani").joinpath("ornek", "yorumlar.csv")
    with dosya.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def yukle(db: sqlite3.Connection) -> int:
    satirlar = satirlari_oku()
    toplam = 0
    for video, secenekler in VIDEOLAR:
        video_kaydet(db, video, secenekler)
        toplam += yorumlari_esitle(
            db,
            video.video_id,
            [
                Yorum(
                    yorum_id=s["yorum_id"],
                    video_id=s["video_id"],
                    yazar_id=s["yazar"],
                    metin=s["metin"],
                    begeni=int(s["begeni"]),
                    yayin_tarihi=s["tarih"],
                    ust_yorum_id=s["ust_yorum_id"] or None,
                    sahip_mi=s["yazar"] == "kanal_sahibi",
                )
                for s in satirlar
                if s["video_id"] == video.video_id
            ],
        )
    return toplam


def degerlendir() -> tuple[pd.DataFrame, float, list[dict]]:
    """Elle verilen etiketlerle kuralların sonucunu karşılaştırır."""
    secenekler = {v.video_id: tuple(s.split(",")) for v, s in VIDEOLAR}
    satirlar = [s for s in satirlari_oku() if s["yazar"] != "kanal_sahibi"]
    for s in satirlar:
        s["tahmin"], oy = siniflandir(s["metin"], secenekler[s["video_id"]])
        s["tahmin_oy"] = oy or ""
    df = pd.DataFrame(satirlar)
    olcum = []
    for k in KATEGORILER:
        dogru = int(((df.etiket == k) & (df.tahmin == k)).sum())
        tahmin, gercek = int((df.tahmin == k).sum()), int((df.etiket == k).sum())
        olcum.append(
            {
                "kategori": k,
                "adet": gercek,
                "kesinlik": dogru / tahmin if tahmin else 0.0,
                "duyarlilik": dogru / gercek if gercek else 0.0,
            }
        )
    hatalar = [s for s in satirlar if s["etiket"] != s["tahmin"] or s["oy"] != s["tahmin_oy"]]
    return pd.DataFrame(olcum), float((df.oy == df.tahmin_oy).mean()), hatalar
