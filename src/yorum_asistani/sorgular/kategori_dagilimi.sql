SELECT video_id, kategori, COUNT(*) AS adet
FROM yorumlar
WHERE sahip_mi = 0
GROUP BY video_id, kategori;
