import sqlite3

import pytest

from yorum_asistani import cli, taslak


@pytest.fixture
def hazir(db):
    taslak.taslak_hazirla(db, taslak.sablonlari_oku())
    return db


def cevaplayici(*cevaplar):
    sira = iter(cevaplar)
    return lambda _soru: next(sira)


def durumlar(db):
    return dict(db.execute("SELECT durum, COUNT(*) FROM taslaklar GROUP BY durum").fetchall())


def hepsini_onayla(db):
    with db:
        db.execute("UPDATE taslaklar SET durum = 'onaylandi'")


def test_spam_ve_cevaplanmis_yoruma_taslak_cikmaz(hazir):
    metinler = [
        s[0] for s in hazir.execute("SELECT y.metin FROM taslaklar JOIN yorumlar y USING(yorum_id)")
    ]
    assert not any("abone" in m or "Anahtar kimin" in m for m in metinler)


def test_ikinci_calistirmada_ayni_taslak_eklenmez(hazir):
    assert taslak.taslak_hazirla(hazir, taslak.sablonlari_oku()) == 0


def test_onaysiz_hicbir_sey_gonderilmez(hazir):
    giden = []
    assert taslak.gonder(hazir, lambda *a: giden.append(a)) == (0, [])
    assert giden == []


@pytest.mark.parametrize("durum", ["gonderiliyor", "gonderildi"])
def test_veritabani_onaysiz_gonderimi_reddeder(hazir, durum):
    with pytest.raises(sqlite3.IntegrityError):
        hazir.execute("UPDATE taslaklar SET durum = ?", (durum,))


def test_onaylanan_metin_degistirilemez(hazir):
    hepsini_onayla(hazir)
    with pytest.raises(sqlite3.IntegrityError):
        hazir.execute("UPDATE taslaklar SET metin = 'başka bir şey'")


def test_doldurulmamis_taslak_onaylanmaz(hazir):
    # ilk taslakta [gün ve saat yaz] var
    sayac = taslak.tek_tek_onayla(hazir, cevaplayici("o", "q"), lambda _: None)
    assert sayac["onaylandi"] == 0


def test_duzenlenen_metin_gonderilir(hazir):
    secimler = cevaplayici("d", "Cuma akşamı geliyor.", "o", "r", "a", "q")
    sayac = taslak.tek_tek_onayla(hazir, secimler, lambda _: None)
    assert sayac == {"onaylandi": 1, "reddedildi": 1, "atlandi": 1}
    giden = []
    taslak.gonder(hazir, lambda kimlik, metin: giden.append(metin))
    assert giden == ["Cuma akşamı geliyor."]


def test_reddedilen_cevap_tekrar_denenebilir(hazir):
    hepsini_onayla(hazir)

    def reddet(*_):
        raise taslak.GonderimHatasi("403")

    giden, hatalar = taslak.gonder(hazir, reddet, en_fazla=2)
    assert (giden, len(hatalar)) == (0, 2)
    assert set(durumlar(hazir)) == {"onaylandi"}


def test_baglanti_koparsa_ayni_cevap_ikinci_kez_gitmez(hazir):
    hepsini_onayla(hazir)
    toplam = durumlar(hazir)["onaylandi"]

    def kop(*_):
        raise TimeoutError

    with pytest.raises(TimeoutError):
        taslak.gonder(hazir, kop)
    giden = []
    taslak.gonder(hazir, lambda *a: giden.append(a), en_fazla=100)
    assert len(giden) == toplam - 1


def test_onay_terminal_disinda_calismaz(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    with pytest.raises(SystemExit):
        cli.main(["onayla"])
