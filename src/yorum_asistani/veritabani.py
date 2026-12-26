import hashlib
import secrets
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from importlib.resources import files
from pathlib import Path

from .metin import temizle
from .siniflandirma import siniflandir


@dataclass
class Video:
    video_id: str
    baslik: str
    yayin_tarihi: str


@dataclass
class Yorum:
    yorum_id: str
    video_id: str
    yazar_id: str = field(repr=False)  # veritabanına yazılmıyor, sadece özeti yazılıyor
    metin: str
    begeni: int
    yayin_tarihi: str
    ust_yorum_id: str | None = None
    sahip_mi: bool = False


def simdi() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sorgu(ad: str) -> str:
    return files("yorum_asistani").joinpath("sorgular", f"{ad}.sql").read_text(encoding="utf-8")


def ac(yol: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(yol)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(files("yorum_asistani").joinpath("sema.sql").read_text(encoding="utf-8"))
    with db:
        db.execute("INSERT OR IGNORE INTO ayarlar VALUES ('tuz', ?)", (secrets.token_hex(16),))
    return db


def _yazar_ozeti(db: sqlite3.Connection, yazar_id: str) -> str:
    tuz = db.execute("SELECT deger FROM ayarlar WHERE anahtar = 'tuz'").fetchone()[0]
    return hashlib.sha256(f"{tuz}:{yazar_id}".encode()).hexdigest()[:16]


def video_kaydet(db: sqlite3.Connection, video: Video, secenekler: str | None = None) -> None:
    with db:
        db.execute(
            """INSERT INTO videolar VALUES (?, ?, ?, COALESCE(?, 'A,B,C'))
               ON CONFLICT(video_id) DO UPDATE SET
                 baslik = excluded.baslik,
                 yayin_tarihi = excluded.yayin_tarihi,
                 secenekler = COALESCE(?, secenekler)""",
            (video.video_id, temizle(video.baslik), video.yayin_tarihi, secenekler, secenekler),
        )


def yorumlari_esitle(db: sqlite3.Connection, video_id: str, yorumlar: Iterable[Yorum]) -> int:
    satir = db.execute("SELECT secenekler FROM videolar WHERE video_id = ?", (video_id,)).fetchone()
    secenekler = tuple(satir["secenekler"].split(","))
    zaman = simdi()
    gelen = []
    with db:
        for y in yorumlar:
            metin = temizle(y.metin)
            kategori, oy = siniflandir(metin, secenekler)
            db.execute(
                """INSERT INTO yorumlar VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(yorum_id) DO UPDATE SET
                     metin = excluded.metin, begeni = excluded.begeni,
                     cekilme_tarihi = excluded.cekilme_tarihi,
                     kategori = excluded.kategori, oy = excluded.oy""",
                (y.yorum_id, video_id, y.ust_yorum_id, _yazar_ozeti(db, y.yazar_id),
                 int(y.sahip_mi), metin, y.begeni, y.yayin_tarihi, zaman, kategori, oy),
            )
            gelen.append(y.yorum_id)
        # YouTube'da silinen yorum burada da kalmasın
        db.execute("CREATE TEMP TABLE IF NOT EXISTS gelen (yorum_id TEXT PRIMARY KEY)")
        db.execute("DELETE FROM gelen")
        db.executemany("INSERT OR IGNORE INTO gelen VALUES (?)", ((i,) for i in gelen))
        db.execute(
            "DELETE FROM yorumlar WHERE video_id = ? "
            "AND yorum_id NOT IN (SELECT yorum_id FROM gelen)",
            (video_id,),
        )
    return len(gelen)


def eskileri_sil(db: sqlite3.Connection, gun: int = 30) -> int:
    # YouTube API verisi yenilenmeden en fazla 30 gün saklanabiliyor
    sinir = (datetime.now(timezone.utc) - timedelta(days=gun)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with db:
        return db.execute("DELETE FROM yorumlar WHERE cekilme_tarihi < ?", (sinir,)).rowcount
