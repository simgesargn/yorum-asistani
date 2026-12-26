import pytest

from yorum_asistani.ornek_veri import degerlendir
from yorum_asistani.siniflandirma import oy_bul, siniflandir


@pytest.mark.parametrize(
    "metin, beklenen",
    [
        ("A", "A"),
        ("b!!", "B"),
        ("C C C", "C"),
        ("🅱️", "B"),
        ("bence C", "C"),
        ("B şıkkı", "B"),
        ("A'yı seçiyorum", "A"),
        ("B, çok merak ettim", "B"),
        ("Bu sefer B", "B"),
        ("A değil B", "B"),
        ("C OLSUN", "C"),
    ],
)
def test_oy_sayilir(metin, beklenen):
    assert oy_bul(metin) == beklenen


@pytest.mark.parametrize(
    "metin",
    [
        "a çok güzel olmuş",
        "A ya da B",
        "A mı B mi?",
        "A mı olacak?",
        "C olmasın",
        "Ç",
        "D",
        "abla nerede",
        "ABC kanalı",
        "",
    ],
)
def test_oy_sayilmaz(metin):
    assert oy_bul(metin) is None


def test_videoda_olmayan_sik_sayilmaz():
    assert oy_bul("C", ("A", "B")) is None


@pytest.mark.parametrize(
    "metin, kategori",
    [
        ("Yeni bölüm ne zaman", "soru"),
        ("ÇOK GÜZEL", "ovgu"),
        ("cok guzel", "ovgu"),
        ("hiç güzel değil", "elestiri"),
        ("kötü değil", "ovgu"),
        ("sıkıcı", "elestiri"),
        ("kanalıma abone olun", "spam"),
        ("günaydın", "diger"),
    ],
)
def test_kategori(metin, kategori):
    assert siniflandir(metin).kategori == kategori


def test_soru_icindeki_oy_kaybolmaz():
    assert siniflandir("B olsun, yeni bölüm ne zaman?") == ("soru", "B")


def test_spam_oy_kullanamaz():
    assert siniflandir("A olsun, kanalıma da abone olun").oy is None


def test_ornek_veride_oy_dogrulugu_dusmesin():
    olcum, oy_dogrulugu, _ = degerlendir()
    assert oy_dogrulugu >= 0.95
    assert olcum.loc[olcum.kategori == "spam", "kesinlik"].item() == 1.0
