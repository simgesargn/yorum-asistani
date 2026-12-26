CREATE TABLE IF NOT EXISTS ayarlar (
    anahtar TEXT PRIMARY KEY,
    deger   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS videolar (
    video_id     TEXT PRIMARY KEY,
    baslik       TEXT NOT NULL,
    yayin_tarihi TEXT NOT NULL,
    secenekler   TEXT NOT NULL DEFAULT 'A,B,C'
);

-- Kullanıcı adı tutulmaz. yazar_ozeti, tuzlanmış SHA-256 özetidir.
CREATE TABLE IF NOT EXISTS yorumlar (
    yorum_id       TEXT PRIMARY KEY,
    video_id       TEXT NOT NULL REFERENCES videolar(video_id) ON DELETE CASCADE,
    ust_yorum_id   TEXT,
    yazar_ozeti    TEXT NOT NULL,
    sahip_mi       INTEGER NOT NULL DEFAULT 0 CHECK (sahip_mi IN (0, 1)),
    metin          TEXT NOT NULL,
    begeni         INTEGER NOT NULL DEFAULT 0,
    yayin_tarihi   TEXT NOT NULL,
    cekilme_tarihi TEXT NOT NULL,
    kategori       TEXT,
    oy             TEXT
);
CREATE INDEX IF NOT EXISTS ix_yorumlar_video ON yorumlar(video_id, kategori);
CREATE INDEX IF NOT EXISTS ix_yorumlar_ust ON yorumlar(ust_yorum_id);

CREATE TABLE IF NOT EXISTS taslaklar (
    yorum_id     TEXT PRIMARY KEY REFERENCES yorumlar(yorum_id) ON DELETE CASCADE,
    metin        TEXT NOT NULL,
    durum        TEXT NOT NULL DEFAULT 'bekliyor'
                 CHECK (durum IN ('bekliyor', 'onaylandi', 'reddedildi', 'gonderiliyor', 'gonderildi')),
    karar_tarihi TEXT
);

-- Onay kuralı veritabanında da korunur: onaylanmamış taslak gönderim durumuna geçemez.
CREATE TRIGGER IF NOT EXISTS tg_taslak_bekleyerek_baslar
BEFORE INSERT ON taslaklar WHEN NEW.durum <> 'bekliyor'
BEGIN SELECT RAISE(ABORT, 'Taslak yalnız bekliyor durumunda eklenebilir'); END;

CREATE TRIGGER IF NOT EXISTS tg_taslak_onaysiz_gonderilemez
BEFORE UPDATE ON taslaklar
WHEN (NEW.durum = 'gonderiliyor' AND OLD.durum <> 'onaylandi')
  OR (NEW.durum = 'gonderildi' AND OLD.durum <> 'gonderiliyor')
BEGIN SELECT RAISE(ABORT, 'Onaylanmamış taslak gönderilemez'); END;

-- Metin yalnız karar beklerken değişebilir, yani onaylanan metin neyse o gider.
CREATE TRIGGER IF NOT EXISTS tg_taslak_onayli_metin_sabit
BEFORE UPDATE ON taslaklar
WHEN NEW.metin <> OLD.metin AND OLD.durum <> 'bekliyor'
BEGIN SELECT RAISE(ABORT, 'Onaylanmış taslağın metni değiştirilemez'); END;
