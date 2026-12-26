-- Her izleyicinin bir videodaki yalnız SON oyu sayılır. Kanal sahibi ve spam sayılmaz.
WITH sirali AS (
    SELECT video_id, yazar_ozeti, oy,
           ROW_NUMBER() OVER (
               PARTITION BY video_id, yazar_ozeti
               ORDER BY yayin_tarihi DESC, yorum_id DESC
           ) AS sira
    FROM yorumlar
    WHERE oy IS NOT NULL AND sahip_mi = 0 AND kategori <> 'spam'
),
sayim AS (
    SELECT video_id, oy, COUNT(*) AS oy_sayisi
    FROM sirali
    WHERE sira = 1
    GROUP BY video_id, oy
)
SELECT v.video_id, v.baslik, s.oy, s.oy_sayisi,
       ROUND(100.0 * s.oy_sayisi / SUM(s.oy_sayisi) OVER (PARTITION BY s.video_id), 1) AS yuzde,
       RANK() OVER (PARTITION BY s.video_id ORDER BY s.oy_sayisi DESC) AS derece
FROM sayim AS s
JOIN videolar AS v USING (video_id)
ORDER BY v.yayin_tarihi, s.oy;
