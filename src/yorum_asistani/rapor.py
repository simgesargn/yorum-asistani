import html
import re
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # pencere açmadan dosyaya çiz
import matplotlib.pyplot as plt
import pandas as pd

from .siniflandirma import KATEGORILER
from .veritabani import sorgu

ETIKET = {
    "oy": "Oy",
    "soru": "Soru",
    "ovgu": "Övgü",
    "elestiri": "Eleştiri",
    "spam": "Spam",
    "diger": "Diğer",
}
MAVI, GRI, YAZI, SOLUK = "#257de0", "#c9ccd1", "#191919", "#666666"


def tablo(db: sqlite3.Connection, ad: str) -> pd.DataFrame:
    return pd.read_sql_query(sorgu(ad), db)


def oy_tablosu(db: sqlite3.Connection, video_id: str, secenekler: str) -> pd.DataFrame:
    oylar = tablo(db, "oy_sonucu")
    oylar = oylar[oylar["video_id"] == video_id].set_index("oy")
    # hiç oy almayan şık da tabloda 0 olarak görünsün
    return oylar.reindex(secenekler.split(","))[["oy_sayisi", "yuzde"]].fillna(0)


def kategori_tablosu(db: sqlite3.Connection) -> pd.DataFrame:
    return (
        tablo(db, "kategori_dagilimi")
        .pivot(index="video_id", columns="kategori", values="adet")
        .reindex(columns=list(KATEGORILER))
        .fillna(0)
        .astype(int)
    )


def kazanan_metni(oylar: pd.DataFrame) -> str:
    if oylar["oy_sayisi"].sum() == 0:
        return "Henüz oy yok"
    en_cok = oylar["oy_sayisi"].max()
    kazananlar = list(oylar.index[oylar["oy_sayisi"] == en_cok])
    if len(kazananlar) > 1:
        return f"Berabere: {' ve '.join(kazananlar)} ({en_cok:.0f} oy)"
    return f"Kazanan: {kazananlar[0]} (%{oylar.loc[kazananlar[0], 'yuzde']:.0f})"


def _cubuk(eksen, etiketler, degerler, renkler, baslik):
    cizim = eksen.barh(etiketler, degerler, color=renkler, height=0.085 * len(etiketler))
    eksen.bar_label(cizim, fmt="%.0f", padding=4, color=YAZI, fontsize=10)
    eksen.invert_yaxis()
    eksen.set_title(baslik, loc="left", fontsize=11, color=YAZI)
    eksen.set_xlim(0, max([*degerler, 1]) * 1.15)
    eksen.xaxis.set_visible(False)
    eksen.tick_params(axis="y", length=0, labelcolor=YAZI, labelsize=10)
    eksen.spines[["top", "right", "bottom"]].set_visible(False)
    eksen.spines["left"].set_color(GRI)


def grafik(baslik: str, oylar: pd.DataFrame, kategoriler: pd.Series, yol: Path) -> None:
    sekil, (sol, sag) = plt.subplots(1, 2, figsize=(9, 3.4), facecolor="white")
    en_cok = oylar["oy_sayisi"].max()
    renkler = [MAVI if n == en_cok and n > 0 else GRI for n in oylar["oy_sayisi"]]
    _cubuk(sol, list(oylar.index), list(oylar["oy_sayisi"]), renkler, kazanan_metni(oylar))
    sirali = kategoriler.sort_values(ascending=False, kind="stable")
    _cubuk(sag, [ETIKET[k] for k in sirali.index], list(sirali), MAVI, "Yorum türleri (adet)")
    sekil.suptitle(baslik, x=0.02, ha="left", fontsize=13, fontweight="bold", color=YAZI)
    sekil.tight_layout(w_pad=3)
    sekil.savefig(yol, dpi=150)
    plt.close(sekil)


def _guvenli(metin: str, uzunluk: int = 120) -> str:
    # yorumun içindeki html ya da markdown raporu bozmasın
    tek_satir = " ".join(metin.split())
    kisa = tek_satir if len(tek_satir) <= uzunluk else tek_satir[: uzunluk - 1] + "…"
    return re.sub(r"([\\`*_\[\]|#])", r"\\\1", html.escape(kisa, quote=False))


def rapor_yaz(db: sqlite3.Connection, klasor: str | Path) -> Path:
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    ozet = tablo(db, "video_ozeti")
    kategoriler = kategori_tablosu(db)
    one_cikan = tablo(db, "one_cikanlar")
    tablo(db, "oy_sonucu").to_csv(klasor / "oylar.csv", index=False)
    ozet.to_csv(klasor / "ozet.csv", index=False)

    satirlar = ["# Yorum raporu", ""]
    for v in ozet.itertuples():
        oylar = oy_tablosu(db, v.video_id, v.secenekler)
        turler = (
            kategoriler.loc[v.video_id]
            if v.video_id in kategoriler.index
            else pd.Series(0, index=list(KATEGORILER))
        )
        resim = f"{v.video_id}.png"
        grafik(v.baslik, oylar, turler, klasor / resim)
        satirlar += [
            f"## {_guvenli(v.baslik)}",
            "",
            f"**{kazanan_metni(oylar)}**",
            "",
            (
                f"{v.yorum_sayisi} yorum, {v.tekil_izleyici} farklı izleyici, "
                f"{v.oy_veren} kişi oy verdi, {v.cevapsiz_soru} soru cevap bekliyor."
            ),
            "",
            f"![Oylar ve yorum türleri]({resim})",
            "",
            "| Şık | Oy | Yüzde |",
            "|---|---:|---:|",
            *(f"| {o.Index} | {o.oy_sayisi:.0f} | %{o.yuzde:.1f} |" for o in oylar.itertuples()),
            "",
            "En çok beğenilen yorumlar:",
            "",
            *(
                f"- {_guvenli(y.metin)} ({ETIKET[y.kategori].lower()}, {y.begeni} beğeni)"
                for y in one_cikan[one_cikan["video_id"] == v.video_id].itertuples()
            ),
            "",
        ]
    yol = klasor / "rapor.md"
    yol.write_text("\n".join(satirlar), encoding="utf-8")
    return yol
