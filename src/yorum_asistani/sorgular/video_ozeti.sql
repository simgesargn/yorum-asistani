-- Video başına yorum, tekil izleyici, oy veren ve cevap bekleyen soru sayısı.
SELECT v.video_id, v.baslik, v.yayin_tarihi, v.secenekler,
       COUNT(y.yorum_id)                                           AS yorum_sayisi,
       COUNT(DISTINCT y.yazar_ozeti)                               AS tekil_izleyici,
       COUNT(DISTINCT CASE WHEN y.oy IS NOT NULL AND y.kategori <> 'spam'
                           THEN y.yazar_ozeti END)                 AS oy_veren,
       COALESCE(SUM(y.kategori = 'soru' AND NOT EXISTS (
           SELECT 1 FROM yorumlar AS c
           WHERE c.ust_yorum_id = y.yorum_id AND c.sahip_mi = 1
       )), 0)                                                      AS cevapsiz_soru
FROM videolar AS v
LEFT JOIN yorumlar AS y ON y.video_id = v.video_id AND y.sahip_mi = 0
GROUP BY v.video_id
ORDER BY v.yayin_tarihi;
