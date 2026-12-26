# Hepsini birden onaylama seçeneği bilerek yok, her cevabı okuyup öyle gönderiyoruz.

import hashlib
import json
import re
import sqlite3
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path

from .metin import sadelestir, temizle
from .veritabani import simdi, sorgu

_BOSLUK = re.compile(r"\[[^\]]+\]")  # [gün ve saat yaz] gibi doldurulacak yerler


class GonderimHatasi(Exception):
    pass


def sablonlari_oku(yol: str | Path | None = None) -> dict:
    kaynak = Path(yol) if yol else files("yorum_asistani").joinpath("sablonlar.json")
    return json.loads(kaynak.read_text(encoding="utf-8"))


def taslak_metni(yorum_id: str, kategori: str, metin: str, sablonlar: dict) -> str:
    if kategori == "soru":
        sade = sadelestir(metin)
        for kayit in sablonlar["sss"]:
            if any(a in sade for a in kayit["anahtarlar"]):
                return kayit["cevap"]
    secenekler = sablonlar[kategori]
    # herkese aynı cümle gitmesin, ama aynı yoruma hep aynı taslak çıksın
    return secenekler[int(hashlib.sha256(yorum_id.encode()).hexdigest(), 16) % len(secenekler)]


def taslak_hazirla(db: sqlite3.Connection, sablonlar: dict) -> int:
    adaylar = db.execute(sorgu("taslak_adaylari")).fetchall()
    with db:
        db.executemany(
            "INSERT INTO taslaklar (yorum_id, metin) VALUES (?, ?)",
            [(a["yorum_id"], taslak_metni(*a, sablonlar)) for a in adaylar],
        )
    return len(adaylar)


def _karar(db: sqlite3.Connection, yorum_id: str, metin: str, durum: str) -> None:
    with db:
        db.execute(
            "UPDATE taslaklar SET metin = ?, durum = ?, karar_tarihi = ? "
            "WHERE yorum_id = ? AND durum = 'bekliyor'",
            (metin, durum, simdi(), yorum_id),
        )


def tek_tek_onayla(
    db: sqlite3.Connection,
    sor: Callable[[str], str] = input,
    yaz: Callable[[str], None] = print,
) -> dict[str, int]:
    sayac = {"onaylandi": 0, "reddedildi": 0, "atlandi": 0}
    bekleyen = db.execute(
        """SELECT t.yorum_id, t.metin AS taslak, y.metin AS yorum, y.kategori, v.baslik
           FROM taslaklar t JOIN yorumlar y USING (yorum_id) JOIN videolar v USING (video_id)
           WHERE t.durum = 'bekliyor' ORDER BY t.rowid"""
    ).fetchall()
    for no, s in enumerate(bekleyen, 1):
        metin = s["taslak"]
        yaz(f"\n[{no}/{len(bekleyen)}] {s['baslik']} · {s['kategori']}\nYorum : {s['yorum']}")
        while True:
            yaz(f"Taslak: {metin}")
            secim = sor("(o)nayla  (d)üzenle  (r)eddet  (a)tla  (q) çık > ").strip().lower()
            if secim == "o":
                if _BOSLUK.search(metin):
                    yaz("Bu taslakta doldurulacak [köşeli parantez] var, önce düzenle.")
                    continue
                _karar(db, s["yorum_id"], metin, "onaylandi")
                sayac["onaylandi"] += 1
            elif secim == "d":
                metin = temizle(sor("Yeni metin: ")) or metin
                continue
            elif secim == "r":
                _karar(db, s["yorum_id"], metin, "reddedildi")
                sayac["reddedildi"] += 1
            elif secim == "a":
                sayac["atlandi"] += 1
            elif secim == "q":
                return sayac
            else:
                continue
            break
    return sayac


def onaylananlar(db: sqlite3.Connection, en_fazla: int) -> list[sqlite3.Row]:
    return db.execute(
        """SELECT t.yorum_id, t.metin, y.metin AS yorum
           FROM taslaklar t JOIN yorumlar y USING (yorum_id)
           WHERE t.durum = 'onaylandi' ORDER BY t.karar_tarihi, t.rowid LIMIT ?""",
        (en_fazla,),
    ).fetchall()


def gonder(
    db: sqlite3.Connection, cevapla: Callable[[str, str], object], en_fazla: int = 20
) -> tuple[int, list[str]]:
    # Önce "gonderiliyor" yapıyoruz. İnternet tam o sırada koparsa cevap gitti mi bilemeyiz,
    # kayıt orada kalsın ki aynı cevap ikinci kez gitmesin.
    giden, hatalar = 0, []
    for s in onaylananlar(db, en_fazla):
        kimlik = (s["yorum_id"],)
        with db:
            db.execute("UPDATE taslaklar SET durum = 'gonderiliyor' WHERE yorum_id = ?", kimlik)
        try:
            cevapla(s["yorum_id"], s["metin"])
        except GonderimHatasi as hata:
            with db:
                db.execute("UPDATE taslaklar SET durum = 'onaylandi' WHERE yorum_id = ?", kimlik)
            hatalar.append(f"{s['yorum_id']}: {hata}")
            continue
        with db:
            db.execute("UPDATE taslaklar SET durum = 'gonderildi' WHERE yorum_id = ?", kimlik)
        giden += 1
    return giden, hatalar
