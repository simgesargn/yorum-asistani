from yorum_asistani import veritabani
from yorum_asistani.rapor import rapor_yaz, tablo
from yorum_asistani.veritabani import Video, Yorum


def yorum(no, yazar, metin, dakika=0, **ek):
    return Yorum(no, "v", yazar, metin, 0, f"2026-01-01T10:{dakika:02d}:00Z", **ek)


def hazirla(db, yorumlar, secenekler=None):
    veritabani.video_kaydet(db, Video("v", "Deneme", "2026-01-01T09:00:00Z"), secenekler)
    veritabani.yorumlari_esitle(db, "v", yorumlar)


def oylar(db):
    return {s["oy"]: s["oy_sayisi"] for s in db.execute(veritabani.sorgu("oy_sonucu"))}


def test_kisi_basina_son_oy_sayilir(bos_db):
    hazirla(bos_db, [yorum("1", "x", "A", 1), yorum("2", "x", "B", 5), yorum("3", "y", "B", 2)])
    assert oylar(bos_db) == {"B": 2}


def test_kanal_sahibinin_oyu_sayilmaz(bos_db):
    hazirla(bos_db, [yorum("1", "ben", "A", sahip_mi=True), yorum("2", "x", "C")])
    assert oylar(bos_db) == {"C": 1}


def test_yazar_kimligi_kaydedilmez(bos_db):
    hazirla(bos_db, [yorum("1", "UC_gizli_kimlik", "A")])
    assert "UC_gizli_kimlik" not in "\n".join(bos_db.iterdump())


def test_youtubeda_silinen_yorum_buradan_da_silinir(bos_db):
    hazirla(bos_db, [yorum("1", "x", "A"), yorum("2", "y", "B")])
    hazirla(bos_db, [yorum("2", "y", "B")])
    assert [s[0] for s in bos_db.execute("SELECT yorum_id FROM yorumlar")] == ["2"]


def test_secenekler_verilmezse_eskisi_kalir(bos_db):
    hazirla(bos_db, [], "A,B")
    hazirla(bos_db, [yorum("1", "x", "C")])
    assert oylar(bos_db) == {}


def test_eski_yorumlar_silinir(bos_db):
    hazirla(bos_db, [yorum("1", "x", "A"), yorum("2", "y", "B")])
    bos_db.execute("UPDATE yorumlar SET cekilme_tarihi = '2020-01-01T00:00:00Z' WHERE yorum_id='1'")
    assert veritabani.eskileri_sil(bos_db, 30) == 1


def test_video_ozeti(db):
    ozet = tablo(db, "video_ozeti").set_index("video_id")
    # "Anahtar kimin" sorusunu kanal sahibi cevaplamış, geriye iki soru kalıyor
    assert ozet.loc["ornek-1", "cevapsiz_soru"] == 2
    assert ozet.loc["ornek-1", "oy_veren"] == 7


def test_rapor_dosyalari(db, tmp_path):
    metin = rapor_yaz(db, tmp_path).read_text(encoding="utf-8")
    assert "Kazanan: C" in metin and "Berabere: A ve B" in metin
    assert (tmp_path / "ornek-1.png").stat().st_size > 5000


def test_yorumsuz_video_raporu_bozmaz(bos_db, tmp_path):
    hazirla(bos_db, [])
    assert "Henüz oy yok" in rapor_yaz(bos_db, tmp_path).read_text(encoding="utf-8")


def test_yorumdaki_html_rapora_gecmez(bos_db, tmp_path):
    hazirla(bos_db, [yorum("1", "x", "<img src=x> harika")])
    assert "<img" not in rapor_yaz(bos_db, tmp_path).read_text(encoding="utf-8")
