# Burada internete çıkılmıyor, YouTube ve Instagram cevapları elle yazıldı.

from types import SimpleNamespace

import pytest

from yorum_asistani import cli, instagram, youtube
from yorum_asistani.taslak import GonderimHatasi

KANAL = "UC_ornek"


class SahteHttpError(Exception):
    def __init__(self, kod, neden):
        super().__init__("https://ornek.invalid/?key=GIZLI")
        self.resp = SimpleNamespace(status=kod)
        self.error_details = [{"reason": neden}]


class SahteKaynak:
    def __init__(self, *cevaplar):
        self.cevaplar = list(cevaplar)
        self.istekler = []

    def list(self, **p):
        self.istekler.append(p)
        return self

    insert = list

    def execute(self):
        cevap = self.cevaplar.pop(0)
        if isinstance(cevap, Exception):
            raise cevap
        return cevap


@pytest.fixture(autouse=True)
def kutuphanesiz(monkeypatch):
    errors = SimpleNamespace(HttpError=SahteHttpError)
    monkeypatch.setattr(youtube, "_kutuphane", lambda: (None, errors))


def servis(**kaynaklar):
    return SimpleNamespace(**{ad: (lambda k=k: k) for ad, k in kaynaklar.items()})


def oge(kimlik, yazar, metin="A"):
    return {
        "id": kimlik,
        "snippet": {
            "authorChannelId": {"value": yazar},
            "textDisplay": metin,
            "likeCount": 1,
            "publishedAt": "2026-01-01T10:00:00Z",
        },
    }


def dizi(ust, cevap_sayisi=0, cevaplar=()):
    return {
        "snippet": {"topLevelComment": ust, "totalReplyCount": cevap_sayisi},
        "replies": {"comments": list(cevaplar)},
    }


def test_sayfalar_ve_eksik_cevaplar_cekilir():
    diziler = SahteKaynak(
        {"items": [dizi(oge("1", "x"))], "nextPageToken": "ikinci"},
        {"items": [dizi(oge("2", "y"), 2, [oge("2.1", KANAL)])]},
    )
    cevaplar = SahteKaynak({"items": [oge("2.1", KANAL), oge("2.2", "z")]})
    sonuc = youtube.yorumlari_getir(
        servis(commentThreads=diziler, comments=cevaplar), "v", KANAL
    )
    assert [y.yorum_id for y in sonuc] == ["1", "2", "2.1", "2.2"]
    assert [y.sahip_mi for y in sonuc] == [False, False, True, False]
    assert sonuc[3].ust_yorum_id == "2"


def test_baska_kanalin_videosu_okunmaz():
    videolar = SahteKaynak(
        {"items": [{"snippet": {"channelId": "UC_baska", "title": "", "publishedAt": ""}}]}
    )
    with pytest.raises(youtube.YouTubeHatasi, match="ait değil"):
        youtube.video_bilgisi(servis(videos=videolar), "v", KANAL)


def test_yanlis_hesapla_gonderim_durur():
    with pytest.raises(youtube.YouTubeHatasi, match="eşleşmiyor"):
        youtube.sahipligi_dogrula(
            servis(channels=SahteKaynak({"items": [{"id": "UC_baska"}]})), KANAL
        )


def test_hata_mesajinda_anahtar_gorunmez():
    diziler = SahteKaynak(SahteHttpError(403, "commentsDisabled"))
    with pytest.raises(youtube.YouTubeHatasi) as hata:
        youtube.yorumlari_getir(servis(commentThreads=diziler), "v", KANAL)
    assert "commentsDisabled" in str(hata.value) and "GIZLI" not in str(hata.value)


@pytest.mark.parametrize("kod, tur", [(403, GonderimHatasi), (500, youtube.YouTubeHatasi)])
def test_yalniz_4xx_kesin_ret_sayilir(kod, tur):
    cevapla = youtube.cevap_gonderici(servis(comments=SahteKaynak(SahteHttpError(kod, "x"))))
    with pytest.raises(tur):
        cevapla("1", "Teşekkürler")


def test_instagram_sayfalari_birlestirir():
    sayfalar = [
        {
            "data": [{"id": "1", "text": "A", "timestamp": "t", "from": {"id": "x"}}],
            "paging": {"next": "var", "cursors": {"after": "abc"}},
        },
        {
            "data": [
                {
                    "id": "2",
                    "text": "B",
                    "timestamp": "t",
                    "replies": {"data": [{"id": "3", "timestamp": "t", "from": {"id": "ben"}}]},
                }
            ]
        },
    ]
    istenen = []

    def getir(yol, parametreler, token):
        istenen.append(dict(parametreler))
        return sayfalar.pop(0)

    sonuc = instagram.yorumlari_getir("m", "ben", "token", getir)
    assert [y.yorum_id for y in sonuc] == ["1", "2", "3"]
    assert sonuc[2].sahip_mi and istenen[1]["after"] == "abc"


def test_demo_anahtarsiz_calisir(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    assert cli.main(["demo"]) == 0
    assert (tmp_path / "demo-cikti" / "rapor.md").exists()
    assert "onay bekliyor" in capsys.readouterr().out


def test_env_dosyasi(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text('# not\nKANAL_ID="UC1"\nBOS=\n', encoding="utf-8")
    monkeypatch.setattr("os.environ", {})
    cli.env_oku(tmp_path / ".env")
    assert cli.ayar("KANAL_ID") == "UC1"
    with pytest.raises(SystemExit):
        cli.ayar("BOS")
