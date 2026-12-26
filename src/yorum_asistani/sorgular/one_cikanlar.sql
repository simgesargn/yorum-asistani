-- Her videonun en çok beğenilen 3 yorumu (spam hariç).
SELECT video_id, kategori, metin, begeni
FROM (
    SELECT y.*, ROW_NUMBER() OVER (
        PARTITION BY video_id ORDER BY begeni DESC, yayin_tarihi, yorum_id
    ) AS sira
    FROM yorumlar AS y
    WHERE sahip_mi = 0 AND kategori <> 'spam'
)
WHERE sira <= 3
ORDER BY video_id, sira;
