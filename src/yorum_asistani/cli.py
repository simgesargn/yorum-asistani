import argparse
import os
import re
import sys
from pathlib import Path

from . import ornek_veri, taslak, veritabani, youtube


def env_oku(yol: str = ".env") -> None:
    if not Path(yol).exists():
        return
    for satir in Path(yol).read_text(encoding="utf-8").splitlines():
        ad, esittir, deger = satir.partition("=")
        if esittir and not ad.lstrip().startswith("#"):
            os.environ.setdefault(ad.strip(), deger.strip().strip("\"'"))


def ayar(ad: str, varsayilan: str | None = None) -> str:
    deger = os.environ.get(ad) or varsayilan
    if not deger:
        raise SystemExit(f"{ad} boş. .env.example dosyasını .env olarak kopyalayıp doldur.")
    return deger


def veritabani_ac():
    return veritabani.ac(ayar("VERITABANI", "yorumlar.db"))


def secenek_listesi(metin: str) -> str:
    harfler = [h.strip().upper() for h in metin.split(",")]
    if len(harfler) < 2 or any(not re.fullmatch("[A-Z]", h) for h in harfler):
        raise argparse.ArgumentTypeError("Şıkları A,B,C gibi yaz.")
    return ",".join(dict.fromkeys(harfler))


def pozitif(metin: str) -> int:
    if not metin.isdigit() or int(metin) < 1:
        raise argparse.ArgumentTypeError("1 veya daha büyük bir sayı yaz.")
    return int(metin)


def demo(args) -> None:
    from .rapor import rapor_yaz

    db = veritabani.ac(":memory:")
    adet = ornek_veri.yukle(db)
    print(f"{adet} uydurma yorum yüklendi (gerçek veri yok, internet kullanılmadı).\n")
    yol = rapor_yaz(db, args.klasor)
    for v in db.execute(veritabani.sorgu("oy_sonucu")):
        isaret = "<" if v["derece"] == 1 else ""
        print(f"{v['baslik']:<26} {v['oy']}  {v['oy_sayisi']:>2} oy  %{v['yuzde']:<5} {isaret}")
    hazir = taslak.taslak_hazirla(db, taslak.sablonlari_oku())
    print(f"\n{hazir} cevap taslağı hazırlandı, hepsi onay bekliyor. İlk üçü:")
    for t in db.execute(
        "SELECT y.metin AS yorum, t.metin AS cevap FROM taslaklar t "
        "JOIN yorumlar y USING (yorum_id) ORDER BY t.rowid LIMIT 3"
    ):
        print(f"\n  Yorum : {t['yorum']}\n  Taslak: {t['cevap']}")
    print(f"\nRapor: {yol}")


def cek(args) -> None:
    kanal = ayar("KANAL_ID")
    servis = youtube.okuma_servisi(ayar("YOUTUBE_API_KEY"))
    db = veritabani_ac()
    for video_id in args.video or youtube.son_videolar(servis, kanal, args.son):
        try:
            video = youtube.video_bilgisi(servis, video_id, kanal)
            yorumlar = youtube.yorumlari_getir(servis, video_id, kanal)
        except youtube.YouTubeHatasi as hata:
            print(f"{video_id}: {hata}")
            continue
        veritabani.video_kaydet(db, video, args.secenekler)
        print(f"{video.baslik}: {veritabani.yorumlari_esitle(db, video_id, yorumlar)} yorum")
    silinen = veritabani.eskileri_sil(db)
    if silinen:
        print(f"30 gündür yenilenmeyen {silinen} yorum silindi.")


def rapor(args) -> None:
    from .rapor import rapor_yaz

    print(f"Rapor: {rapor_yaz(veritabani_ac(), args.klasor)}")


def taslak_cikar(args) -> None:
    sablonlar = taslak.sablonlari_oku(os.environ.get("SABLON_DOSYASI") or None)
    print(f"{taslak.taslak_hazirla(veritabani_ac(), sablonlar)} yeni taslak onay bekliyor.")


def onayla(args) -> None:
    # "yes o | yorum-asistani onayla" gibi bir şeyle hepsi birden geçilemesin
    if not sys.stdin.isatty():
        raise SystemExit("Onay yalnız terminalde, elle verilebilir.")
    sayac = taslak.tek_tek_onayla(veritabani_ac())
    print(", ".join(f"{ad}: {adet}" for ad, adet in sayac.items()))


def gonder(args) -> None:
    db = veritabani_ac()
    bekleyen = taslak.onaylananlar(db, args.en_fazla)
    if not bekleyen:
        print("Onaylanmış cevap yok.")
        return
    if not args.gercekten:
        for s in bekleyen:
            print(f"- {s['yorum']}\n  > {s['metin']}")
        print(f"\n{len(bekleyen)} cevap hazır. Göndermek için --gercekten ekle.")
        return
    servis = youtube.yazma_servisi(
        ayar("OAUTH_ISTEMCI_DOSYASI", "client_secret.json"),
        ayar("OAUTH_TOKEN_DOSYASI", "token.json"),
    )
    youtube.sahipligi_dogrula(servis, ayar("KANAL_ID"))
    giden, hatalar = taslak.gonder(db, youtube.cevap_gonderici(servis), args.en_fazla)
    print(f"{giden} cevap gönderildi.")
    for h in hatalar:
        print(f"Gönderilemedi, {h}")


def temizle(args) -> None:
    print(f"{veritabani.eskileri_sil(veritabani_ac(), args.gun)} yorum silindi.")


def degerlendir(args) -> None:
    olcum, oy_dogrulugu, hatalar = ornek_veri.degerlendir()
    print(olcum.to_string(index=False, float_format="%.2f"))
    print(f"\nOy doğruluğu: {oy_dogrulugu:.2f}\n\nYanlış bilinenler:")
    for h in hatalar:
        print(f"- {h['metin']}  (doğrusu {h['etiket']}, tahmin {h['tahmin']})")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="yorum-asistani")
    alt = p.add_subparsers(required=True, metavar="komut")

    k = alt.add_parser("demo", help="uydurma veriyle dene, anahtar gerekmez")
    k.add_argument("--klasor", default="demo-cikti")
    k.set_defaults(calis=demo)

    k = alt.add_parser("cek", help="kendi videolarının yorumlarını çek")
    k.add_argument("--video", action="append", metavar="ID", help="birden çok kez yazılabilir")
    k.add_argument("--son", type=pozitif, default=5, help="son kaç video (varsayılan 5)")
    k.add_argument("--secenekler", type=secenek_listesi, help="oylama şıkları, örnek: A,B")
    k.set_defaults(calis=cek)

    k = alt.add_parser("rapor", help="video bazında rapor ve grafik üret")
    k.add_argument("--klasor", default="raporlar")
    k.set_defaults(calis=rapor)

    alt.add_parser("taslak", help="cevap taslağı hazırla").set_defaults(calis=taslak_cikar)
    alt.add_parser("onayla", help="taslakları tek tek incele").set_defaults(calis=onayla)

    k = alt.add_parser("gonder", help="onayladığın cevapları listele ya da gönder")
    k.add_argument("--gercekten", action="store_true", help="bu olmadan yalnız listeler")
    k.add_argument("--en-fazla", type=pozitif, default=20)
    k.set_defaults(calis=gonder)

    k = alt.add_parser("temizle", help="uzun süredir yenilenmeyen yorumları sil")
    k.add_argument("--gun", type=pozitif, default=30)
    k.set_defaults(calis=temizle)

    alt.add_parser("degerlendir", help="sınıflandırmayı örnek veride ölç").set_defaults(
        calis=degerlendir
    )

    args = p.parse_args(argv)
    env_oku()
    try:
        args.calis(args)
    except youtube.YouTubeHatasi as hata:
        print(hata, file=sys.stderr)
        return 1
    return 0
